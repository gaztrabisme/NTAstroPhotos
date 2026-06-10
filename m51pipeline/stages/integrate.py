"""Integration — per-pixel rejection + inverse-variance frame weighting.

Two distinct jobs: per-PIXEL rejection (kill cosmic rays / satellites / residual
transients across the stack) and per-FRAME weighting (better subs count more).

Rejection band (frame count decides the algorithm):
  - percentile_clip : low-N channels (Blue 9, Green 10) — fixed-fraction, no sigma
    estimate, safest when sigma itself is dominated by the outliers.
  - winsor_clip     : higher-N channels (Lum 11, Red 15, Halpha 15) — HAND-ROLLED
    Winsorized sigma clipping. Outliers are CLAMPED to med +/- K*sigma (not
    discarded), so every pixel keeps the same per-frame N; sigma is then recomputed
    on the winsorized stack. This is deliberately NOT astropy.stats.sigma_clip,
    which discards values and changes per-pixel N.

Final value at each pixel = inverse-variance weighted mean of the (clipped) stack.
"""
from __future__ import annotations

import numpy as np
from astropy.stats import sigma_clipped_stats


def weights(arrays, qualities=None):
    """Inverse-variance frame weights ``1/sigma_bkg^2``, optionally x sidecar Quality.

    *arrays* is a sequence of (H,W) frames; *qualities* is an aligned sequence whose
    entries are floats or None. Returns a (N,) array normalized to sum 1.
    """
    w = []
    for a in arrays:
        _, _, std = sigma_clipped_stats(np.asarray(a, dtype=np.float64), sigma=3.0)
        w.append(1.0 / (std * std) if std > 0 else 0.0)
    w = np.asarray(w, dtype=np.float64)
    if qualities is not None:
        q = np.array([1.0 if x is None else float(x) for x in qualities])
        w = w * q
    total = w.sum()
    return w / total if total > 0 else np.full(len(w), 1.0 / len(w))


def _weighted_mean(stack, mask, w):
    """Weighted mean over axis 0, ignoring False entries in *mask* (per-pixel N)."""
    w3 = (w[:, None, None] * mask).astype(np.float64)
    num = (stack * w3).sum(axis=0)
    den = w3.sum(axis=0)
    den = np.where(den > 0, den, 1.0)
    return num / den


def percentile_clip(stack, plow, phigh):
    """Boolean keep-mask: drop values below *plow*/above *phigh* percentile per pixel."""
    lo = np.percentile(stack, plow, axis=0)
    hi = np.percentile(stack, phigh, axis=0)
    return (stack >= lo) & (stack <= hi)


def winsor_clip(stack, kl, kh, iters=5):
    """Hand-rolled Winsorized stack: CLAMP outliers to med +/- K*sigma, iterating.

    Returns a winsorized copy of *stack* (same shape, same per-pixel N). The spread
    is a ROBUST per-pixel sigma from the median absolute deviation (1.4826 * MAD),
    not the raw std — a single +20000 spike inflates std enough that a naive
    med +/- K*std clamp would never touch the spike. Each iteration re-medians and
    re-MADs the clamped stack and re-clamps; the spike is pulled to the bound on the
    first pass, then the estimate tightens. kl/kh are the low/high clip factors.
    """
    s = stack.astype(np.float64).copy()
    for _ in range(iters):
        med = np.median(s, axis=0)
        mad = np.median(np.abs(s - med), axis=0)
        sd = 1.4826 * mad
        lo = med - kl * sd
        hi = med + kh * sd
        s = np.clip(s, lo, hi)
    return s


def integrate(stack, weights, algo, params):
    """Combine a registered stack (N,H,W) -> (H,W) with rejection + weighting.

    *algo*: "winsor" (params kl, kh) clamps outliers then weighted-means the whole
    stack; "percentile" (params plow, phigh) masks outliers then weighted-means the
    survivors. *weights* are per-frame (need not be normalized).
    """
    stack = np.asarray(stack, dtype=np.float64)
    w = np.asarray(weights, dtype=np.float64)
    if algo == "winsor":
        s = winsor_clip(stack, params["kl"], params["kh"])
        mask = np.ones_like(s, dtype=bool)
        return _weighted_mean(s, mask, w).astype(np.float32)
    if algo == "percentile":
        mask = percentile_clip(stack, params["plow"], params["phigh"])
        return _weighted_mean(stack, mask, w).astype(np.float32)
    raise ValueError(f"integrate: unknown algo {algo!r}")
