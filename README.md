# 时尚图像服装检测与解析实验

项目仓库：https://github.com/CAiQ0506/fashion-cape-course

可视化网页：`web/` + `app.py`；运行方法见“环境与安装”。最新版论文、可编辑Word、答辩PPT和讲稿位于[`docs/`](docs/)。论文TeX源码在`report/`，PPT构建源码在`slides/`。

本仓库提供源码、来源清单和冻结实验结果；5000张原图、模型权重和推理缓存保存在本地交付目录，可按下文脚本恢复。


本目录为公开仓库准备包，包含代码、来源清单、统计结果、5张许可示例及其推理输出。完整PDF/Word/PPT与全部原图保存在本地交付目录；本包提供报告与PPT源码。恢复数据并重建图表后可重新生成完整报告。

论文标题、正文、参考文献及13幅插图标注统一为宋体；公式独立采用专业数学字体，保持纯黑文字。新增“衣析”可视化工作台，双击`启动可视化.cmd`，或运行`启动可视化.ps1`、`python app.py`后打开 http://127.0.0.1:7860 。页面含真实上传推理、掩码与不确定性、冻结实验指标和5000张数据来源统计。使用方法见`网页使用说明.md`，源码见`web/`与`app.py`。

课程论文采用中文计算机类核心期刊的紧凑单栏样式，含中文摘要和关键词。论文优先使用`results/figures/optimized/`中的13张优化图，图2与图3为可编辑矢量图。原GPT Image底稿及提示词位于`assets/diagrams/`。详见`本轮优化说明.md`。

本项目对应课程题目“基于预训练模型的时尚图像服装检测与解析演示系统”。输入时尚图片后，系统输出服装语义掩码、组件检测框、叠加效果图和不确定性图；另外保留课件要求的Faster R-CNN与DeepLabV3基线。

研究代码在冻结服装专用SegFormer权重的基础上，实现多视图概率融合、低置信度区域的RGB边缘传播，以及网页商品模式的标题类别先验。研究定位是课程级工程整合与可重复实验。近期论文为设计提供启发，没有复现其完整模型，不声称达到相应论文或排行榜的性能。

## 已提供的内容

- `src/`：服装解析、课程基线、人工标注数据读取、指标计算。
- `scripts/`：官网采集、权重和基准下载、固定划分、实验、科研图表和报告构建。
- `demo.py`：单图命令行演示；`app.py`：本机上传演示。
- `data/manifests/`：3842张官网图片的来源清单、哈希、采集时间与站点地图；本地完整版另有原始图片。
- `results/tables/`：校准网格、全部逐图指标、汇总、类别IoU与配对区间。
- `results/figures/`：真实统计图、许可示例效果图和流程机制图，包含PNG、PDF、SVG及来源记录。
- `report/main.tex`：实验报告主文件；同目录有结果宏、表格与参考文献；编译PDF和Word在本地交付目录。完整TeX源码包另外包含编译现有报告所需的全部插图。
- `slides/`：12页答辩PPT的讲稿与JavaScript源码；成品PPT在本地交付目录。
- `literature/文献与创新点.md`：五篇近期文献及实际实现的对应关系；本地完整版包含五篇论文PDF。
- `skills/`：PPT与科研可视化技能的项目副本，用于重建图表与幻灯片。

## 环境与安装

本次实测为Windows 11、RTX 4060 Laptop GPU 8GB、Python 3.11.18、PyTorch 2.7.1 CUDA 12.8。项目独立环境位于`.venv`，不会依赖Anaconda中的CPU版PyTorch。运行本地完整版时优先使用该环境。

```powershell
cd D:\人工智能算法\FashionResearch
.\.venv\Scripts\python.exe demo.py --input examples\example_1.jpg --course
.\.venv\Scripts\python.exe app.py
```

本地网页地址为 `http://127.0.0.1:7860`。首次加载模型需要一些时间。上传图片后可查看服装区域与类别框；可选商品粗类别为弱输入条件。

