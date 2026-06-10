"""Gradient removal — gentle polynomial background model, subtracted per master.

M51's tidal bridge and tails are low-surface-brightness; an aggressive background
model subtracts them as "gradient" and the wow is gone (post-processing.md: use a
gentle model, protect the tails). So this stage is deliberately conservative:

  1. Sample the background on a coarse grid, sigma-clipping stars *out* of each tile
     and skipping any tile that touches the galaxy mask — the model never sees the
     signal it might eat.
  2. Fit a low-degree 2D polynomial, but **penalise only curvature** (total order >= 2):
     a true sky gradient is linear and we remove it fully; high-curvature terms are the
     ones that hug extended faint structure, so `smoothness` shrinks them toward zero.
  3. smoothness in [0,1]: 0 = exact least-squares poly, ->1 = model collapses toward a
     flat plane (subtracts almost nothing spatial). Default 0.7 = tail-safe.

Linear-domain only — runs while the data is still linear, before stretch.
"""
from __future__ import annotations

import numpy as np


def _poly_design(x, y, degree):
    """2D polynomial design matrix (cols) + the total order of each column."""
    cols, orders = [], []
    for i in range(degree + 1):
        for j in range(degree + 1 - i):
            cols.append((x ** i) * (y ** j))
            orders.append(i + j)
    return np.stack(cols, axis=-1), np.asarray(orders)


def _object_mask(img, mask, k_hi=2.5, grow=2):
    """Mask the provided region PLUS any pixel brighter than a robust sky+k*sigma.

    A circular galaxy mask cannot catch the off-centre companion (NGC 5195), the tidal
    bridge, or scattered bright stars — and if even a few object pixels survive into a
    background tile they drag its median up and tilt the whole fit. So we add a global
    high-threshold object mask (grown a little) on top, leaving only true sky for sampling.
    """
    from scipy.ndimage import binary_dilation

    sky = np.median(img[~mask]) if (~mask).any() else np.median(img)
    sig = 1.4826 * np.median(np.abs(img[~mask] - sky)) + 1e-9
    obj = mask | (img > sky + k_hi * sig) | ~np.isfinite(img) | (img == 0)
    if grow:
        obj = binary_dilation(obj, iterations=grow)
    return obj


def _sample_background(img, mask, n_samples, clip=2.5):
    """Robust background samples on a ~sqrt(n) grid; returns (xs, ys, vals) in pixels.

    Each tile contributes one point: the sigma-clipped median of its sky (non-object)
    pixels. Tiles that are mostly object/invalid are skipped, so the fit sees only sky.
    """
    H, W = img.shape
    omask = _object_mask(img, mask)
    g = max(2, int(round(np.sqrt(n_samples))))
    ys_edges = np.linspace(0, H, g + 1).astype(int)
    xs_edges = np.linspace(0, W, g + 1).astype(int)
    xs, ys, vals = [], [], []
    for yi in range(g):
        for xi in range(g):
            y0, y1, x0, x1 = ys_edges[yi], ys_edges[yi + 1], xs_edges[xi], xs_edges[xi + 1]
            v = img[y0:y1, x0:x1][~omask[y0:y1, x0:x1]]
            v = v[np.isfinite(v) & (v != 0)]
            if v.size < 8:
                continue
            med, sd = np.median(v), np.std(v) + 1e-9
            v = v[np.abs(v - med) < clip * sd]
            if v.size < 4:
                continue
            xs.append((x0 + x1) / 2.0)
            ys.append((y0 + y1) / 2.0)
            vals.append(np.median(v))
    return np.asarray(xs), np.asarray(ys), np.asarray(vals)


def background_model(img, mask=None, degree=2, n_samples=256, smoothness=0.7):
    """Fit and evaluate the smooth background over the full frame."""
    img = np.asarray(img, np.float64)
    H, W = img.shape
    if mask is None:
        mask = np.zeros((H, W), bool)
    sx, sy, sv = _sample_background(img, mask, n_samples)
    if sx.size < (degree + 1) * (degree + 2) // 2:
        return np.full((H, W), float(np.median(sv) if sv.size else np.median(img)))
    # normalise coords to [-1,1] for conditioning; penalise only order>=2 (curvature).
    nx, ny = sx / W * 2 - 1, sy / H * 2 - 1
    A, orders = _poly_design(nx, ny, degree)
    AtA = A.T @ A
    lam = smoothness * np.trace(AtA) / AtA.shape[0]
    AtA = AtA + np.diag(lam * (orders >= 2))
    coef = np.linalg.solve(AtA, A.T @ sv)
    gy, gx = np.mgrid[0:H, 0:W]
    fx, fy = gx / W * 2 - 1, gy / H * 2 - 1
    full, _ = _poly_design(fx, fy, degree)
    return (full @ coef).reshape(H, W)


def subtract_gradient(img, mask=None, degree=2, n_samples=256, smoothness=0.7):
    """Return img minus its background model (float32). The sky lands near zero."""
    model = background_model(img, mask=mask, degree=degree,
                             n_samples=n_samples, smoothness=smoothness)
    return (np.asarray(img, np.float64) - model).astype(np.float32)
