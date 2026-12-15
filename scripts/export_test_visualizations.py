"""Export readable RGB images from saved held-out predictions without rerunning inference."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.parser import CLASS_NAMES, PALETTE, image_array, visualize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--method', choices=['cape', 'segformer', 'multiview', 'course'], default='cape')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    if not 1 <= args.workers <= 16:
        parser.error('--workers must be between 1 and 16')
    output = args.output or ROOT / 'results/benchmark_visualizations' / args.method
    if not output.is_absolute():
        output = ROOT / output
    output = output.resolve()
    mask_folder = ROOT / 'results/masks' / args.method
    # Protect the numerical predictions from accidental output into their folder.
    if output == mask_folder.resolve() or mask_folder.resolve() in output.parents:
        parser.error('Choose an output folder separate from the original masks')
    semantic_folder = output / 'semantic_color'
    overlay_folder = output / 'overlay'
    semantic_folder.mkdir(parents=True, exist_ok=True)
    overlay_folder.mkdir(parents=True, exist_ok=True)
    split = json.loads((ROOT / 'data/manifests/benchmark_split.json').read_text(encoding='utf-8'))
    rows = split['test']

    def export(row):
        image_id = row['id']
        source = ROOT / row['path']
        mask_path = mask_folder / f'{image_id}.png'
        mask_bytes = mask_path.read_bytes()
        mask = np.asarray(Image.open(BytesIO(mask_bytes)))
        rgb = image_array(source)
        if mask.ndim != 2 or mask.shape != rgb.shape[:2]:
            raise ValueError(f'Image/mask dimensions do not match for {image_id}')
        labels = np.unique(mask)
        max_label = 1 if args.method == 'course' else len(CLASS_NAMES) - 1
        if not np.all((labels >= 0) & (labels <= max_label)):
            raise ValueError(f'Unexpected class IDs for {image_id}: {labels.tolist()}')
        foreground = mask > 0
        semantic = np.full_like(rgb, 246)
        if args.method == 'course':
            # Course masks describe whole people, not the garment category "top".
            person_color = np.array([137, 148, 158], dtype=np.uint8)
            semantic[foreground] = person_color
            overlay = rgb.copy()
            overlay[foreground] = (.64 * rgb[foreground] + .36 * person_color).astype(np.uint8)
            names = ['person'] if np.any(foreground) else []
        else:
            semantic[foreground] = PALETTE[mask[foreground]]
            overlay = visualize(rgb, mask, boxes=False, alpha=.36)
            names = [CLASS_NAMES[int(label)] for label in labels if label > 0]
        semantic_path = semantic_folder / f'{image_id}.png'
        overlay_path = overlay_folder / f'{image_id}.jpg'
        Image.fromarray(semantic).save(semantic_path)
        Image.fromarray(overlay).save(overlay_path, quality=95, subsampling=0)
        return {
            'image_id': image_id,
            'source_image': str(source),
            'source_mask': str(mask_path),
            'source_mask_sha256': hashlib.sha256(mask_bytes).hexdigest(),
            'semantic_color': str(semantic_path),
            'overlay': str(overlay_path),
            'width': mask.shape[1],
            'height': mask.shape[0],
            'foreground_pixels': int(np.count_nonzero(foreground)),
            'classes': ','.join(names),
        }

    records = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for i, record in enumerate(pool.map(export, rows), 1):
            records.append(record)
            if i % 100 == 0 or i == len(rows):
                print(f'Exported {i}/{len(rows)} held-out images', flush=True)
    for record in records:
        digest = hashlib.sha256(Path(record['source_mask']).read_bytes()).hexdigest()
        if digest != record['source_mask_sha256']:
            raise RuntimeError(f'Source prediction changed during export: {record["image_id"]}')
    with (output / 'image_index.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    report = {
        'method': args.method,
        'n_test_images': len(rows),
        'semantic_color_images': len(records),
        'overlay_images': len(records),
        'empty_foreground_predictions': sum(record['foreground_pixels'] == 0 for record in records),
        'source_masks_unchanged': True,
        'model_inference_rerun': False,
        'source_split': 'data/manifests/benchmark_split.json:test',
        'visualization': 'RGB palette with light background; original-image overlay alpha 0.36; no invented regions',
        'classes': ({'person': [137, 148, 158]} if args.method == 'course' else {
            CLASS_NAMES[i]: PALETTE[i].tolist() for i in range(1, len(CLASS_NAMES))
        }),
    }
    (output / 'export_summary.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    guide = '''# 测试结果彩色预览

本目录把实际留出测试预测转换为可以直接查看的彩色图片，没有重新运行模型，也没有修改预测类别。

- `overlay`：原图与预测的彩色叠加效果图，适合直接查看。
- `semantic_color`：浅色背景上的彩色语义图。
- `image_index.csv`：每张图对应的原图、原始掩码、输出路径及类别。
- `export_summary.json`：数量、配色与原始掩码校验记录。

文件名就是测试图像ID，与 `results/tables/per_image_metrics.csv` 的 `image_id` 对应。
原始 `results/masks` 中的PNG保存类别编号0～9，普通图片查看器把它们显示为接近黑色。
这里的RGB彩色图仅用于查看，计算分割指标时仍使用原始类别编号掩码。
'''
    (output / '查看说明.md').write_text(guide, encoding='utf-8')
    print(f'Saved readable images to: {output}', flush=True)


if __name__ == '__main__':
    main()
