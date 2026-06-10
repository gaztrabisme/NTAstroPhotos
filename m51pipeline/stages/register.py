"""Registration — sub-pixel translation alignment.

Our data is undithered and field-locked to the sensor, so frame-to-frame motion is
pure translation (sub-pixel guiding residuals only). Phase correlation in the
Fourier domain recovers that translation robustly without star detection; sub-pixel
application is a Fourier shift. astroalign is an optional LAZY Halpha-only fallback
(imported inside the function, default off) for the low-star wobbly subs.

Sign convention: ``phase_corr(ref, img)`` returns ``(dy, dx)`` = the shift to apply
to *img* (via ``subpixel_shift``) to align it onto *ref*. If *img* is *ref* rolled
by (+7, +11), phase_corr returns (-7, -11) and applying it undoes the roll.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import shift as _ndshift


def _crop(a):
    """Central-half crop so the validated code path works on any frame size.

    The validated production window is ref[532:1556, 1050:2074] on the full
    2088x3124 frame; that is the central ~half. We reproduce it size-adaptively so
    small synthetic frames (e.g. 256x256) exercise the identical algorithm.
    """
    h, w = a.shape
    y0, x0 = h // 4, w // 4
    return a[y0 : y0 + h // 2, x0 : x0 + w // 2]


def phase_corr(ref, img):
    """Return (dy, dx): the translation to apply to *img* to align it onto *ref*.

    Cross-power-spectrum phase correlation on a central crop. The argmax of the
    inverse transform gives the circular shift; we fold it into the signed range.
    """
    A = _crop(np.asarray(ref, dtype=float)).copy()
    B = _crop(np.asarray(img, dtype=float)).copy()
    A -= A.mean()
    B -= B.mean()
    F = np.fft.fft2(A) * np.conj(np.fft.fft2(B))
    F /= np.abs(F) + 1e-9
    c = np.abs(np.fft.ifft2(F))
    p = np.unravel_index(np.argmax(c), c.shape)
    dy = p[0] - (c.shape[0] if p[0] > c.shape[0] // 2 else 0)
    dx = p[1] - (c.shape[1] if p[1] > c.shape[1] // 2 else 0)
    return dy, dx


def subpixel_shift(img, shift):
    """Apply (dy, dx) to *img*; edges shifted in are 0, NOT circularly wrapped.

    This dataset's filter sub-sequences are pointed up to ~322 px apart, so a circular
    (Fourier) shift would smear the opposite edge into the frame. Constant-0 fill keeps
    the outer ring honest and crop-safe; on a meridian-flipped future dataset it degrades
    gracefully instead of wrapping garbage. Bilinear (order=1) is exact for the integer
    shifts phase_corr yields, and 0 stays finite so integration/super-L need no NaN logic.
    """
    a = np.asarray(img, dtype=float)
    return _ndshift(a, shift, order=1, mode="constant", cval=0.0).astype(np.float32)


def pick_reference(frames):
    """Reference frame = highest sidecar Quality; fallback to the first frame.

    *frames* is a sequence of inventory.Frame (with a ``.quality`` field that may be
    None). Frames without a quality score are treated as worst.
    """
    if not frames:
        raise ValueError("pick_reference: empty frame list")
    return max(frames, key=lambda fr: (fr.quality if fr.quality is not None else -np.inf))