在新电脑安装：

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\download_assets.py
```

CUDA包较大，标准安装使用PyTorch官方源。没有兼容GPU时，可以改为安装相应CPU版torch/torchvision，代码会自动回退到CPU，但完整实验耗时会明显增加。TeX编译需要XeLaTeX和BibTeX；Word生成需要Pandoc；PPT重建需要Node.js和PptxGenJS，Codex本地运行时已经具备这些库。

重建PPT前运行 `npm ci` 安装已锁定的Node依赖，再运行 `npm run slides`。模型、官方基准与论文下载均依据 `configs/assets_sha256.json` 验证本次实验使用的字节；上游文件变化会报错，不能静默替换为另一版本。

## 单图使用与输出

```powershell
.\.venv\Scripts\python.exe demo.py --input examples\example_1.jpg --output results\demo --course
.\.venv\Scripts\python.exe demo.py --input examples\example_2.jpg --category top --output results\demo_title
```

输出包括`detection_and_parsing.jpg`、`mask.png`、`uncertainty.png`、`prediction.json`及单视图对照图。使用`--course`会额外保存课程双模型结果。组件框来自服装语义掩码的连通区域，不能称为Faster R-CNN直接识别的上衣、裤子检测框。

演示默认采用快速单视图。完整留出实验显示CAPE的平均前景IoU为89.97%，单视图为89.88%，配对95%区间包含零，同时CAPE的边界F1略低、开销更高。研究模式可通过`--method cape`显式启用；没有把小幅正差异宣传为已证实的稳定提升。

## 数据与实验重现

数据总量为5000张，其中官网图片3842张、Fashionpedia人工标注图片1158张。官网采集来自tentree、Colorful Standard、Organic Basics和Kotn的公开站点地图，前两站各1200张、后两站各721张，按原始字节去重。采集脚本保存robots规则并限速请求，标题类别属于弱标签。官网图像没有人工像素标注，不能用其标题一致率替代真实分割精度。

客观评价使用Fashionpedia官方验证图像1158张，感知近重复分组后分为158张校准和1000张留出测试。项目不在其上训练；只用校准部分选择后处理参数。预训练模型历史训练数据的重叠无法完全审计。这里的本地留出实验不是Fashionpedia官方排行榜测试。

```powershell
.\.venv\Scripts\python.exe scripts\acquire_data.py --target 3842 --store-target tentree=1200 --store-target colorfulstandard=1200 --store-target organicbasics=721 --store-target kotn=721
.\.venv\Scripts\python.exe scripts\prepare_benchmark.py
.\scripts\run_benchmark.ps1
.\.venv\Scripts\python.exe scripts\run_experiments.py web
.\.venv\Scripts\python.exe scripts\make_figures.py
.\.venv\Scripts\python.exe scripts\build_report.py --compile --word
```

补充分析与演示图重建：`python scripts/analyze_results.py`、`python scripts/make_figures.py`、`python scripts/refresh_demo_visuals.py`。其中面积分层是冻结测试结果的探索性描述，不用于重新调参。图形规范与原始照片/掩码处理说明见`results/figures/绘图规范与更新说明.md`。

`prepare_benchmark.py`在已有划分时不会重划。推理阶段复用已有缓存，参数选择只读取校准部分；`selected_parameters.json`保存所有候选和选择结果。扩容前后的官网图片分组记录在`data/manifests/web_cohorts.json`。执行`python scripts/analyze_web_expansion.py`可重建逐品牌、逐类别、类别宏平均及新增批次分析。逐图指标用外部人工标注计算，95%区间采用2000次图像级自助抽样，固定种子20261108。

上传包保留原始来源清单。在新电脑恢复本次官网数据时，运行 `python scripts/acquire_data.py --restore-only --verify-existing`；脚本按记录地址下载并逐张核对SHA256。若官网替换或删除了原文件，脚本会明确报错，不会把不同图片替代进原实验。普通采集命令同样先恢复已有清单中的缺失文件，再补足数量。

## 报告中的结果与图表

完整报告中的官网照片及自动选取的基准照片比较图未在本公开准备包中再次打包；数据恢复后运行完整实验及`make_figures.py`可重建。

结果以`results/benchmark_summary.json`和`results/tables/`为准。报告数值由`build_report.py`读取结果生成。`make_figures.py`重建基准图集和位图流程图。安装本地SciPilot后可运行 `python scripts/make_optimized_figures.py --project . --out results/figures/optimized` 重建论文插图。编译时，缺少优化图的条目使用同名基准图。

![留出集比较](results/figures/benchmark_comparison.png)

![许可示例的科学对比面板](results/demo_examples/example_1/publication_panel.png)

![流程机制图](results/figures/pipeline_mechanism.png)

标题先验模式使用标题标签作为输入，因此其标题一致性不是独立验证。报告保留这一限制，同时展示全部样本指标和最大退化案例。

## 五篇近期文献

1. Chen等，GarmentSegAgent，2026-10-27，https://arxiv.org/abs/2610.36506
2. Lee等，CtrlVTON，2026-07-10，https://arxiv.org/abs/2607.09362
3. Carion等，SAM 3，2026-03-28修订，https://arxiv.org/abs/2511.16719
4. Dutta等，dinov3.seg，2026-03-19，https://arxiv.org/abs/2603.19531
5. Chhatre等，Spectrum，AAAI 2026，https://arxiv.org/abs/2508.06032

全部参考文献见`report/references.bib`，包括课程基础模型、数据集与科研技能文献。检索日期为2026-11-08；“近期文献”指本次检索筛选的直接相关工作，不声称穷尽全部新论文。

## 技能与许可

- OpenAI slides来自`openai/skills`的固定提交`e6afb0d74cc75d220df2faf3dd6c635c2dc6a108`。
- 科研绘图与机制图规范来自K-Dense的`scientific-agent-skills`；图表代码实际使用其本地工具，未调用OpenRouter付费生成服务。
- 原创项目代码使用MIT许可；第三方技能、数据、模型和图片保留各自许可。见`THIRD_PARTY_NOTICES.md`与`examples/ATTRIBUTION.md`。

## 上传GitHub

按用户要求，本任务不代为上传。当前目录即整理后的公开仓库内容；完整原图、预训练权重、环境和内部缓存留在本地完整版。上传步骤见`GitHub上传说明.md`。论文姓名、学号和班级已填写；分工表各项承担成员已按要求统一填写为陈传哲。

## 当前论文排版

正文78个叙述段落按内容补充解释，PDF与Word中每段均不少于5行，采用较长解释与5行短段形成层次，相邻段落相差4或5行。标题、摘要、图注、表格、公式与参考文献保持正常学术格式。逐段实际行数见results/paragraph_length_audit.csv，复核脚本为scripts/audit_paragraph_lengths.py；Word导出时检查并清理真正的空表和空行。

公式在TeX中采用Latin Modern Math，Word中采用Cambria Math，变量、算子和上下标按数学规范区分；中文正文保持纯黑宋体。新增图12和图13使用16张不重复官网图片，图11至图13共展示24张。运行`python scripts/make_additional_qualitative.py`可从已保存的照片与掩码重建新增对照，选样规则及摘要保存在results/tables/additional_qualitative_selection.json。
