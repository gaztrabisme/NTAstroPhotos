"""Preview — asinh autostretch to 8-bit PNG health-checks.

NOT final art (that is Half 2). Just enough to eyeball a linear master for
worm-trails, gradients, clipped cores, and framing. The asinh stretch sets the
sky to near-black and compresses highlights so faint structure is visible at a glance.
"""
from __future__ import annotations

import os

import numpy as np
from astropy.stats import mad_std
from PIL import Image


def autostretch(img, mode="asinh", sigma=2.8):
    """Robust autostretch of a linear frame to uint8 [0,255].

    Black point sits just below the sky (median - noise); an asinh curve scaled by
    sigma*noise lifts faint signal while taming stars; white point at the 99.9th pct.
    """
    a = np.asarray(img, dtype=np.float64)
    bg = float(np.median(a))
    noise = float(mad_std(a)) or 1.0
    x = np.clip(a - (bg - noise), 0.0, None)
    if mode == "asinh":
        y = np.arcsinh(x / (sigma * noise + 1e-9))
    else:
        y = x
    hi = np.percentile(y, 99.9)
    y = np.clip(y / (hi + 1e-9), 0.0, 1.0)
    return (y * 255.0).astype(np.uint8)


def save_png(img, path, thumb_max=1024, mode="asinh", sigma=2.8):
    """Autostretch *img* and write a PNG, downscaled so its long side <= thumb_max."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    im = Image.fromarray(autostretch(img, mode=mode, sigma=sigma))
    if thumb_max and max(im.size) > thumb_max:
        im.thumbnail((thumb_max, thumb_max))
    im.save(path)
    return path
