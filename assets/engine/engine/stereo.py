import ctypes
import math
import sys
from pathlib import Path

import cv2 as cv
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def smooth(a):
    s = np.clip(a, 0.0, 1.0)
    return s * s * (3 - 2 * s)


class Depth:
    """Relative inverse depth. Track stable regions with backward flow, reset on cuts."""

    def __init__(self, w, h, detail=False, cpu=False):
        import torch
        from transformers import (
            DepthAnythingConfig,
            DepthAnythingForDepthEstimation,
            Dinov2Config,
        )
        from weights import valid

        if not valid():
            raise RuntimeError("本机深度权重不完整，请运行 engine/weights.py")
        self.torch = torch
        torch.set_num_threads(6)
        self.device = "mps" if not cpu and torch.backends.mps.is_available() else "cpu"
        backbone = Dinov2Config(
            hidden_size=384,
            image_size=518,
            num_attention_heads=6,
            num_hidden_layers=12,
            out_indices=[3, 6, 9, 12],
            patch_size=14,
            reshape_hidden_states=False,
        )
        config = DepthAnythingConfig(
            backbone_config=backbone,
            patch_size=14,
            reassemble_hidden_size=384,
            neck_hidden_sizes=[48, 96, 192, 384],
            fusion_hidden_size=64,
            head_hidden_size=32,
        )
        self.model = (
            DepthAnythingForDepthEstimation.from_pretrained(
                str(ROOT / "models"), config=config, local_files_only=True, use_safetensors=True
            )
            .eval()
            .to(self.device)
        )
        self.dtype = torch.float32
        self.w, self.h = w, h
        long = 840 if detail else 574
        self.res = tuple(max(140, round(a * long / max(w, h) / 14) * 14) for a in (w, h))
        self.offset = np.array([0.485, 0.456, 0.406], np.float32)
        self.scale = np.array([0.229, 0.224, 0.225], np.float32)
        self.prev = None
        self.flow = cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_FAST)
        self.grid = np.stack(np.meshgrid(*[np.arange(a, dtype="f") for a in self.res]), axis=-1)
        self.cuts = []
        self.count = 0

    def predict(self, small):
        t = self.torch
        img = (small.astype(np.float32) / 255.0 - self.offset) / self.scale
        with t.inference_mode():
            src = t.from_numpy(img).permute(2, 0, 1)[None].to(self.device, dtype=self.dtype)
            raw = self.model(pixel_values=src).predicted_depth[0].float().cpu().numpy()
        if not np.isfinite(raw).all():
            raise ValueError("深度估计出现无效值")
        return cv.resize(raw, self.res, interpolation=cv.INTER_LINEAR)

    def __call__(self, rgb):
        small = cv.resize(rgb, self.res, interpolation=cv.INTER_AREA)
        gray = cv.cvtColor(small, cv.COLOR_RGB2GRAY)
        raw = self.predict(small)
        # Inverse depths have arbitrary scale and offset. Limit the gain on nearly flat shots.
        lo, hi = np.percentile(raw[::2, ::2], (1, 99.5))
        span = max(hi - lo, hi * 0.28, 0.05)
        cur = ((raw - lo) / span).clip(0, 1)
        cut = self.prev is None or cv.absdiff(small, self.last_rgb).mean() > 44
        if not cut:
            mapping = self.grid + self.flow.calc(gray, self.prev, None)

            def align(a):
                return cv.remap(a, mapping, None, cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE)

            diff = cv.absdiff(align(self.last_rgb), small).mean(axis=2, dtype="f")
            cut = np.mean(diff > 26) > 0.49
            if not cut:
                prev = align(self.last_depth)
                # Align exposure-like changes in the depth field using reliable flow matches.
                mask = (diff[::3, ::3] < 11) & (cur[::3, ::3] > 0.02) & (cur[::3, ::3] < 0.98)
                a = cur[::3, ::3][mask]
                b = prev[::3, ::3][mask]
                if a.size > 500:
                    slope = np.clip(b.std() / max(0.01, a.std()), 0.8, 1.2)
                    bias = np.clip(np.median(b - a * slope), -0.08, 0.08)
                    cur = cur * (0.16 + 0.84 * slope) + 0.84 * bias
                k = 0.80 * np.exp(-((diff / 15.0) ** 2) - ((prev - cur) / 0.115) ** 2)
                cur = cur + k * (prev - cur)
        if cut:
            self.cuts.append(self.count)
        self.prev, self.last_rgb, self.last_depth = gray, small, cur.clip(0, 1)
        self.count += 1
        # Luma-guided depth upsampling. Bound correction so fine texture never dominates.
        guide = gray.astype("f") / 255.0
        box = lambda a: cv.boxFilter(a, -1, (7, 7))
        m = box(guide)
        v = box(guide * guide) - m * m
        p = self.last_depth
        q = box(p)
        gain = box((box(guide * p) - m * q) / (v + 0.005))
        base = box(q - gain * m)
        up = lambda a: cv.resize(a, (self.w, self.h), interpolation=cv.INTER_LINEAR)
        pred = up(gain) * (cv.cvtColor(rgb, cv.COLOR_RGB2GRAY).astype("f") / 255.0) + up(base)
        ref = up(p)
        return cv.GaussianBlur(
            (ref + 0.75 * np.clip(pred - ref, -0.03, 0.03)).clip(0, 1), (5, 5), 1.05
        )


