"""Hα blend — fold continuum-subtracted Hα into Red so the HII knots glow (the wow lever).

narrowband.md (adversarially corrected): blend pureHa into RED via max() or a weighted add,
NOT screen; Hα-into-luminance is discouraged for galaxies. We default to the owned non-starless
path — `max(R, w·pureHa)` — which mostly avoids magenta halos because pureHa is already ~black
on stars after continuum subtraction; magenta_control is the backstop for whatever leaks.

recipe just maps to a default weight band (subtle/bold/dramatic, narrowband.md) — the exact w
is a pairwise knob, validated against a real M51 reference before shipping.
"""
from __future__ import annotations

import numpy as np

_RECIPE_W = {"subtle": 0.4, "bold": 0.7, "dramatic": 0.9}


def blend_red(rgb, pure_ha, w=0.4, w_lum=0.0):
    """max(R, w·pureHa) into the red channel; optional knot-masked touch into luminance.

    rgb is the stretched [0,1] colour image; pure_ha is the stretched continuum-subtracted
    Hα (also [0,1]). The max keeps real red detail while letting line emission light up where
    it is genuinely brighter. w_lum (default 0) optionally lifts the green+blue a touch where
    Hα is strong, deepening the glow without the magenta a pure-red add can cause.
    """
    out = np.asarray(rgb, np.float64).copy()
    ha = np.clip(np.asarray(pure_ha, np.float64), 0.0, 1.0)
    out[..., 0] = np.maximum(out[..., 0], w * ha)
    if w_lum > 0:
        lift = w_lum * ha
        out[..., 1] = np.clip(out[..., 1] + 0.3 * lift, 0.0, 1.0)
        out[..., 2] = np.clip(out[..., 2] + 0.2 * lift, 0.0, 1.0)
    return np.clip(out, 0.0, 1.0)


def magenta_control(rgb, amount=1.0):
    """Clamp magenta (R and B both exceeding G) toward neutral — kills Hα-blend star halos.

    Where green is the minimum channel, pull red+blue toward green by `amount`; this is the
    colour-space cousin of SCNR for the magenta cast, leaving genuine red nebulosity (where
    blue is low) untouched.
    """
    out = np.asarray(rgb, np.float64).copy()
    r, g, b = out[..., 0], out[..., 1], out[..., 2]
    excess = np.minimum(r, b) - g                      # >0 only where both R,B exceed G (magenta)
    cap = np.clip(excess, 0.0, None) * amount
    out[..., 0] = r - np.minimum(cap, r - g).clip(0)
    out[..., 2] = b - np.minimum(cap, b - g).clip(0)
    return np.clip(out, 0.0, 1.0)


def recipe_weight(recipe, fallback=0.4):
    return _RECIPE_W.get(recipe, fallback)
