# 真实实验结果与网页示例

仓库直接保存 `benchmark_summary.json`、`web_expansion_analysis.json`、`tables/` 下的逐图与总体指标，以及五组 `demo_examples/` 网页展示缓存。缓存是已保存的模型输出，浏览它们不等于重新推理。

完整的预测结果包见 [Data Release](https://github.com/CAiQ0506/fashion-cape-course/releases/tag/data-5000-v1)：

```bash
python scripts/download_dataset.py --bundle predictions
```

- `masks/{segformer,multiview,cape,course}/`：每种方法1000张测试掩码。
- `web_masks/`：3842张官网图片的单视图与标题条件预测掩码。
- `benchmark_visualizations/cape/overlay/`：1000张CAPE彩色叠加图。
- `benchmark_visualizations/cape/semantic_color/`：1000张CAPE彩色语义图。
- `web_predictions.jsonl`：官网图片的逐图输出统计与来源关联。

文件名中的图像ID对应 `tables/per_image_metrics.csv`。类别编号掩码通常看起来接近黑色，查看效果请打开彩色目录。绘图、下载和网页上传生成的新增结果留在本地，不自动纳入版本控制。
