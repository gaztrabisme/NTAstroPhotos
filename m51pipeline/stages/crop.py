"""Crop — trim the registration 0-fill ring shared by all masters.

Half 1's non-wrapping registration (scipy.ndimage.shift, mode='constant', cval=0)
left a black border whose width differs per channel (inter-filter offsets up to
~322 px). A gradient fit or autostretch that sees those zeros is poisoned: the model
bends toward the wall of black, and the stretch wastes dynamic range on it. So before
any Half-2 math we crop every master to the *largest centred rectangle that is valid
in all of them* — one shared bbox keeps the channels co-registered (post-processing.md
puts crop first, before gradient removal).
"""
from __future__ import annotations

import numpy as np


def valid_mask(masters):
    """Pixels that are real signal (non-zero) in *every* master — the common field."""
    it = iter(masters.values())
    m = np.asarray(next(it)) != 0
    for img in it:
        m &= (np.asarray(img) != 0)
    return m


def autocrop(masters, pad=8, max_iter=2000):
    """Largest centred bbox (y0, y1, x0, x1) valid in ALL masters, then pulled in by `pad`.

    Each channel's fill-ring is on a different side (inter-filter pointing offsets), so NO
    full row or column is valid across all of them — a "fully-valid-rows" test would trim
    nothing. Instead we greedily shrink the box: at each step trim whichever edge carries
    the most invalid pixels, until the whole box is clean. Converges in O(ring-width) steps.
    """
    m = valid_mask(masters)
    H, W = m.shape
    y0, y1, x0, x1 = 0, H, 0, W
    for _ in range(max_iter):
        if m[y0:y1, x0:x1].all():
            break
        top = int((~m[y0, x0:x1]).sum())
        bot = int((~m[y1 - 1, x0:x1]).sum())
        left = int((~m[y0:y1, x0]).sum())
        right = int((~m[y0:y1, x1 - 1]).sum())
        worst = max(top, bot, left, right)
        if worst == 0 or y1 - y0 <= 2 or x1 - x0 <= 2:
            break
        if top == worst:
            y0 += 1
        elif bot == worst:
            y1 -= 1
        elif left == worst:
            x0 += 1
        else:
            x1 -= 1
    return (y0 + pad, y1 - pad, x0 + pad, x1 - pad)


def apply_crop(img, bbox):
    """Slice one frame to the shared bbox."""
    y0, y1, x0, x1 = bbox
    return np.asarray(img)[y0:y1, x0:x1]


def crop_masters(masters, pad=8):
    """Convenience: derive one bbox from all masters and crop each to it.

    Returns (cropped: dict[str, ndarray], bbox). The bbox is written to the manifest
    so downstream WCS/pixel coordinates can be offset back to the uncropped frame.
    """
    bbox = autocrop(masters, pad=pad)
    return {k: apply_crop(v, bbox) for k, v in masters.items()}, bbox
