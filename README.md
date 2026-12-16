<div align="center">

# 衣析 · Fashion Parsing

**时尚图像服装解析与实验可视化**

冻结 SegFormer 服装权重，检验多视图融合、置信度门控边缘传播与商品标题先验。

<p>
  <img alt="Python 3.11" src="https://img.shields.io/badge/Python-3.11-967A5E?style=flat-square">
  <img alt="FastAPI" src="https://img.shields.io/badge/Web-FastAPI-8C6F58?style=flat-square">
  <img alt="5000 images" src="https://img.shields.io/badge/Images-5%2C000-B46C4C?style=flat-square">
  <a href="LICENSE"><img alt="MIT code license" src="https://img.shields.io/badge/Code-MIT-6B7559?style=flat-square"></a>
</p>

[真实识别效果](#真实识别效果) · [快速开始](#快速开始) · [完整数据](#完整数据) · [实验结果](#实验结果) · [复现实验](#复现实验) · [代码结构](#代码结构)

**[下载5000张图像与标注](https://github.com/CAiQ0506/fashion-cape-course/releases/download/data-5000-v1/fashion-parsing-dataset-5000.zip)**
　**[下载真实预测结果](https://github.com/CAiQ0506/fashion-cape-course/releases/download/data-5000-v1/fashion-parsing-predictions-1000.zip)**

</div>

![衣析工作台：图片选择、原图对比、服装类别和推理设置](docs/images/workbench.jpg)

| 图像总量 | 人工标注留出图 | 服装类别 | 图像原始字节 |
| :---: | :---: | :---: | :---: |
| **5,000** | **1,000** | **9** | **401.67 MB** |

## 真实识别效果

以下均来自 **Fashionpedia人工标注留出集**，展示已保存的真实模型输出。每组从左到右为 **原图 → 人工标注 → 单视图预测 → CAPE预测**，后三列采用相同配色和36%透明度叠加，完整保留原始画面。

![九类服装颜色图例：上衣、裤子、半裙、连衣裙、帽子、包、鞋履、围巾、腰带；灰色为人工标注中的忽略区域](docs/images/recognition/legend.png)

### 连衣裙与鞋履 · 样本11070

![样本11070的走秀照片、人工标注、单视图预测和CAPE预测并排对照](docs/images/recognition/case-11070.png)

**前景IoU：95.87% → 96.20%（+0.33个百分点）**。可直接对照裙身、裙摆及鞋履区域的预测。

### 坐姿与衣物褶皱 · 样本10533

![样本10533的坐姿照片、人工标注、单视图预测和CAPE预测并排对照](docs/images/recognition/case-10533.png)

**前景IoU：91.81% → 92.46%（+0.65个百分点）**。保留遮挡、褶皱及原图水印，便于核对服装区域与周围背景。

<details>
<summary><strong>展开更多真实对照：中位变化、最大改善与最大退化</strong></summary>

#### 中位变化 · 样本18374

![样本18374的格纹上衣照片及人工标注、单视图预测、CAPE预测对照；对应前景IoU变化的中位样本](docs/images/recognition/case-18374.png)

前景IoU **96.26% → 96.43%（+0.16个百分点）**，两种方法在该样本上的差异较小。

#### 最大改善 · 样本20495

![样本20495的划船场景、人工标注、单视图预测和CAPE预测；对应前景IoU增益最大的样本](docs/images/recognition/case-20495.png)

前景IoU **46.95% → 74.86%（+27.91个百分点）**。这是1000张留出图中增益最大的个例，不代表平均提升。

#### 最大退化 · 样本10727

![样本10727的黑白服装照片、人工标注、单视图预测和CAPE预测；对应前景IoU退化最大的样本](docs/images/recognition/case-10727.png)

前景IoU **90.33% → 79.12%（−11.21个百分点）**。保留退化案例，表明多视图与传播并非对每张图都有效。

</details>

这些数值衡量**服装前景覆盖**，不等同于九类语义识别准确率。展示样本不能代替全量统计，整体结论见[实验结果](#实验结果)。样本来源、原始图片链接、许可证、图像与掩码SHA256见[效果图来源记录](docs/recognition-cases.json)，逐图数值见[评测表](results/tables/per_image_metrics.csv)。

## 项目功能

- **图像解析**：上传图片，切换单视图与CAPE模式，查看叠加效果、彩色语义图和预测不确定性。
- **实验分析**：切换前景IoU、九类语义mIoU、边界F1和推理耗时，核对逐图指标与配对区间。
- **数据来源**：查看四个官网的图片构成、类别分布和标题一致率，追踪图片来源与固定划分。

仓库包含完整网页前后端、5个已保存示例、实验统计及数据来源清单。完整原始图像和批量预测由同一仓库的Release提供，下载脚本自动验证SHA256。

<table>
  <tr>
    <td width="50%"><img src="docs/images/analysis.jpg" alt="实验分析页面"></td>
    <td width="50%"><img src="docs/images/data-sources.jpg" alt="数据来源页面"></td>
  </tr>
  <tr>
    <td align="center">实验分析：同图配对与多指标对照</td>
    <td align="center">数据来源：品牌、类别与图像规模</td>
  </tr>
</table>

## 快速开始

建议使用 **Python 3.11**。依赖文件记录本项目使用的PyTorch/CUDA版本，模型在CUDA可用时使用GPU，也支持CPU推理。

```bash
git clone https://github.com/CAiQ0506/fashion-cape-course.git
cd fashion-cape-course
python -m pip install -r requirements.txt
python app.py
```

打开 [http://127.0.0.1:7860](http://127.0.0.1:7860)，即可浏览仓库自带的示例结果、实验分析和数据来源。加载已保存示例时，界面会标明“已保存示例”。

需要上传新图片、重新运行模型时，先下载服装解析权重：

```bash
python scripts/download_assets.py --parser-only
python app.py
```

服务保持在一个终端运行即可，按 `Ctrl+C` 停止。默认使用单视图，CAPE可在页面中选择。标题类别是可选条件，仅用于官网商品模式。

<details>
<summary><strong>命令行生成真实效果图</strong></summary>

```bash
python demo.py --input examples/example_1.jpg --method single --output results/demo
python demo.py --input examples/example_1.jpg --method cape --output results/demo_cape
```

输出含 `detection_and_parsing.jpg`、`semantic_map.png`、`mask.png`、`uncertainty_map.png` 和 `prediction.json`。额外添加 `--course` 可运行Faster R-CNN与DeepLabV3课程基线，需先下载完整模型资源。

服装框由语义掩码的连通区域计算。原始掩码中的0～9是类别编号，普通看图软件会显示接近黑色；彩色语义图和叠加图用于直接查看。

</details>

## 完整数据

### 下载与恢复

完整数据和结果已发布在 **[Data Release](https://github.com/CAiQ0506/fashion-cape-course/releases/tag/data-5000-v1)**，可点击页面顶部下载，也可执行：

```bash
# 下载5000张图片、标注、来源清单和固定划分
python scripts/download_dataset.py --bundle dataset

# 下载测试掩码、官网预测及彩色效果图
python scripts/download_dataset.py --bundle predictions

# 同时恢复两部分
python scripts/download_dataset.py --bundle all
```

| 下载包 | 内容 | 压缩包大小 |
| --- | --- | ---: |
| `fashion-parsing-dataset-5000.zip` | 5000张原始图片、官方标注、158/1000划分、官网来源记录 | **397.43 MB** |
| `fashion-parsing-predictions-1000.zip` | 四种方法的4000张测试掩码、官网部署掩码、逐图指标、1000张CAPE彩色语义图与1000张叠加图 | **101.26 MB** |

每个ZIP自带逐文件哈希清单，Release另提供 `SHA256SUMS.txt`。下载脚本校验压缩包与文件内容，已存在的相同文件直接复用；遇到内容不同的文件会停止，避免覆盖本地实验。

### 数据构成

| 来源 | 图片数 | 在本项目中的用途 |
| --- | ---: | --- |
| tentree | 1,200 | 官网部署与标题条件观察 |
| Colorful Standard | 1,200 | 官网部署与标题条件观察 |
| Organic Basics | 721 | 官网部署与标题条件观察 |
| Kotn | 721 | 官网部署与标题条件观察 |
| Fashionpedia | 1,158 | 158张校准、1000张留出评价 |
| **总计** | **5,000** | 原始图像合计401.67 MB |

来源清单位于 [`data/manifests`](data/manifests)，图片地址、商品标题、文件SHA256和固定划分均可核查。官网标题属于弱标签，像素级评价使用Fashionpedia人工标注。

<details>
<summary><strong>重新采集官网图片</strong></summary>

```bash
python scripts/acquire_data.py --target 3842 --store-target tentree=1200 --store-target colorfulstandard=1200 --store-target organicbasics=721 --store-target kotn=721
```

脚本读取公开站点地图，检查robots规则、限制请求频率并按文件哈希去重。若只恢复已记录的官网图片：

```bash
python scripts/acquire_data.py --restore-only --verify-existing
```

该方式依赖原站仍提供相同字节。复现本次固定数据时，优先使用已发布的完整数据包。

</details>

## 方法与实现

| 环节 | 本项目实际执行的计算 | 代码位置 |
| --- | --- | --- |
| 冻结基础模型 | 服装专用SegFormer B2，将18类原始概率归并为九类服装与背景 | [`src/parser.py`](src/parser.py) |
| 多视图概率融合 | 512原图、512水平翻转、384缩放，对齐坐标后平均概率 | `FashionParser.predict()` |
| CAPE局部传播 | 初始置信度门控，RGB与空间邻域加权，限制不确定区域的更新 | `edge_refine()` |
| 商品标题先验 | 服装类别内部重加权，保留背景概率与服装概率总量 | `product_prior()` |
| 独立评价 | 人工标注、固定划分、逐图指标、配对bootstrap与失败案例 | [`src/metrics.py`](src/metrics.py)、[`scripts/run_experiments.py`](scripts/run_experiments.py) |

本项目是冻结公开权重之上的推理整合与实验。相关研究提供设计启发，具体采用关系及能力范围见 [方法与文献说明](docs/methods.md)。

## 实验结果

以下数值来自 **1000张人工标注留出图片**，不是网页截图中的单次演示计时。

| 方法 | 前景IoU ↑ | Dice ↑ | 边界F1 ↑ | 语义mIoU ↑ | 中位耗时 ↓ |
| --- | ---: | ---: | ---: | ---: | ---: |
| 课程人物基线 | 52.14% | 66.53% | 33.89% | 不适用 | 120.5 ms |
| 单视图SegFormer | 89.88% | 94.24% | **80.84%** | 57.48% | **48.6 ms** |
| 多视图融合 | 89.76% | 94.18% | 80.12% | 57.84% | 137.8 ms |
| CAPE | **89.97%** | **94.30%** | 80.04% | **58.00%** | 386.0 ms |

CAPE相对单视图的前景IoU配对增量约 **0.10个百分点**，95%区间为 **[-0.01, 0.21]**，包含零。语义指标、边界质量和耗时存在权衡，网页默认采用单视图。课程人物基线的标签空间与服装模型不同。

官网标题一致率由单视图66.06%变为标题条件模式68.87%。标题同时参与输入和一致性参照，这一指标不能替代独立的像素分割精度。

原始数值见 [总体指标](results/tables/benchmark_summary.csv)、[逐图结果](results/tables/per_image_metrics.csv) 和 [配对分析](results/tables/paired_metric_analysis.csv)。

## 复现实验

```bash
python scripts/download_dataset.py --bundle all
python scripts/download_assets.py
python scripts/prepare_benchmark.py
python scripts/run_experiments.py cache
python scripts/run_experiments.py calibrate
python scripts/run_experiments.py course
python scripts/run_experiments.py evaluate
python scripts/run_experiments.py web
python scripts/analyze_results.py
python scripts/analyze_web_expansion.py
```

校准只读取158张校准图片，1000张留出图用于最终评价。仓库保存本次确定的参数与完整统计，重新计时会受硬件和运行状态影响。公开预训练权重历史训练数据无法完全审计，本地留出结果不作为Fashionpedia官方排行榜结果。

将保存的真实测试预测导出为彩色图：

```bash
python scripts/export_test_visualizations.py --method cape
```

结果位于 `results/benchmark_visualizations/cape/overlay` 与 `semantic_color`，每张图按 `image_id` 对应逐图指标。该步骤只做可视化，不改变预测掩码。下载预测包后已经包含这些彩色图，可直接查看。

## 代码结构

```text
fashion-cape-course/
├── app.py                    # FastAPI网页后端
├── demo.py                   # 单图真实推理
├── src/                      # 解析、类别映射、数据读取与指标
├── web/                      # 完整HTML / CSS / JavaScript前端
├── scripts/                  # 下载、采集、实验、统计与彩色导出
├── configs/                  # 推理参数、实验协议与资源哈希
├── data/manifests/            # 来源清单与固定划分
├── examples/                 # 5张示例及来源许可记录
├── results/                  # 网页示例缓存与冻结实验统计
├── docs/                     # 页面截图与方法说明
└── tests/                    # 算法、数据恢复及接口测试
```

检查关键行为：`python -m unittest discover -s tests -v`。

## 许可与来源

项目原创代码使用 [MIT许可证](LICENSE)。**模型、图片和人工标注遵循各自来源的许可与使用条款**，不受项目代码许可证替代。详见 [第三方资源说明](THIRD_PARTY_NOTICES.md)、[示例图片归属](examples/ATTRIBUTION.md) 与 [数据说明](data/README.md)。

<div align="center">
<sub>服装类别、像素轮廓与实际开销，使用同一组记录核对。</sub>
</div>
