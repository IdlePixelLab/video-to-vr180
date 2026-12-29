# 工程手册

支持范围以 Apple Silicon Mac、Python 3.12 和普通 SDR 视频为主。CPU 软件路径可用于排错。Linux 提供编译分支，尚未做跨平台验收。此文件可随项目单独保存。

## 第一次准备

在生成的独立工程运行，需要 uv、C++17 编译器、curl。macOS 可用命令行开发工具。初次安装需要下载 Python 包和约 99 MB 权重。若已有匹配权重，使用下面的本地文件选项。

```sh
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements-mac.lock
.venv/bin/python prepare.py
```

- `prepare.py` 默认下载固定版本的 Depth Anything V2 Small。可改为 `prepare.py --modelscope`，或 `prepare.py --model /path/to/model.safetensors`。三种方式都核对文件长度和 SHA-256。已有同名但校验失败的权重会保留，请换目录或先检查来源。
- 编译器缺失时先安装开发工具。更换机器后重建虚拟环境并重新编译。仅检查编译可用 `prepare.py --build-only`。安装后转换本身可离线运行。新工程不携带媒体、密钥、虚拟环境、模型或预编译库。
- 仅验片或传输可跳过编译和模型下载。使用干净的 Python 3.12 环境安装 `numpy opencv-python-headless imageio-ffmpeg` 即可。Linux 可另用 `requirements.txt` 验证 CPU 路径。

## 输出

以下命令假定源片名为 input.mp4，位于工程的上级目录。输出用新文件名，检查目录也需是新路径。保留首条音轨并转换为 AAC 双声道，静音输入仍为静音。按源帧率输出固定帧率，最高 60 fps。

```sh
.venv/bin/python engine/convert.py ../input.mp4 preview_SBS_180.mp4 --seconds 5 --eye 1440 --fov 105 --strength 1 --inspect shots
.venv/bin/python verify.py preview_SBS_180.mp4
.venv/bin/python engine/convert.py ../input.mp4 final_SBS_180.mp4 --eye 2880 --fov 105 --strength 1.1 --detail
.venv/bin/python verify.py final_SBS_180.mp4 --samples 18
```

| 要调整的效果 | 选项与取舍 |
|---|---|
| 头显清晰度 | `--eye` 是单眼方形边长。1440 试片，2048 输出 4096×2048，2880 输出 5760×2880，3840 输出 7680×3840。选播放器能稳定解码的档位。 |
| 原片覆盖 | 普通透视的 `--fov` 是原片长边的视角。横屏 105° 意味着左右各余约 37.5°，默认环境柔光过渡，可用 `--edge dark`。放大视角会降低单位视角的有效像素。 |
| 笔直物体弯曲 | 优先保持 `--projection rectilinear` 并匹配实际镜头。只有已知为墨卡托源或明确要求实验时才试 `--projection mercator`。请在头显或重建的透视视野内判断。 |
| 左右眼分离量 | `--strength` 在 VR180 中近似为中心最大视差角的度数。先试 0.8 至 1.1。设 0 可做零视差对照，验片器会提示复核。 |
| 突发水雾或反光 | 如 `--damping 2.1,2.6,0.3` 将 2.1 至 2.6 秒整帧视差降至 30%，前后各有 0.16 秒渐变。可重复使用，重叠时取低值。 |
| 平面立体银幕 | 转换与验片命令都加 `--mode sbs`，此时 `--eye` 限制单眼长边，播放器选平面左右 3D。 |
| 性能 | `--detail` 提高估深输入大小。彩色输入最长边保留至 3840 像素，深度使用小图估算。编码首选 VideoToolbox，`--cpu` 强制 CPU 与 libx265。 |

## 纠正漏掉的前景

单目估深有时会把快速靠近的叶片当作远山。先在检查图中确认这一点，再使用可选的 `--foreground masks`。目录内用六位数 PNG 文件名对应输出帧，从 0 开始。24 fps 的第 5 秒对应 `000120.png`。遮罩是与原片等比例的 8 位灰度图，0 保留自动估深，255 把该处提高到本镜头最大近景视差，其他灰度给出相对逆深度的下限。缺帧沿用自动估深。边缘尽量柔化，跟踪同一物体的轮廓并逐帧渐变。全帧衰减在前景修正后生效。项目创建器不复制其他镜头的遮罩。

## 4K 超分可选步骤

只用于 1920×1080 的 SDR、整数恒定帧率视频，要求支持该模型的 Apple Silicon、macOS 26+ 和相应 SDK。下列命令允许系统在必要时下载模型。若模型已就绪可去掉 `--download`。本机 VideoToolbox 用相邻帧做 4 倍超分，再缩至 3840×2160。保留源文件并将结果标为超分。若条件不满足可直接转换 1080p 原片。8K 左右眼封装并不增加原始拍摄细节。

```sh
.venv/bin/python upscale.py ../input.mp4 enhanced4k.mp4 --download
.venv/bin/python engine/convert.py enhanced4k.mp4 high_SBS_180.mp4 --eye 3840 --fov 105 --strength 1.1 --detail
.venv/bin/python verify.py high_SBS_180.mp4
```

## 如何读验片报告

`verify.py` 针对本工具自有的 MP4，完整解码音视频并核对左右眼和半球裁切标记。第三方软件重新封装后的文件即使能播放，也可能不通过本工具的标记检查。播放前另看有声片的片头、片尾是否同步。

在复原的 1280×720、94° 正前方视野中做双向特征匹配，`dx05` 和 `dx95` 是左减右的水平像素差分位数，`dy50` 是垂直偏差绝对值中位数。匹配不足 45 个的帧显示 null。退出码 0 表示自动检查通过，1 表示建议人工复核，2 表示参数、文件或容器检查失败。阈值只做排查提示。侧边形变、光晕、深度闪烁和佩戴感受需要另行观看。对左右重影或视差跳动，先降低强度或局部衰减，再检查镜头切换和遮挡。

`pico.py video.mp4` 只做本地容器和摘要检查。`--transfer` 复制到已授权的 PICO Space Pro，`--play` 复制并请求系统按 180° 左右眼播放。用 `--adb` 指定工具路径，`--serial` 指定目标。手动播放选择 180° 等距柱状与左右 3D。
