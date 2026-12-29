"""Optional locally conformal input mapping. The player still receives ERP 180 LR."""

import math

import cv2 as cv
import numpy as np
from stereo import Stereo, smooth


class MercatorStereo(Stereo):
    def __init__(self, w, h, eye, fov, strength, mode, edge):
        if mode != "vr180":
            raise ValueError("Mercator mapping requires VR180")
        self.hfov = math.radians(fov)
        super().__init__(w, h, eye, fov, strength, mode, edge)
        # The two eyes use opposite longitude offsets at identical latitudes.
        self.shift = 0.5 * self.f * math.radians(strength)

    def build_lens(self):
        w, h, n = self.w, self.h, self.eye
        self.f = w / self.hfov
        self.vfov = 2 * math.atan(math.sinh(min(40.0, 0.5 * h / self.f)))
        a = ((np.arange(n, dtype=np.float32) + 0.5) / n - 0.5) * np.pi
        # On the unit sphere the local lengths of both source axes scale
        # with cos(latitude). The resulting ERP texture is NOT Mercator.
        x = a[None, :] * self.f
        y = np.arcsinh(np.tan(a[:, None])) * self.f
        rx, ry = np.abs(x) * (2 / w), np.abs(y) * (2 / h)
        col = np.flatnonzero(rx <= 1)
        row = np.flatnonzero(ry <= 1)
        sx = slice(col[0], col[-1] + 1)
        sy = slice(row[0], row[-1] + 1)
        self.roi = np.s_[sy, sx]
        mx, my = np.broadcast_arrays(x[:, sx] + w / 2 - 0.5, y[sy] + h / 2 - 0.5)
        self.maps = cv.convertMaps(mx, my, cv.CV_16SC2)
        # Only feather the last 2.5 degrees along the sides. No repeated
        # columns of sharp picture outside the source.
        alpha = smooth((1 - rx[:, sx]) / 0.036) * smooth((1 - ry[sy]) / 0.09)
        self.alpha = cv.merge([alpha] * 3)

        # Separate, very low frequency peripheral light from each region.
        # A broad horizontal blur avoids extruding an edge object sideways.
        def small(z):
            return cv.resize(z, (256, 256), interpolation=cv.INTER_LINEAR)

        u = small(x / w + 0.5)
        v = small(y / h + 0.5)
        self.ambient = cv.convertMaps(
            np.clip(u, 0.06, 0.94) * 95, np.clip(v, 0.05, 0.95) * 53, cv.CV_16SC2
        )
        dim = 0.055 + 0.55 * smooth((1.30 - small(rx)) / 0.34) * smooth((1.68 - small(ry)) / 0.74)
        self.dim = cv.merge([dim] * 3)
