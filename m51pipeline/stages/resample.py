"""2x integer binning (IntegerResample) — the SNR lever for oversampled data.

We are oversampled at 0.388"/px, so resolution is better spent than wasted:
binning 2x halves linear resolution we do not need and roughly doubles per-pixel
SNR. This is a reshape-mean over non-overlapping f x f blocks — exact block means,
no interpolation. Trailing rows/cols that do not divide evenly are dropped.
"""
from __future__ import annotations

import numpy as np


def bin2x(img, factor=2):
    """Mean-bin *img* by integer *factor* per axis: (H,W) -> (H//f, W//f).

    Reshape-mean: each output pixel is the mean of an f x f source block. Any
    partial trailing block (H % f, W % f) is cropped before reshaping.
    """
    f = int(factor)
    if f <= 1:
        return np.asarray(img, dtype=np.float32)
    a = np.asarray(img, dtype=np.float64)
    h, w = a.shape
    a = a[: h - h % f, : w - w % f]
    h, w = a.shape
    out = a.reshape(h // f, f, w // f, f).mean(axis=(1, 3))
    return out.astype(np.float32)
