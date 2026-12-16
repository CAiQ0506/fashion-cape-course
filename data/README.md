# 固定数据集

本项目使用5000张按文件哈希去重的图像：3842张官网商品图和1158张Fashionpedia人工标注图。图像原始字节共401,673,085字节，即401.67 MB。

## 获取完整图片与标注

[下载5000张图片数据包](https://github.com/CAiQ0506/fashion-cape-course/releases/download/data-5000-v1/fashion-parsing-dataset-5000.zip)，或在项目根目录运行：

```bash
python scripts/download_dataset.py --bundle dataset
```

包内含 `data/raw/<品牌>/`、本次选用的 `data/benchmark/test/` 原图、官方原始 `instances_attributes_val2020.json` 和 `data/manifests/`。官方标注JSON完整保留；本次实验使用的图片由划分文件中的158张校准图和1000张留出图确定。

## 仓库内的清单

| 文件 | 含义 |
| --- | --- |
| `manifests/web_images.jsonl` | 3842张官网图片的商品页、原图URL、请求URL、标题类别、SHA256与采集信息 |
| `manifests/benchmark_split.json` | 固定随机种子、近重复分组规则及158/1000划分 |
| `manifests/web_summary.json` | 官网图片数量与品牌汇总 |
| `manifests/web_cohorts.json` | 原始与扩充批次的图片哈希 |

官网标题为弱类别信息，不是像素级人工标注。图片和官方标注保留来源许可，图片权利归各原作者或品牌所有。示例图片的来源与许可记录另见 `examples/ATTRIBUTION.md`。
