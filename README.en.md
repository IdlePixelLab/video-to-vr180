# Video to VR180

[中文](README.md) · [Skill ZIP](https://github.com/IdlePixelLab/video-to-vr180/archive/refs/heads/main.zip) · [Both Polang videos](https://github.com/IdlePixelLab/video-to-vr180/releases/tag/polang-v1) · [MIT code license](LICENSE)

Turn a monoscopic SDR clip into a stereo VR180 MP4 on your Mac. Use the Codex skill or run the tools independently. Depth inference, reprojection, encoding and checks run locally after setup.

## Polang (破浪) · Through the rapids by kayak

<a href="https://github.com/IdlePixelLab/video-to-vr180/releases/tag/polang-v1">
  <picture>
    <source media="(prefers-reduced-motion: no-preference)" srcset="https://raw.githubusercontent.com/IdlePixelLab/video-to-vr180/main/docs/polang.webp">
    <img src="docs/polang.jpg" alt="A red maple leaf sweeps past the yellow bow of a kayak in a narrow gorge. Preview of the flat source." width="100%">
  </picture>
</a>

**Watch the leaf at five seconds.** Follow it from the left bank to the bow. Then watch in a headset and compare its distance with the lead kayak and rock wall. Two waves briefly cover the view around seconds two and eight.

| Download the same shot | Resolution | Size | Playback |
| --- | --- | --- | --- |
| [4K flat source (upscaled)](https://github.com/IdlePixelLab/video-to-vr180/releases/download/polang-v1/Polang_4K_2D.mp4) | 3840 × 2160 | 70.0 MB | Standard 2D on a computer or phone |
| [Stereo VR180](https://github.com/IdlePixelLab/video-to-vr180/releases/download/polang-v1/Polang_4K_SBS_180.mp4) | 7680 × 3840 | 73.6 MB | Headset, 180° equirectangular, side by side, left first |

Both clips run for about 10 seconds at 24 fps and include HEVC video and AAC stereo audio in MP4. **The VR180 version was played on PICO Space Pro.** Turn off automatic 2D-to-3D conversion in the player.

<details>
<summary>How we made this shot</summary>

1. We generated a 1080p landscape clip with Seedance 2.5 and upscaled it to 4K on a Mac using VideoToolbox. The animation above comes from this flat source.
2. The depth model initially placed the leaf on the rock wall. We adjusted its depth for this shot and reduced disparity during the two whitewater occlusions. Other clips need their own masks and timing.
3. We mapped a 105° rectilinear view onto a hemisphere with about 37.5° of ambient color on either side. Each eye occupies 3840 × 3840 pixels in the export. The conversion cannot recreate unseen scenery or enable positional parallax.

[SHA-256 checksums](https://github.com/IdlePixelLab/video-to-vr180/releases/tag/polang-v1) · [Media notes](THIRD_PARTY.md)

</details>

## Quick playback test · Balloon valley

[4-second VR180 sample](https://raw.githubusercontent.com/IdlePixelLab/video-to-vr180/main/docs/valley_SBS_180.mp4) · [Flat source](https://raw.githubusercontent.com/IdlePixelLab/video-to-vr180/main/docs/valley.mp4) · [Animation code](scripts/demo.py)

The silent 1.9 MB sample is included in the Skill. Compare the nearest basket with the distant ridges. The command-line tutorial uses this clip.

<details>
<summary>View the balloon sample</summary>

![Three balloons above pine forests at sunrise.](docs/preview.jpg)

</details>

## Use in Codex

From the project where you will work, run

```sh
git clone --depth 1 https://github.com/IdlePixelLab/video-to-vr180.git .agents/skills/video-to-vr180
```

Open that project and try this prompt.

```text
Use $video-to-vr180 on river.mp4. Make a five-second VR180 preview, keep the original sound and check stereo alignment before exporting the full clip.
```

## Run independently

Use Python 3.12, uv and a C++17 compiler. From a standalone clone of this repo, create a fresh project outside the skill folder.

```sh
python3 scripts/new_project.py ../my-vr
cp docs/valley.mp4 ../my-vr/input.mp4
cd ../my-vr
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements-mac.lock
.venv/bin/python prepare.py
.venv/bin/python engine/convert.py input.mp4 test_SBS_180.mp4 --eye 1440 --fov 105 --detail
.venv/bin/python verify.py test_SBS_180.mp4
```

The default download uses Hugging Face. Use `prepare.py --modelscope` for the mirror or `prepare.py --model /path/to/model.safetensors` for an existing copy. All paths verify the same pinned SHA-256. The skill excludes weights, environments, credentials and precompiled tools.

- Choose a new output path for each run. Use `--seconds 5` for a preview and `--inspect checks` to save depth and stereo frames. Add `--cpu` to use software inference and encoding.
- Match `--fov` to the long side of the rectilinear source. Try `--strength 1.0`. Use `--damping 2.1,2.6,0.3` to reduce disparity to 30% during a splash from 2.1 to 2.6 seconds. Adjust for your footage.
- For missed foreground objects, `--foreground masks` accepts sparse, same-aspect 8-bit grayscale PNGs indexed by output frame, starting at `000000.png`. Black leaves predicted depth intact. White sets the nearest possible depth. Feather edges and vary depth smoothly over time.
- Use `--eye 2880` for 5760 × 2880 or `--eye 3840` for 7680 × 3840. Packing dimensions do not describe source detail. For flat 3D add `--mode sbs` to both conversion and verification.
- On supported Apple Silicon Macs running macOS 26+, optional `upscale.py input.mp4 enhanced.mp4 --download` uses Apple video super-resolution for integer-rate 1920 × 1080 SDR clips. This option permits a system model download. Label the result as upscaled.
- The checker expects this toolkit's MP4 layout. Exit 0 means checks passed, 1 requests human review and 2 indicates an input or container error. A pass does not guarantee comfort. Verify depth transitions, edges and audio sync in the headset.
- With Android Platform Tools and one authorized PICO Space Pro B3110 connected, run `.venv/bin/python pico.py test_SBS_180.mp4 --transfer` to copy or use `--play` to copy and request playback. Without either flag it checks locally. The launch intent is version-specific.

Hardware testing covers Apple Silicon and the PICO Space Pro player 6.4.0 with the underlying workflow. The portable ADB helper was tested with a simulated device. Linux and other headsets remain unverified. See [contributing](CONTRIBUTING.md) and [third-party components](THIRD_PARTY.md).
