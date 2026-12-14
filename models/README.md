# 模型权重

本地完整版已经包含三个公开预训练权重；GitHub准备包不包含模型二进制。

- 服装解析：`mattmdjaga/segformer_b2_clothes`，https://huggingface.co/mattmdjaga/segformer_b2_clothes
- 课程检测：Torchvision Faster R-CNN ResNet50 FPN，https://download.pytorch.org/models/fasterrcnn_resnet50_fpn_coco-258fb6c6.pth
- 课程分割：Torchvision DeepLabV3 ResNet50，https://download.pytorch.org/models/deeplabv3_resnet50_coco-cd0a2569.pth

执行 `python scripts/download_assets.py` 可从原始来源准备权重和基准数据。各权重的使用应遵循其原始模型页面与许可；代码许可不覆盖权重及数据。
