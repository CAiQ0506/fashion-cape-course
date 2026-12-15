# 时尚图像服装解析

冻结服装专用 SegFormer 权重，支持单视图推理、多视图概率融合、置信度门控边缘传播（CAPE）和可选商品类别先验。网页提供图片上传、掩码叠加、语义类别及不确定性查看。

## 代码结构

| 位置 | 用途 |
|---|---|
| `app.py` | FastAPI 网页后端入口 |
| `demo.py` | 单图命令行推理 |
| `src/` | 模型推理、概率细化、类别映射及评价指标 |
| `web/` | HTML、CSS 与原生 JavaScript 前端 |
| `scripts/` | 模型下载、数据采集、数据划分、实验分析与结果可视化 |
| `configs/` | 推理参数、评价协议及模型资源校验信息 |
| `tests/` | 算法、采集恢复与接口测试 |

## 运行

建议使用 Python 3.11，并根据设备选择兼容的 PyTorch/CUDA 环境。

```bash
python -m pip install -r requirements.txt
python scripts/download_assets.py --parser-only
python app.py
```

浏览器打开 `http://127.0.0.1:7860`，上传自己的图片开始解析。仓库不预置示例图或实验结果；尚未生成这些内容时，网页显示空状态。

```bash
python demo.py --input /path/to/image.jpg --output results/demo --method single
python demo.py --input /path/to/image.jpg --output results/cape --method cape
python -m unittest discover -s tests
```

## 数据与实验

下载完整模型及 Fashionpedia 基准：`python scripts/download_assets.py`。

按四站配额采集官网商品图片：

```bash
python scripts/acquire_data.py --target 3842 --store-target tentree=1200 --store-target colorfulstandard=1200 --store-target organicbasics=721 --store-target kotn=721
```

按顺序运行 `scripts/prepare_benchmark.py`，再运行 `scripts/run_experiments.py` 的 `cache`、`calibrate`、`course`、`evaluate` 与 `web` 子命令；统计分析入口为 `scripts/analyze_results.py` 和 `scripts/analyze_web_expansion.py`。

将已保存的测试预测导出为彩色语义图和原图叠加图：

```bash
python scripts/export_test_visualizations.py --method cape
```

输出位于 `results/benchmark_visualizations/cape/semantic_color` 和 `results/benchmark_visualizations/cape/overlay`。该命令读取 `results/masks/cape` 中的真实类别编号掩码，不重新推理，不改变预测。`--method` 也支持 `segformer`、`multiview` 和 `course`。

下载并划分基准后，可运行 `python scripts/prepare_examples.py` 选择带来源记录的本地示例，再运行 `python scripts/prepare_demo_results.py` 为网页生成示例结果。

数据、模型与生成结果在本地创建，不纳入版本控制。标题条件参与输入，其一致率不等同于独立像素分割精度。代码使用 MIT 许可证，外部模型和数据条款见 `THIRD_PARTY_NOTICES.md`。
