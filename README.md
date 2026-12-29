# Video to VR180 · 半球工坊

[English](README.en.md) · [下载 Skill](https://github.com/IdlePixelLab/video-to-vr180/archive/refs/heads/main.zip) · [《破浪》双版本下载](https://github.com/IdlePixelLab/video-to-vr180/releases/tag/polang-v1) · [工程手册](references/production.md) · [代码许可 MIT](LICENSE)

**把普通视频做成头显里能看的双目 VR180。** 用 Codex 说一句话，或直接运行命令行。准备好依赖和权重后，估深、合成立体、投影和验片都在本机进行。

## 《破浪》 · 第一人称皮划艇穿越激流

<a href="https://github.com/IdlePixelLab/video-to-vr180/releases/tag/polang-v1">
  <picture>
    <source media="(prefers-reduced-motion: no-preference)" srcset="https://raw.githubusercontent.com/IdlePixelLab/video-to-vr180/main/docs/polang.webp">
    <img src="docs/polang.jpg" alt="《破浪》平面原片预览。皮划艇冲入峡谷，一片红枫叶从左前方掠过黄色艇尖。" width="100%">
  </picture>
</a>

**第 5 秒，试着盯住那片枫叶。** 先看它从左岸飞向艇尖，再戴上头显看它掠过眼前时，与前艇和岩壁隔了多远。第 2 秒和第 8 秒还有两次白浪扑面。

| 下载同一镜头 | 分辨率 | 文件大小 | 怎么看 |
| --- | --- | --- | --- |
| [4K 平面原片（超分）](https://github.com/IdlePixelLab/video-to-vr180/releases/download/polang-v1/Polang_4K_2D.mp4) | 3840 × 2160 | 70.0 MB | 电脑或手机，普通 2D |
| [VR180 双目版](https://github.com/IdlePixelLab/video-to-vr180/releases/download/polang-v1/Polang_4K_SBS_180.mp4) | 7680 × 3840 | 73.6 MB | 头显，180° 半球、左右 3D、左眼在左 |

两版均约 10 秒，24 fps，HEVC MP4，保留 AAC 双声道原声。**VR180 版已在 PICO Space Pro 实机播放。** 请关闭播放器自带的 2D 转 3D。若只看到平面或两幅图，参见 [PICO 播放指南](references/pico.md)。

<details>
<summary>这个镜头是怎么做的？</summary>

1. 用 Seedance 2.5 生成 1080p 横屏视频，在 Mac 上用 VideoToolbox 超分至 4K。上方动图取自这份平面原片。
2. 自动估深时，枫叶一度被当成岩壁的一部分。我们为这个镜头单独修正了叶片深度，并在浪花遮住镜头时降低视差。其他素材需要按自己的时间点和轮廓调整，详见[前景修正与验片](references/production.md)。
3. 按 105° 水平视角将普通透视画面映射到半球，左右各约 37.5° 使用环境柔光过渡。每眼封装为 3840 × 3840。原片之外没有新增实景，头部平移也不会显露被遮挡的背景。

[查看两份视频的 SHA-256](https://github.com/IdlePixelLab/video-to-vr180/releases/tag/polang-v1) · [素材说明](THIRD_PARTY.md)

</details>

## 轻量测试 · 热气球山谷

[下载 4 秒 VR180 样片](https://raw.githubusercontent.com/IdlePixelLab/video-to-vr180/main/docs/valley_SBS_180.mp4) · [平面原片](https://raw.githubusercontent.com/IdlePixelLab/video-to-vr180/main/docs/valley.mp4) · [生成代码](scripts/demo.py)

这条约 1.9 MB 的无声样片随 Skill 提供，适合先检查播放器。选择 180° 左右眼，观察最近的吊篮与远处山脊之间的距离。下方命令行示例使用这条素材。

<details>
<summary>查看热气球原片画面</summary>

![清晨，三只热气球漂过山谷。](docs/preview.jpg)

</details>

## 在 Codex 里用

在要制作视频的项目根目录安装。也可以下载上方 ZIP，把解压出的目录改名为 `video-to-vr180` 后放入 `.agents/skills/`。

```sh
git clone --depth 1 https://github.com/IdlePixelLab/video-to-vr180.git .agents/skills/video-to-vr180
```

在该项目打开 Codex，确认能看到 `$video-to-vr180`。若没有出现，请检查目录下是否直接包含 `SKILL.md`，然后重新打开项目。

```text
用 $video-to-vr180 将当前目录里的 river.mp4 做成 5 秒 VR180 试片。
保留原声，看看近处的水花和两侧岩壁有没有重影。先不要传头显。
```

```text
用 $video-to-vr180 检查已经导出的 final_SBS_180.mp4。
通过后传到我连接的 PICO Space Pro，按左右眼 180° 播放。
```

## 不用 Codex 也能运行

首版主要验证 Apple Silicon Mac，需 Python 3.12、uv 和 C++17 编译器。在含 `SKILL.md` 的仓库根目录运行。以下步骤创建一个独立工程，保留安装目录不动。若安装在隐藏的技能目录中，请把工程路径换到工作区的普通目录。

```sh
python3 scripts/new_project.py ../my-vr
cp docs/valley.mp4 ../my-vr/input.mp4
cd ../my-vr
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements-mac.lock
.venv/bin/python prepare.py --modelscope
.venv/bin/python engine/convert.py input.mp4 test_SBS_180.mp4 --eye 1440 --fov 105 --detail
.venv/bin/python verify.py test_SBS_180.mp4
```

上述命令通过 ModelScope 下载权重。去掉 `--modelscope` 使用 Hugging Face。也可用 `--model` 指定已下载文件，三者校验同一个 SHA-256。依赖、模型和编译产物均不随 Skill 分发。再次转换请使用新的输出文件名。

| 想做什么 | 在转换命令中调整 |
|---|---|
| 看一段效果 | `--seconds 5 --eye 1440 --inspect checks`，在新目录检查深度和双目图 |
| 头显高清播放 | `--eye 2880` 导出 5760 × 2880。支持更大尺寸时可用 `--eye 3840` 导出 7680 × 3840 |
| 减少两侧变形 | 保持默认直线透视，优先按原片视角设 `--fov`。已知镜头参数比一味增大角度更有用 |
| 修正被当成远景的飞叶 | 用 `--foreground masks` 提供本片独有的逐帧灰度遮罩，见[工程手册](references/production.md) |
| 避免浪花遮屏时深度跳变 | 例如 `--damping 2.1,2.6,0.3` 在指定秒数内降低视差，按实际镜头调整 |
| 在虚拟银幕看立体 | 转换和验片都加 `--mode sbs`，选择平面左右眼模式 |

[拍摄和生成建议](references/shooting.md) · [4K 超分与验片](references/production.md) · [PICO 播放指南](references/pico.md)

## 适用范围

- **输入**为普通透视、单目、SDR 的视频。已有 VR、鱼眼、全景或双目素材需要各自的投影处理。头发、反光、半透明水雾和快速遮挡建议逐段查看。
- **4K** 指输入或超分后的 3840 × 2160 片源。每眼 3840 × 3840 是封装尺寸。可选本地超分要求支持该模型的 Apple Silicon 和 macOS 26+。
- **验证**包括 Mac 上的硬件转制、CPU 小样、双目标记、匹配视差与文件保护。PICO Space Pro B3110 的系统播放器 6.4.0 曾实机播过同一转换流程的 7680 × 3840 成片。发布版通用播放脚本的设备选择与传输逻辑使用模拟设备回归。其他机型、播放器版本及 Linux 尚未完成实机验收。
- **费用**仅涉及用户另行选择的云端原片服务。本工具不内置付费调用，不需要生成平台的密钥。

见[贡献与测试](CONTRIBUTING.md)、[第三方组件](THIRD_PARTY.md)和[代码许可](LICENSE)。
