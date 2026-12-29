# Components and provenance

The MIT license covers this project's code, documentation and original valley animation. The video engine and example generator are distributed as source. The small valley demo exports are generated from that animation. The Skill does not bundle model weights, FFmpeg executables, headset applications or Apple model assets.

## Polang · 破浪

The [two full-length Polang downloads](https://github.com/IdlePixelLab/video-to-vr180/releases/tag/polang-v1) and the `docs/polang.jpg` and `docs/polang.webp` previews are shared for viewing and comparison. They are separate from the MIT license for the toolkit. The flat video was generated with Seedance 2.5 at 1080p, then upscaled locally to 4K. The stereo export uses shot-specific depth corrections. The full MP4s are stored as GitHub Release assets so installing the Skill only downloads their lightweight previews.

《破浪》的两份完整视频与首页预览供观看和对照，未纳入代码的 MIT 许可。4K 平面片源由 Seedance 2.5 的 1080p 视频在本地超分得到，VR180 版另做了针对该镜头的深度修正。

## Dependencies

- [Depth Anything V2 Small](https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf) is downloaded separately. The Small weights have their own [Apache 2.0 license](https://github.com/DepthAnything/Depth-Anything-V2). See `engine/weights.py` for the pinned revision, byte length and SHA-256. The optional mirror must pass the same hash.
- Python dependencies include [PyTorch](https://pytorch.org/), [Transformers](https://github.com/huggingface/transformers), [Safetensors](https://github.com/huggingface/safetensors), [NumPy](https://numpy.org/), [OpenCV](https://opencv.org/), [Pillow](https://python-pillow.org/) and [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg). The selected wheel may provide an [FFmpeg](https://ffmpeg.org/legal.html) executable with additional codec licenses. Dependencies retain their own terms. Inspect your build before redistributing binaries.
- Apple VideoToolbox is an optional system framework. Android Platform Tools and the PICO player are separate software. This project is independent of those vendors.
