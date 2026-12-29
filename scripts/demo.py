"""Render an original, silent animated stereo test source. No input assets or downloads."""

import argparse
import math
import os
import subprocess
import tempfile
from pathlib import Path

import cv2 as cv
import imageio_ffmpeg
import numpy as np

W, H = 1280, 720


def color(c):
    return np.array(list(bytes.fromhex(c)), dtype="f")


def p(x, y):
    return (round(x), round(y))


def balloon(f, x, y, r, t, colors):
    # A surface of revolution with sixteen fluted panels, seen from the hillside.
    palette = [color(c) for c in colors]
    rad = np.array(
        [0, 0.45, 0.68, 0.84, 0.94, 0.99, 1, 0.97, 0.90, 0.80, 0.68, 0.54, 0.4, 0.27, 0.19, 0.16]
    )
    ys = (
        y
        + np.array(
            [
                -1,
                -0.93,
                -0.81,
                -0.66,
                -0.49,
                -0.28,
                -0.08,
                0.12,
                0.32,
                0.51,
                0.69,
                0.85,
                1,
                1.13,
                1.23,
                1.31,
            ]
        )
        * r
    )
    dark = (51, 40, 53)

    def line(a, b, c, w):
        cv.line(f, p(*a), p(*b), c, max(1, round(w)), cv.LINE_AA)

    for a in [-1, -0.48, 0.48, 1]:
        line((x + a * 0.17 * r, y + 1.25 * r), (x + a * 0.103 * r, y + 1.51 * r), dark, r * 0.006)
    cv.rectangle(f, p(x - 0.113 * r, y + 1.5 * r), p(x + 0.113 * r, y + 1.64 * r), dark, -1)
    cv.rectangle(
        f, p(x - 0.11 * r, y + 1.51 * r), p(x - 0.045 * r, y + 1.63 * r), (171, 95, 49), -1
    )
    line((x - 0.12 * r, y + 1.51 * r), (x + 0.12 * r, y + 1.51 * r), (75, 50, 42), r * 0.024)
    line((x - 0.045 * r, y + 1.37 * r), (x + 0.045 * r, y + 1.37 * r), (255, 190, 81), r * 0.035)
    angle = np.linspace(-math.pi / 2, math.pi / 2, 81)
    panel = angle * 8 / math.pi + 0.5 + t * 0.035
    bulge = 1 + 0.015 * np.sin((panel % 1) * math.pi)
    X = x + np.outer(r * rad, np.sin(angle) * bulge)
    Y = ys[:, None] + np.outer(r * 0.065 * rad, np.cos(angle))
    light = np.maximum(0, np.cos(angle + 1.0))
    for i in range(len(angle) - 1):
        index = math.floor(panel[i])
        for j in range(len(rad) - 1):
            pts = np.int32(
                np.rint(
                    [
                        [X[j, i], Y[j, i]],
                        [X[j + 1, i], Y[j + 1, i]],
                        [X[j + 1, i + 1], Y[j + 1, i + 1]],
                        [X[j, i + 1], Y[j, i + 1]],
                    ]
                )
            )
            c = palette[index % len(palette)] if j not in (0, 13, 14) else color("84382c")
            shading = (
                (0.68 + 0.35 * light[i])
                * (1 - 0.025 * max(j - 5, 0))
                * (0.93 + 0.09 * np.sin((panel[i] % 1) * np.pi))
            )
            col = (c * shading + np.array([27, 14, 5]) * light[i] + np.array([8, 3, 13])).clip(
                0, 255
            )
            cv.fillConvexPoly(f, pts, tuple(col), cv.LINE_AA)


