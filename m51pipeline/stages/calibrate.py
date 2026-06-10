"""Calibration stage — pedestal-subtract, flat-field, optional matched-dark.

Recipe (wiki/calibration.md, CONTRACT.md): IMX571-class data with no bias and
300s-only darks. LRGB lights (180s) get **flat only, no dark** (the 300s dark is
exposure-mismatched and unscalable without a bias — a tolerated approximation).
Halpha (300s) gets its **matched master dark**, which already carries the pedestal,
subtracted before flat division. Flats are pedestal-subtracted, combined within each
EXPTIME group, each group-master normalized to its own median, then median across
groups so the result sits at ~1.0. Output stays LINEAR float32.

Module-level helpers (`calibrate_channel`) wire this onto the on-disk contract; the
full orchestration lives in __main__.py (someone else's job).
"""
from __future__ import annotations

import numpy as np

from m51pipeline.io import fitsio, inventory

# Minimum *physical* flat response. A real normalized flat dips to ~0.5-0.7 in
# heavy vignette/dust; anything below this is a dead/cold defect (the real masters
# carry ~5 pixels at ~-0.0002, NEGATIVE). Dividing by those poisons the frame
# (-28M ADU) or, with abs(), flips the signal's sign. Clamp to the floor so the
# result stays bounded and finite (cosmetic's frame_mask then repairs the spike).
_FLOOR = 0.1


def build_master_dark(dark_arrays):
    """Median of the dark frames. Carries the pedestal (its median ~504 ADU)."""
    return np.median(np.stack([np.asarray(d, np.float32) for d in dark_arrays]), axis=0).astype(np.float32)


def build_master_flat(groups, pedestal):
    """Per-FILTER master flat from EXPTIME-grouped raw flats, normalized to ~1.0.

    For each EXPTIME group: subtract the pedestal, median-combine, then normalize
    that group-master to its own median (removing the group's absolute light level).
    The group-masters then share a common ~1.0 scale and are median-combined across
    groups. Grouping by EXPTIME is essential: a 30s flat and a 2s flat have wildly
    different ADU levels but the same vignette/dust *shape* — only the shape survives.
    """
    group_masters = []
    for _exptime, arrays in groups.items():
        stack = np.stack([np.asarray(a, np.float32) for a in arrays]) - float(pedestal)
        gm = np.median(stack, axis=0)
        norm = np.median(gm)
        group_masters.append(gm / norm if norm > _FLOOR else gm)
    mflat = np.median(np.stack(group_masters), axis=0).astype(np.float32)
    return mflat


def calibrate_light(light, master_flat, pedestal, master_dark=None):
    """Calibrate one raw light to a linear, flat-fielded float32 frame.

    LRGB (master_dark=None): subtract the synthetic pedestal, then divide by the flat.
    Halpha (master_dark given): subtract the matched master dark — which already
    contains the pedestal — then divide by the flat. Either way the additive offset
    is removed *before* the multiplicative flat correction, as flat-fielding is a
    division and (A+c)/(B+c) != A/B unless the offset is gone first.
    """
    light = np.asarray(light, np.float32)
    if master_dark is None:
        signal = light - float(pedestal)
    else:
        signal = light - np.asarray(master_dark, np.float32)
    flat = np.asarray(master_flat, np.float32)
    safe = np.where(flat < _FLOOR, _FLOOR, flat)  # rejects negative/dead pixels too
    return (signal / safe).astype(np.float32)


# ---------------------------------------------------------------------------
# Thin convenience: calibrate a whole channel onto the calibrated/ contract.
# ---------------------------------------------------------------------------
def calibrate_channel(frames, master_flat, pedestal, out_dir, master_dark=None):
    """Calibrate every Frame in a channel; write calibrated/{stem}.fits with cards.

    Writes float32 + cards PEDESTAL, FILTER. Returns the list of output paths.
    `master_dark` is passed only for the Halpha channel.
    """
    import os

    paths = []
    for fr in frames:
        data, hdr = fitsio.read_fits(fr.path)
        cal = calibrate_light(data, master_flat, pedestal, master_dark=master_dark)
        stem = inventory._stem(fr.path)
        out = os.path.join(out_dir, stem + ".fits")
        fitsio.write_fits(out, cal, header=hdr, PEDESTAL=float(pedestal), FILTER=fr.filt)
        paths.append(out)
    return paths
