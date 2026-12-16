# 外部模型与数据

MIT 许可证仅适用于本项目原创代码。下载的模型权重、数据和标注遵循各自的原始条款：

- SegFormer 服装权重：https://huggingface.co/mattmdjaga/segformer_b2_clothes
- Torchvision 模型：https://pytorch.org/vision
- Fashionpedia 数据集：https://github.com/cvdfoundation/fashionpedia
- 官网采集图像的权利归原作者或品牌所有；采集代码保留来源记录与请求间隔。

模型权重通过原作者地址下载。仓库包含五张示例图片、来源清单、展示缓存和实验统计；同一仓库的Data Release提供本次使用的5000张原始图片、官方标注与真实预测。图片、标注和模型各自保留原始来源条款，不适用项目代码的MIT许可证。

四个官网来源：tentree、Colorful Standard、Organic Basics（https://organicbasics.com）、Kotn（https://kotn.com）。每张官网图片的商品页和原图地址记录在`data/manifests/web_images.jsonl`。Fashionpedia图片的原始地址及许可编号见固定划分与官方标注，五张示例的详细归属见`examples/ATTRIBUTION.md`。
