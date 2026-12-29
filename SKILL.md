---
name: video-to-vr180
description: Convert ordinary 2D video to stereoscopic VR180 or flat side-by-side MP4, check disparity, and optionally transfer or play on PICO. 用于将普通实拍或 AI 视频转为左右眼立体视频、诊断头显里只有平面或边缘拉伸、检查近景深度，或重播已导出的 VR180。
---

# Video to VR180 · 半球工坊

先分清用户要在虚拟银幕看立体画面，还是让画面随转头铺在前半球。已有本工具导出的成片只需验片或重播时，跳过生成与转换。已有左右眼、鱼眼或全景输入需先确认原投影，避免重复合成立体。

## 从素材到预览

1. 优先用用户指定的本地视频。确认时长、尺寸、帧率、旋转和音轨。适用普通透视、方形像素的 SDR 单目视频。对 HDR、可变帧率、旋转元数据或多音轨先考虑保留原件并另制规范化副本。用户还在构思场景或要用小云雀出片时，先读[取景与生成](references/shooting.md)。
2. 复用当前项目。新片需要独立工程时，令 `SKILL` 为本文件所在的绝对目录，在用户可写的项目父目录运行下列命令。依赖和权重放在工程中，安装目录保持只读。根据本地网络、权重缓存和设备选择[准备步骤](references/production.md)。
3. 先用原片中的代表性片段看深度。横屏从 105°、1.0 起步，能取得真实视角时按实测值设置。普通透视用默认投影。银幕用 `--mode sbs`。要整片就去掉 `--seconds` 并换一个输出名。只要求试片时在试片处停下。

```sh
python3 "$SKILL/scripts/new_project.py" ./vr-project
cd vr-project
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements-mac.lock
.venv/bin/python prepare.py
.venv/bin/python engine/convert.py ../input.mp4 preview_SBS_180.mp4 --eye 1440 --fov 105 --strength 1 --seconds 5 --inspect preview-check
.venv/bin/python verify.py preview_SBS_180.mp4
```

## 复核与交付

- 读[工程手册](references/production.md)了解 4K 超分、高分辨率双目封装、局部视差衰减、静音输入和验片报告。查看正面、边缘、遮挡前后和快速近景。双目检查发现错位时先看源片与深度图，保留原报告。水雾、模糊或全黑画面可能缺少可匹配细节。
- 仅在用户要求传输或播放时操作指定设备。按[PICO 播放](references/pico.md)核对文件和实际投影。区分文件已复制、已发启动指令、实际进入双目模式和用户佩戴体验。
- 交付可打开的成片路径、用途、输入与封装分辨率、验证结果和限制。普通片源之外是柔光或暗边，转头不能看到原片没有的景物。合成左右眼提供旋转观看和相对深度，不能提供平移视差或真实背面。
