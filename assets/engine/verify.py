"""Decode a local export, check the container, and measure stereo in a common forward viewport."""

import argparse
import json
import subprocess as sp
from pathlib import Path

import cv2 as cv
import imageio_ffmpeg
import numpy as np

FF = imageio_ffmpeg.get_ffmpeg_exe()


def decode(path, vr=True):
    r = sp.run(
        [
            FF,
            "-nostdin",
            "-hide_banner",
            "-xerror",
            "-threads",
            "6",
            "-protocol_whitelist",
            "file,pipe",
            "-i",
            str(path),
            "-map",
            "0:v:0",
            "-map",
            "0:a:0?",
            "-progress",
            "pipe:1",
            "-f",
            "null",
            "-",
        ],
        text=True,
        capture_output=True,
        check=False,
    )
    if r.returncode:
        raise ValueError(r.stderr[-360:])
    info = r.stderr.split("Stream mapping:")[0]
    stereo = next(
        (line.strip() for line in info.splitlines() if line.strip().startswith("stereo3d:")), ""
    )
    if "stereo3d: side by side" not in stereo or "inverted" in stereo.lower():
        raise ValueError("Expected left-first side-by-side stereo")
    if vr:
        if "spherical: tiled equirectangular" not in info:
            raise ValueError("Missing VR180 projection")
        from engine.metadata import tags

        # Our exact st3d, sv3d and equi boxes encode a quarter crop on each side.
        with path.open("rb") as f:
            f.seek(max(0, path.stat().st_size - 4 * 1024**2))
            if tags(True) not in f.read():
                raise ValueError("Not an engine export with the expected VR180 crop")
    elif "spherical:" in info:
        raise ValueError("Flat SBS cannot contain spherical tags")
    frames = int(r.stdout.rsplit("frame=", 1)[1].splitlines()[0])
    if not frames:
        raise ValueError("No frames")
    return frames, "Audio:" in info


def viewport(n):
    f = 640 / np.tan(np.deg2rad(47))
    x, y = np.meshgrid(
        (np.arange(1280, dtype="f") + 0.5 - 640) / f, (np.arange(720, dtype="f") + 0.5 - 360) / f
    )
    u, v = np.arctan(x), np.arctan(y / np.sqrt(1 + x * x))
    return cv.convertMaps((u / np.pi + 0.5) * n - 0.5, (v / np.pi + 0.5) * n - 0.5, cv.CV_16SC2)


def disparity(left, right):
    a, b = [cv.cvtColor(v, cv.COLOR_BGR2GRAY) for v in (left, right)]
    pts = cv.goodFeaturesToTrack(a, 1100, 0.008, 9)
    if pts is None:
        return None
    p2, ok, err = cv.calcOpticalFlowPyrLK(a, b, pts, None, winSize=(49, 49))
    back, ok2, _ = cv.calcOpticalFlowPyrLK(b, a, p2, None, winSize=(49, 49))
    valid = (ok > 0) & (ok2 > 0) & (err < 16) & (np.linalg.norm(back - pts, axis=2) < 0.45)
    dx, dy = (pts - p2)[valid].T
    if len(dx) < 45:
        return None
    return {
        "matches": len(dx),
        "dx05": round(float(np.percentile(dx, 5)), 3),
        "dx95": round(float(np.percentile(dx, 95)), 3),
        "dy50": round(float(np.median(abs(dy))), 3),
    }


def check(path, vr=True, samples=12):
    cv.setNumThreads(5)
    n, audio = decode(path, vr)
    cap = cv.VideoCapture(str(path), cv.CAP_FFMPEG)
    w, h, fps = (cap.get(k) for k in (3, 4, 5))
    w, h = int(w), int(h)
    if w % 2 or (vr and w != 2 * h) or fps <= 0:
        raise ValueError("Unexpected frame geometry or rate")
    selected = set(np.rint(np.linspace(0, n - 1, min(n, samples))).astype(int))
    rows = []
    if vr:
        maps = viewport(h)
    # Sequential access avoids inaccurate keyframe seeks in fractional frame rate material.
    try:
        for i in range(n):
            if not cap.grab():
                raise ValueError(f"Frame {i} could not be decoded")
            if i not in selected:
                continue
            ok, frame = cap.retrieve()
            if not ok:
                raise ValueError("Could not retrieve frame")
            eyes = np.split(frame, 2, axis=1)
            if vr:
                eyes = [cv.remap(v, *maps, cv.INTER_CUBIC) for v in eyes]
            else:
                eyes = [cv.resize(v, (1280, 720)) for v in eyes]
            m = disparity(*eyes)
            rows.append({"frame": i, "metrics": m})
    finally:
        cap.release()
    data = [r["metrics"] for r in rows if r["metrics"]]
    issues = []
    if len(data) * 2 < len(rows):
        issues.append("Insufficient texture for stereo checks")
    if data and np.median([v["dx95"] for v in data]) < 0.6:
        issues.append("Weak, reversed or identical views")
    if any(v["dx05"] < -1 or v["dy50"] > 0.35 for v in data):
        issues.append("Inspect horizontal direction and vertical alignment")
    return {
        "mode": "vr180" if vr else "sbs",
        "size": [w, h],
        "fps": round(fps, 4),
        "frames": n,
        "audio": audio,
        "seconds": round(n / fps, 4),
        "samples": rows,
        "review": issues,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("--mode", choices=["vr180", "sbs"], default="vr180")
    p.add_argument("--samples", type=int, default=12)
    a = p.parse_args()
    if not 1 <= a.samples <= 120:
        p.error("Choose 1 to 120 samples")
    try:
        report = check(a.input.expanduser().resolve(strict=True), a.mode == "vr180", a.samples)
    except (ValueError, OSError, cv.error) as e:
        p.error(str(e))
    print(json.dumps(report, indent=2))
    raise SystemExit(1 if report["review"] else 0)
