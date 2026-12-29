# Contributing

Start from a fresh clone. Keep the installed skill read-only while you work on video projects. Please include a small reproducible case and describe what you saw in a rectified view or headset. Include OS, encoder, player version, source geometry, output size and a redacted checker summary. Leave out device IDs, local paths, private clips, account data, temporary URLs, models and binaries.

## Check a change

Run package checks with Python 3.12. The runtime suite compiles the C++ renderer and uses the included short sample. It requires the listed Python dependencies and a C++17 compiler. It does not download model weights or contact a headset.

```sh
python3 scripts/check_skill.py
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r assets/engine/requirements-mac.lock
.venv/bin/python scripts/check_skill.py --runtime
```

For inference changes, also follow the [quick start](README.en.md) in a new project. Inspect a textured still, a moving occlusion, a low-texture interval, stereo direction, the first and last frames, audio timing and the effect of changing strength. Use new output names. Flag untested hardware explicitly.

To regenerate the silent valley source in a new location, run `.venv/bin/python scripts/demo.py ../valley-new.mp4`. The demo export uses 1440 pixels per eye, 105° rectilinear input, strength 1.1, detail mode and ambient edges. The two tracked valley videos are intentional exceptions to the media ignore rule. Keep the full Polang MP4s in GitHub Releases. Only its lightweight WebP and JPEG previews belong in the source tree.
