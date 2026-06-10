"""Colour calibration — Gaia-color white balance (a defensible alternative to SPCC).

Full passband SPCC convolves each star's Gaia XP spectrum through the *exact* filter +
QE curves. We have neither curve (data-verification.md / research spike a999b574), so
that convolution would be false precision. Instead we anchor to Gaia DR3 **standardised
synthetic photometry** (gaiadr3.synthetic_photometry_gspc): for matched stars we measure
our instrumental flux per channel, linearise the catalog magnitudes, and fit one robust
per-channel scalar that brings instrument onto the catalog's colour scale. Three numbers,
hand-rolled aperture photometry, no new heavy dependency — and strictly more honest than
guessing passbands. The residual zero-point error is fine for an aesthetic target and is
recorded (slope dispersion) rather than hidden.

Linear-domain only. apply_wb runs before the RGB combine.
"""
from __future__ import annotations

import numpy as np


def mag_to_flux(mag):
    """Linearise a magnitude to relative flux (zero-point cancels in the ratio fit)."""
    return np.power(10.0, -0.4 * np.asarray(mag, np.float64))


def measure_stars(img, coords, r_ap=4.0, r_in=6.0, r_out=10.0):
    """Hand-rolled aperture photometry: background-subtracted flux per star.

    Local sky = median of an annulus (robust to neighbours); flux = aperture sum minus
    sky*area. Stars too close to an edge or with a starved annulus return NaN and are
    dropped by the fit. No photutils — this is 30 lines of tensor ops.
    """
    img = np.asarray(img, np.float64)
    H, W = img.shape
    out = np.full(len(coords), np.nan)
    for i, (y, x) in enumerate(coords):
        y0, y1 = int(max(0, y - r_out)), int(min(H, y + r_out + 1))
        x0, x1 = int(max(0, x - r_out)), int(min(W, x + r_out + 1))
        sub = img[y0:y1, x0:x1]
        yy, xx = np.mgrid[y0:y1, x0:x1]
        d = np.hypot(yy - y, xx - x)
        ap, ann = d <= r_ap, (d >= r_in) & (d <= r_out)
        if ap.sum() < 1 or ann.sum() < 5:
            continue
        out[i] = float(sub[ap].sum() - np.median(sub[ann]) * ap.sum())
    return out


def fit_scalars(meas, cat, sigma=2.5):
    """Robust per-channel scalar s_c with s_c·meas ≈ cat (sigma-clipped median of ratios).

    Each channel is fit independently against its catalog reference flux; the ratio
    cat/meas is sigma-clipped to reject mismatched/variable stars, then median-collapsed.
    """
    s = {}
    for c in meas:
        ratio = np.asarray(cat[c], np.float64) / np.asarray(meas[c], np.float64)
        ratio = ratio[np.isfinite(ratio) & (ratio > 0)]
        if ratio.size == 0:
            s[c] = 1.0
            continue
        med, sd = np.median(ratio), np.std(ratio) + 1e-12
        keep = ratio[np.abs(ratio - med) < sigma * sd]
        s[c] = float(np.median(keep)) if keep.size else float(med)
    return s


def scalar_dispersion(meas, cat):
    """Per-channel robust fractional spread of the flux ratios — the honesty metric."""
    d = {}
    for c in meas:
        ratio = np.asarray(cat[c], np.float64) / np.asarray(meas[c], np.float64)
        ratio = ratio[np.isfinite(ratio) & (ratio > 0)]
        if ratio.size:
            d[c] = float(1.4826 * np.median(np.abs(ratio - np.median(ratio))) /
                         (np.median(ratio) + 1e-12))
    return d


def apply_wb(rgb, scalars, white_ref=(1.0, 1.0, 1.0), order=("Red", "Green", "Blue")):
    """Apply per-channel scalars (normalised to ~unity) times the aesthetic white_ref."""
    out = np.asarray(rgb, np.float64).copy()
    sc = np.array([scalars[c] for c in order], np.float64)
    sc = sc / (np.median(sc) + 1e-12)          # relative white balance, gain-agnostic
    wr = np.asarray(white_ref, np.float64)
    for i in range(3):
        out[..., i] *= sc[i] * wr[i]
    return out.astype(np.float32)
