"""LRGB — luminance/chrominance separation via CIELAB, then super-L substitution.

The eye reads detail from luminance and colour from chrominance (lrgb.md), so we combine
our deep super-L (the sharp, low-noise lightness) with the RGB colour. The clean way is
CIE L*a*b*: convert the stretched colour image to Lab, replace its L* with the stretched
super-L (blended by L_weight), keep a*/b*, convert back. A lightness mask spares the bright
core and star cores from saturation push (otherwise they bloat and lose colour).

CIELAB is hand-rolled (sRGB-primaries matrix, D65 white, the standard f()/f⁻¹) — ~40 lines,
exactly invertible (invariant i), no skimage. We treat the [0,1] working image as the RGB
to convert; absolute colourimetry is irrelevant for an aesthetic target, round-trip fidelity
is what matters.
"""
from __future__ import annotations

import numpy as np

# linear-RGB (sRGB primaries) -> XYZ, D65. Rows sum to the D65 white point.
_M = np.array([[0.4124564, 0.3575761, 0.1804375],
               [0.2126729, 0.7151522, 0.0721750],
               [0.0193339, 0.1191920, 0.9503041]])
_Minv = np.linalg.inv(_M)
_WHITE = _M @ np.array([1.0, 1.0, 1.0])     # reference white in XYZ
_EPS = 216.0 / 24389.0
_KAPPA = 24389.0 / 27.0


def _f(t):
    return np.where(t > _EPS, np.cbrt(t), (_KAPPA * t + 16.0) / 116.0)


def _finv(ft):
    t3 = ft ** 3
    return np.where(t3 > _EPS, t3, (116.0 * ft - 16.0) / _KAPPA)


def to_lab(rgb):
    """(H,W,3) in [0,1] -> Lab with L* in [0,100], a*/b* signed."""
    xyz = np.asarray(rgb, np.float64) @ _M.T
    f = _f(xyz / _WHITE)
    L = 116.0 * f[..., 1] - 16.0
    a = 500.0 * (f[..., 0] - f[..., 1])
    b = 200.0 * (f[..., 1] - f[..., 2])
    return np.stack([L, a, b], axis=-1)


def from_lab(lab):
    """Inverse of to_lab -> (H,W,3) in [0,1]."""
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    fy = (L + 16.0) / 116.0
    fx = fy + a / 500.0
    fz = fy - b / 200.0
    xyz = np.stack([_finv(fx), _finv(fy), _finv(fz)], axis=-1) * _WHITE
    return np.clip(xyz @ _Minv.T, 0.0, 1.0)


def lightness_mask(L, knee=0.6, softness=0.15):
    """Soft mask ~1 in shadows/midtones, ->0 over bright cores (protects core+stars)."""
    Ln = np.asarray(L, np.float64) / 100.0
    return np.clip(1.0 - (Ln - knee) / max(softness, 1e-6), 0.0, 1.0)


def lrgb_combine(rgb, superL, L_weight=0.9, saturation=1.3, mask_protect_core=True):
    """Substitute super-L as L*, keep RGB chroma, manage saturation with a core mask.

    rgb and superL are both stretched to [0,1]. L* becomes a blend of the colour image's
    own lightness and 100*superL (L_weight toward super-L); a*/b* are scaled by `saturation`,
    damped over the bright core when mask_protect_core is set.
    """
    lab = to_lab(rgb)
    Lnew = (1.0 - L_weight) * lab[..., 0] + L_weight * (np.clip(superL, 0.0, 1.0) * 100.0)
    if mask_protect_core:
        sat = 1.0 + (saturation - 1.0) * lightness_mask(Lnew)   # full in faint arms, gentle on core
    else:
        sat = np.full_like(Lnew, saturation)
    out = np.stack([Lnew, lab[..., 1] * sat, lab[..., 2] * sat], axis=-1)
    return from_lab(out)
