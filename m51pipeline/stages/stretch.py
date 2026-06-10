"""Stretch — the linear→nonlinear transition, a parameterised invertible curve.

This is the GHS-*spirit* stretch (post-processing.md): a closed-form, strictly monotonic,
analytically invertible transfer with the knobs that matter — D (intensity), b (character),
SP (symmetry/pivot point), and LP/HP (shadow/highlight protection). It is NOT a bit-exact
port of the published Generalised Hyperbolic Stretch algebra (whose piecewise normalisation
is subtle); it is an owned asinh-gamma curve that delivers the same behaviours — faint signal
lifted, bright cores and star colour protected by asinh compression, the whole thing pivoting
at SP — and whose correctness we can *prove* (invariant g: round-trips through its own inverse).

  inner(x) on [LP,HP]:  asinh( D*(x^γ − SP^γ) ) renormalised to [LP,HP],  γ = exp(−b/2)
  outside [LP,HP]:      identity (shadows below LP and highlights above HP pass untouched)

The "wow" is in choosing D/b/SP per image — that lives in the pairwise loop, not here.
"""
from __future__ import annotations

import numpy as np


def _gamma(b):
    # b < 0 -> gamma < 1 -> lifts faint signal (the astro direction); b > 0 -> protects.
    return float(np.exp(b / 2.0))


def ghs(x, D, b, SP, LP=0.0, HP=1.0, inverse=False):
    """Generalised-hyperbolic-spirit stretch on [0,1]. Strictly monotonic and invertible.

    Below LP and above HP the map is identity (protection); on [LP,HP] it applies the
    asinh-gamma stretch pivoted at SP, renormalised so the join points stay fixed.
    """
    x = np.asarray(x, np.float64)
    g = _gamma(b)
    gp = np.power(np.clip(SP, 1e-9, 1.0), g)

    def A(t):
        return np.arcsinh(D * (np.power(np.clip(t, 0.0, 1.0), g) - gp))

    a_lo, a_hi = A(LP), A(HP)
    span = (a_hi - a_lo) or 1e-12
    out = np.array(x, np.float64)
    mid = (x >= LP) & (x <= HP)
    if not inverse:
        t = (A(x[mid]) - a_lo) / span
        out[mid] = LP + (HP - LP) * t
    else:
        t = (x[mid] - LP) / (HP - LP if HP > LP else 1e-12)
        gv = np.sinh(a_lo + t * span) / D + gp
        out[mid] = np.power(np.clip(gv, 0.0, 1.0), 1.0 / g)
    return np.clip(out, 0.0, 1.0)


def normalize(img, lo_pct=0.0, hi_pct=100.0):
    """Scale a linear frame to [0,1] by percentile black/white points (pre-stretch helper)."""
    a = np.asarray(img, np.float64)
    lo = np.percentile(a, lo_pct)
    hi = np.percentile(a, hi_pct)
    return np.clip((a - lo) / (hi - lo + 1e-12), 0.0, 1.0)
