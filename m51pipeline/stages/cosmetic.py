"""Cosmetic correction — LOAD-BEARING for this undithered M51 set.

Because the field is locked to the same sensor pixels on every frame (phase-corr=0,
no dither — see wiki/data-verification.md), fixed hot pixels are NOT scattered into
per-pixel outliers and so survive sigma-clipped integration as stationary dots. They
must be patched here, AFTER calibration and BEFORE registration, or they smear into
diagonal worm-trails once frames are shifted into alignment.

Two detectors, unioned:
  (a) dark-map  : master_dark > median + k * mad_std  — the stable defect population,
                  derived from the 300s master (valid as a *map* even for 180s lights).
  (b) frame-mask: |img - median_filter(img, size)| > sigma * mad_std(residual) — catches
                  per-frame hits and any defect the map missed.
Masked pixels are repaired from the size-3 median (a robust local estimate). Repair
returns (img, nfixed) and the channel helper writes card NHOTPIX. Release-blocking: test_c.
"""
from __future__ import annotations

import numpy as np
from astropy.stats import mad_std
from scipy.ndimage import median_filter


def dark_mask(master_dark, k):
    """Boolean hot-pixel map from the master dark: pixels k*mad_std above the median.

    mad_std is robust to the very outliers we're hunting, so the threshold isn't
    dragged up by the hot pixels themselves. A 300s map over-includes for 180s lights
    (flags a few that aren't hot at the shorter exposure) — the safe failure direction.
    """
    md = np.asarray(master_dark, np.float32)
    thresh = np.median(md) + float(k) * mad_std(md)
    return md > thresh


def frame_mask(img, sigma, size):
    """Per-frame hot-pixel mask: residual against a local median exceeds sigma*mad_std.

    The median filter estimates the spatially-smooth scene; a real star spans several
    pixels and survives, while a single-pixel spike leaves a large residual. mad_std of
    the residual sets a noise-robust threshold so faint structure isn't masked.
    """
    img = np.asarray(img, np.float32)
    resid = img - median_filter(img, size=int(size))
    thresh = float(sigma) * mad_std(resid)
    return np.abs(resid) > thresh


def repair(img, mask, size):
    """Replace masked pixels with the size-N median; return (repaired_img, nfixed).

    The median is computed over the whole frame (cheap, vectorized) and substituted
    only at masked locations, so unmasked pixels are byte-for-byte unchanged.
    """
    img = np.asarray(img, np.float32)
    mask = np.asarray(mask, bool)
    med = median_filter(img, size=int(size))
    out = np.where(mask, med, img).astype(np.float32)
    return out, int(mask.sum())


# ---------------------------------------------------------------------------
# Thin convenience: cosmetic-correct a whole channel onto the cosmetic/ contract.
# ---------------------------------------------------------------------------
def cosmetic_channel(cal_paths, out_dir, master_dark=None, dark_k=8.0, frame_sigma=3.5, size=3):
    """Apply union(dark-map, per-frame) repair to each calibrated frame.

    Reads calibrated/{stem}.fits, writes cosmetic/{stem}.fits + cards NHOTPIX, FILTER.
    `master_dark` enables the dark-map leg (LRGB uses the 300s master as a map only;
    pass None to rely on per-frame detection alone). Returns list of output paths.
    """
    import os

    from m51pipeline.io import fitsio

    dmask = dark_mask(master_dark, dark_k) if master_dark is not None else None
    paths = []
    for cp in cal_paths:
        data, hdr = fitsio.read_fits(cp)
        fmask = frame_mask(data, frame_sigma, size)
        mask = fmask if dmask is None else (fmask | dmask)
        fixed, nfix = repair(data, mask, size)
        stem = os.path.basename(cp).split(".", 1)[0]
        out = os.path.join(out_dir, stem + ".fits")
        fitsio.write_fits(out, fixed, header=hdr, NHOTPIX=nfix, FILTER=hdr.get("FILTER", "?"))
        paths.append(out)
    return paths