def scene(t):
    y, x = np.mgrid[:H, :W].astype("f")
    sunx = 411 - 3 * t
    sy = 296
    sky = np.clip(y / 355, 0, 1)[:, :, None]
    f = (1 - sky) * color("3888a5") + sky * color("ffd494")
    d = np.hypot(x - sunx, y - sy)[:, :, None]
    f += np.exp(-d / 166) * color("ff982f") * 0.66
    f = np.uint8(f.clip(0, 255))
    cv.circle(f, p(sunx, sy), 58, (255, 252, 205), -1, cv.LINE_AA)
    rng = np.random.default_rng(177)
    for i in range(28):
        cx = (rng.uniform(0, W) + t * 2) % W
        cy = rng.uniform(90, 327)
        if abs(cx - sunx) < 100:
            continue
        cv.ellipse(
            f,
            p(cx, cy),
            p(rng.uniform(13, 89), rng.uniform(1, 3)),
            0,
            0,
            360,
            (255, 222, 173),
            -1,
            cv.LINE_AA,
        )
    for i in range(6):
        bx = 362 + 25 * i + t * 17
        by = 185 + math.sin(i * 1.3) * 21 - 3 * t
        span = 7 + i % 3
        wing = math.sin(5 * t + i) * 3 - 3
        cv.polylines(
            f,
            [
                np.int32(
                    [
                        p(bx - span, by + wing),
                        p(bx - 3, by - 2),
                        p(bx, by),
                        p(bx + 3, by - 2),
                        p(bx + span, by + wing),
                    ]
                )
            ],
            False,
            (70, 71, 71),
            2,
            cv.LINE_AA,
        )
    layers = ["e99969", "c77762", "94596a", "515470", "2e475b", "17394a", "102637"]
    for i, c in enumerate(layers):
        z = 1 / (1 + 0.009 * t * i)
        u = (np.arange(W) - 620) * z + 620 + t * 2**i * 1.3
        valley = 636 + 92 * np.sin(1.1 * i)
        hill = 391 + i * 52 - np.abs(u - valley) * (0.16 + i * 0.016)
        for j in range(7):
            hill += np.sin(u / (73 * 0.48**j) + rng.uniform(0, 7)) * 29 * 0.49**j
        hill = np.rint(hill).astype(int)
        poly = np.int32(list(zip(range(W), hill)) + [(W, H), (0, H)])
        cv.fillPoly(f, [poly], tuple(map(int, color(c))), cv.LINE_AA)
        if i >= 3:
            for q in range(0, W + 520, 3):
                px = round((q - 620) * 1 / z + 620 - t * 2**i * 1.3)
                size = rng.uniform(0.18, 1.0) * 2.1 ** (i - 1)
                if not 0 <= px < W:
                    continue
                py = hill[px] + 4
                for a in [0.42, 0.71, 1]:
                    cv.fillConvexPoly(
                        f,
                        np.int32(
                            [
                                p(px, py - size * (1.15 - a * 0.48)),
                                p(px - size * a * 0.18, py - size * (1 - a)),
                                p(px + size * a * 0.18, py - size * (1 - a)),
                            ]
                        ),
                        tuple(map(int, color(c))),
                    )
        if i in (2, 4, 5):
            y0 = int(452 + 50 * (i - 2))
            mist = np.clip((np.arange(H) - y0 + 140) / 170, 0, 1)[:, None, None] * 0.34
            f = np.uint8(f * (1 - mist) + color("ffba87") * mist)
    balloon(f, 287 - 6 * t, 321 - 9 * t, 31, t, ["ffb14d", "d74135", "ffcc68", "ed6030"])
    balloon(f, 1038 - 11 * t, 355 - 5 * t, 44, t, ["32979b", "fff2c1", "2b8c9a", "ffbf5c"])
    balloon(f, 742 - 28 * t, 253 - 6 * t, 132 + 6 * t, t, ["eb4c26", "ffb345", "ef582e", "ffecb8"])
    return np.ascontiguousarray(f)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    out = args.output.absolute()
    if out.exists() or out.suffix.lower() != ".mp4":
        parser.error("Use a new .mp4 path")
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        path = Path(tmp) / "demo.mp4"
        process = subprocess.Popen(
            [
                imageio_ffmpeg.get_ffmpeg_exe(),
                "-nostdin",
                "-v",
                "error",
                "-f",
                "rawvideo",
                "-s",
                f"{W}x{H}",
                "-r",
                "24",
                "-pix_fmt",
                "rgb24",
                "-i",
                "-",
                "-an",
                "-pix_fmt",
                "yuv420p",
                "-c:v",
                "libx264",
                "-crf",
                "16",
                "-movflags",
                "+faststart",
                str(path),
            ],
            stdin=subprocess.PIPE,
        )
        with process.stdin:
            for i in range(96):
                process.stdin.write(memoryview(scene(i / 24)))
        if process.wait():
            raise SystemExit("Demo encode failed")
        os.link(path, out)
