"""Hα continuum subtraction — isolate line emission as pureHa = Ha − k·R.

Our Hα filter bandwidth is unknown (data-verification.md), so the textbook
bandwidth-ratio for k is unavailable. Instead we follow the Hagen/synthetic method
(narrowband.md): choose k empirically so the stellar continuum cancels. k is
double-edged — too large erases faint HII as well as stars — so auto_k minimises the
*skewness* of the residual rather than its correlation with R: at the right k the
star halos stop pulling a one-sided tail, while genuine line emission (which does not
track R) is left standing. Linear-domain only, before any stretch.

The result feeds the Hα→Red blend (max(R, w·pureHa)); negative "emission" is
unphysical, so we floor pureHa at zero (a black-point, not a clip of real signal).
"""
from __future__ import annotations

import numpy as np


def continuum_subtract(ha, r, k):
    """pureHa = Ha − k·R, floored at zero. k scales R's continuum into Hα units."""
    out = np.asarray(ha, np.float64) - float(k) * np.asarray(r, np.float64)
    return np.maximum(out, 0.0).astype(np.float32)


def auto_k(ha, r, bounds=(0.05, 1.5), pct=99.0):
    """Continuum scale from bright star pixels: k = robust median(Ha/R) where R is bright.

    A global skewness/correlation fit is fooled by the galaxy's own Hα — line emission
    that has no R counterpart drags k upward and over-subtracts the stars. So we estimate
    k *only* where R is bright (the top `pct` percentile = stellar continuum, where Hα is
    negligible): there Ha ≈ k·R, and a sigma-clipped median of the per-pixel ratio gives k
    without ever touching the nebula. Clamped to `bounds` as a guard. This is the Hagen
    "make the stars disappear" recipe, made robust.
    """
    a = np.asarray(ha, np.float64)
    b = np.asarray(r, np.float64)
    m = np.isfinite(a) & np.isfinite(b) & (b > np.percentile(b, pct))
    if m.sum() < 20:
        m = np.isfinite(a) & np.isfinite(b) & (b > np.percentile(b, 95.0))
    ratio = a[m] / b[m]
    med = np.median(ratio)
    sd = 1.4826 * np.median(np.abs(ratio - med)) + 1e-12
    keep = ratio[np.abs(ratio - med) < 2.5 * sd]
    k = float(np.median(keep)) if keep.size else float(med)
    return float(np.clip(k, bounds[0], bounds[1]))
