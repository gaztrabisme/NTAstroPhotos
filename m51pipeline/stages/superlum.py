"""Super-luminance — inverse-variance weighted mean of the broadband masters.

Our L (33 min) is thinner than R (45 min); leaning on L alone wastes SNR sitting
in the other channels. SNR adds in quadrature across independent exposures, so a
combined L+R+G+B luminance strictly dominates any single channel. Each channel is
weighted by 1/sigma^2 where sigma is its background noise estimate.

Halpha is EXCLUDED by the caller (config[superlum].channels) — narrowband in the
luminance desaturates the galaxy and blows the core; this function combines exactly
the masters it is handed.
"""
from __future__ import annotations

import numpy as np
from astropy.stats import sigma_clipped_stats


def _bkg_sigma(img):
    """Robust background sigma via sigma-clipped stats; guards a degenerate 0."""
    _, _, std = sigma_clipped_stats(np.asarray(img, dtype=np.float64), sigma=3.0)
    return float(std) if std > 0 else 1e-9


def super_luminance(masters):
    """Inverse-variance weighted mean over the channel masters in *masters*.

    *masters* is {channel_name: (H,W) ndarray}. Returns (H,W) float32. Weight per
    channel is 1/sigma_bkg^2, normalized to sum 1. Combined noise is lower than the
    best single input, so SNR beats the best single channel.
    """
    arrays = [np.asarray(m, dtype=np.float64) for m in masters.values()]
    w = np.array([1.0 / _bkg_sigma(a) ** 2 for a in arrays], dtype=np.float64)
    w /= w.sum()
    out = np.tensordot(w, np.stack(arrays), axes=(0, 0))
    return out.astype(np.float32)
