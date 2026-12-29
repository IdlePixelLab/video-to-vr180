"""Create an editable workspace. Never copy the Skill's cache, media, keys or weights."""

import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = [
    "prepare.py",
    "verify.py",
    "pico.py",
    "upscale.py",
    "mac/sr.m",
    "engine/convert.py",
    "engine/stereo.py",
    "engine/metadata.py",
    "engine/sideview.py",
    "engine/warp.cpp",
    "engine/weights.py",
    "requirements.txt",
    "requirements-mac.lock",
]


def create(target):
    source = ROOT / "assets/engine"
    if target.resolve().is_relative_to(ROOT):
        raise SystemExit("Choose a project directory outside the installed Skill.")
    for f in FILES:
        if not (source / f).is_file():
            raise SystemExit(f"Missing package file: {f}")
    target.mkdir(parents=True, exist_ok=False)
    for f in FILES:
        out = target / f
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / f, out)
    for name in ("LICENSE", "THIRD_PARTY.md"):
        shutil.copyfile(ROOT / name, target / name)
    shutil.copyfile(ROOT / "references/production.md", target / "WORKFLOW.md")
    (target / ".gitignore").write_text(
        ".venv/\nmodels/\n__pycache__/\n*.so\n*.dylib\n*.mp4\n*.mov\n*.log\n"
    )
    print(target.resolve())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("target", type=Path)
    create(p.parse_args().target.expanduser())
