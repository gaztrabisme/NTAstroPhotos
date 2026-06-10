"""Colour combine — R/G/B masters → linear RGB cube, SCNR, chroma denoise.

Runs after white balance, still linear. Two cleanups belong here, not in the
aesthetic half:
  - SCNR (average-neutral green removal): uncalibrated LRGB almost always carries a
    green sky cast; clamping green toward the red/blue average kills it without a hue
    rotation (lrgb.md).
  - Chroma denoise: the eye reads detail from luminance, so colour can be blurred hard
    (lrgb.md). We split luma/chroma in a cheap opponent space and blur only the chroma —
    no Lab dependency, luminance detail untouched. (The full Lab substitution is Phase B.)
"""
from __future__ import annotations

import numpy as np

_LUMA = np.array([0.299, 0.587, 0.114], np.float64)   # Rec.601 luma weights


def combine_rgb(r, g, b):
    """Stack three linear channel masters into an (H, W, 3) float32 cube."""
    return np.stack([np.asarray(r, np.float32),
                     np.asarray(g, np.float32),
                     np.asarray(b, np.float32)], axis=-1)


def scnr(rgb, amount=0.9):
    """Average-neutral SCNR: pull green no higher than the mean of red and blue.

    g_clamped = min(g, (r+b)/2); the result is blended with the original by `amount`
    (1.0 = full SCNR). Only green is touched, so star colour and nebula hue are kept.
    """
    out = np.asarray(rgb, np.float64).copy()
    r, g, b = out[..., 0], out[..., 1], out[..., 2]
    neutral = 0.5 * (r + b)
    g_clamped = np.minimum(g, neutral)
    out[..., 1] = (1.0 - amount) * g + amount * g_clamped
    return out.astype(np.float32)


def background_neutralize(rgb, k_hi=2.0, grow=3):
    """Subtract each channel's sky level so the background is neutral (and near zero).

    Gradient removal flattens each channel but leaves small *per-channel* sky offsets
    (here Red sat ~4 ADU above Green) — sub-noise individually, but a coloured background
    cast once stretched. Equalising the object-masked sky median to zero per channel fixes
    it; being purely additive, it leaves the multiplicative white balance untouched.
    """
    from .gradient import _object_mask

    a = np.asarray(rgb, np.float64).copy()
    om = _object_mask(a.sum(-1), np.zeros(a.shape[:2], bool), k_hi=k_hi, grow=grow)
    for i in range(3):
        a[..., i] -= np.median(a[..., i][~om])
    return a.astype(np.float32)


def auto_balance(r, g, b, pct=99.5, blue_boost=1.0):
    """Per-channel gains that neutralise the *bright galaxy*: gain_c = hi_G / hi_c (green=1).

    The Gaia WB is photometric, but Blue is calibrated on the fewest/faintest stars, so the
    combined image skews red and the galaxy reads monochrome-red once saturated. Equalising the
    high-percentile (bright-galaxy) level across channels puts the core at neutral, so a later
    saturation reveals the *real* hue differences — blue arms, gold core, pink knots — instead of
    amplifying the red dominance. `blue_boost` adds a touch of extra blue for arm 'coolness' (an
    aesthetic lever, not calibration). Measured from the data, not guessed.
    """
    hi = {k: float(np.percentile(np.asarray(v, np.float64), pct))
          for k, v in (("R", r), ("G", g), ("B", b))}
    return [hi["G"] / (hi["R"] + 1e-12), 1.0, hi["G"] / (hi["B"] + 1e-12) * blue_boost]


def chroma_denoise(rgb, sigma=2.0):
    """Blur the colour (chroma) signal while preserving luminance detail."""
    from scipy.ndimage import gaussian_filter

    a = np.asarray(rgb, np.float64)
    luma = a @ _LUMA
    chroma = a - luma[..., None]
    if sigma and sigma > 0:
        for i in range(3):
            chroma[..., i] = gaussian_filter(chroma[..., i], sigma)
    return (luma[..., None] + chroma).astype(np.float32)
