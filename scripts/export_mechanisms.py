"""Trim and package the two reviewed GPT Image schematics without resampling."""

from pathlib import Path
import hashlib
import json

import matplotlib.pyplot as plt
from PIL import Image

# Measured in native pixels, outside the dividers and panel outlines.
SIDE_TRIMS_PX = {'pipeline_mechanism': (12, 11), 'refinement_mechanism': (12, 12)}


def export_mechanisms(root: Path, output_dir: Path) -> None:
    source_dir = root / 'assets' / 'diagrams'
    for name, (left, right) in SIDE_TRIMS_PX.items():
        source = source_dir / f'{name}.png'
        destination = output_dir / name
        with Image.open(source) as source_image:
            native_width, native_height = source_image.size
            crop = (left, 0, native_width - right, native_height)
            raster = source_image.crop(crop).convert('RGB')
        width, height = raster.size
        dpi = native_width * 25.4 / 183
        width_mm = width * 25.4 / dpi
        height_mm = height * 25.4 / dpi

        raster.save(destination.with_suffix('.png'), dpi=(dpi, dpi))
        raster.save(destination.with_suffix('.tiff'), dpi=(dpi, dpi), compression='tiff_deflate')
        fig = plt.figure(figsize=(width_mm / 25.4, height_mm / 25.4), facecolor='white')
        axes = fig.add_axes([0, 0, 1, 1])
        axes.imshow(raster, interpolation='none')
        axes.set_axis_off()
        for extension in ('pdf', 'svg'):
            fig.savefig(destination.with_suffix(f'.{extension}'), dpi=dpi)
        plt.close(fig)

        provenance = {
            'generator': 'Codex built-in GPT Image',
            'figure_type': 'raster schematic',
            'source': source.relative_to(root).as_posix(),
            'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
            'prompt_record': 'assets/diagrams/绘制提示词.md',
            'native_pixels': [native_width, native_height],
            'crop_box_xyxy': crop,
            'physical_size_mm': [width_mm, height_mm],
            'effective_ppi_at_export_width': dpi,
            'review': 'Checked each connector endpoint and label against the implementation and experiment protocol.',
            'formats': 'PNG and RGB TIFF retain the cropped native pixels. PDF and SVG embed the same raster.',
        }
        destination.with_suffix('.export.json').write_text(
            json.dumps(provenance, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
        )
        print(f'Exported {name} ({width} × {height} native pixels)', flush=True)