class Stereo:
    def __init__(self, w, h, eye, fov, strength, mode, edge):
        self.w, self.h = w, h
        self.vr = mode == "vr180"
        self.eye = eye
        self.edge = edge
        self.out = (eye * 2, eye) if self.vr else (w * 2, h)
        self.buf = np.empty((2, h, w, 3), np.uint8)
        self.render = ctypes.CDLL(
            str(ROOT / "engine" / ("warp.dylib" if sys.platform == "darwin" else "warp.so"))
        ).render
        self.render.argtypes = [ctypes.c_void_p] * 3 + [ctypes.c_int, ctypes.c_int, ctypes.c_float]
        self.render.restype = None
        # For portrait sources the specified FoV applies to the long edge.
        self.f = max(w, h) / 2 / math.tan(math.radians(fov / 2))
        self.shift = (
            self.f * math.tan(math.radians(strength)) / 2 if self.vr else w * 0.006 * strength
        )
        self.fade = smooth(np.minimum(np.arange(w), np.arange(w)[::-1]).astype("f") / (0.055 * w))
        if self.vr:
            self.build_lens()

    def build_lens(self):
        w, h, eye = self.w, self.h, self.eye
        ax = (np.arange(eye, dtype="f") + 0.5) / eye - 0.5
        theta = ax * np.pi
        # Inverse rectilinear projection for each direction on a half equirectangular map.
        x = np.tan(theta) * self.f
        y = (np.tan(theta)[:, None] / np.cos(theta)) * self.f
        self.bounds = tuple(round(eye * math.atan(k * 0.54 / self.f) / math.pi) for k in (w, h))
        mx, my = self.bounds
        self.roi = np.s_[eye // 2 - my : eye // 2 + my, eye // 2 - mx : eye // 2 + mx]
        X, Y = np.broadcast_arrays(x[None, :], y)
        self.maps = cv.convertMaps(
            (X[self.roi] + w / 2 - 0.5), (Y[self.roi] + h / 2 - 0.5), cv.CV_16SC2
        )
        r = np.maximum(np.abs(X) * 2 / w, np.abs(Y) * 2 / h)
        alpha = smooth((1.045 - r[self.roi]) / 0.12)
        self.alpha = cv.merge([alpha] * 3)
        # Peripheral colour extension uses a low-frequency version of the same frame for both eyes.
        u = np.clip(X / w + 0.5, 0.03, 0.97)
        v = np.clip(Y / h + 0.5, 0.03, 0.97)
        shrink = lambda a: cv.resize(a, (256, 256), interpolation=cv.INTER_LINEAR)
        self.ambient = cv.convertMaps(shrink(u) * 95, shrink(v) * 53, cv.CV_16SC2)
        dim = shrink(0.09 + 0.72 * smooth((1.85 - r) / 0.88))
        self.dim = cv.merge([dim] * 3)

    def __call__(self, rgb, d):
        if rgb.shape != (self.h, self.w, 3) or d.shape != (self.h, self.w):
            raise ValueError("Frame/depth dimensions do not match the renderer")
        disp = np.ascontiguousarray(d * self.fade, dtype="f")
        rgb = np.ascontiguousarray(rgb, dtype=np.uint8)
        self.render(
            disp.ctypes.data, rgb.ctypes.data, self.buf.ctypes.data, self.w, self.h, self.shift
        )
        if not self.vr:
            return np.concatenate(self.buf, axis=1)
        n = self.eye
        if self.edge == "dark":
            amb = np.full((n, n, 3), 3, np.uint8)
        else:
            thumb = cv.resize(rgb, (96, 54), interpolation=cv.INTER_AREA)
            blur = cv.GaussianBlur(thumb, (0, 0), 4.4)
            amb = cv.remap(blur, *self.ambient, cv.INTER_LINEAR)
            amb = cv.multiply(amb, self.dim, dtype=cv.CV_8U)
            amb = cv.resize(amb, (n, n))
        pair = np.empty((n, 2 * n, 3), np.uint8)
        for i in range(2):
            eye = pair[:, i * n : (i + 1) * n]
            eye[:] = amb
            core = cv.remap(
                self.buf[i], *self.maps, cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE
            )
            delta = cv.subtract(core, amb[self.roi], dtype=cv.CV_32F)
            cv.add(amb[self.roi], cv.multiply(delta, self.alpha), dst=eye[self.roi], dtype=cv.CV_8U)
        return pair
