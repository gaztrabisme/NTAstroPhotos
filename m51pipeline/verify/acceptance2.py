"""Phase-A acceptance — the metric gate for the *linear* half of Half 2.

Phase A still has right answers (flat background, neutral sky, a real astrometric
solution, finite data), so it is gated like Half 1. The aesthetic half (B/C) is NOT
gated here — its acceptance record is the human pairwise log. Run after render --phase a.

Run: .venv/bin/python -m m51pipeline.verify.acceptance2 --config m51pipeline/config.toml
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np

from ..io import fitsio


def _load(cfg_path):
    import tomllib
    with open(cfg_path, "rb") as f:
        cfg = tomllib.load(f)
    a_dir = os.path.join(cfg["paths"]["output_root"], "half2", "phaseA")
    with open(os.path.join(a_dir, "manifest_phaseA.json")) as f:
        man = json.load(f)
    return cfg, man, a_dir


def check_platesolve(man):
    """The WCS fit closed below one pixel on a real (sigma-clipped) star set."""
    rms, n = man["platesolve_rms_px"], man["platesolve_nmatch"]
    return (rms < 1.0 and n >= 8), f"rms={rms:.3f}px on {n} stars (gate <1px, >=8 stars)"


def check_wb_quality(man):
    """White balance fit used enough stars; per-channel ratio dispersion is reported.

    Blue is expected to be the weakest (faint, star-poor); we PASS up to 0.30 and name
    any channel above it so the colour honesty is explicit, not buried.
    """
    n = man["n_wb_stars"]
    disp = man["wb_dispersion"]
    weak = [c for c, v in disp.items() if v > 0.30]
    ok = n >= 8 and not weak
    txt = f"{n} gspc stars; dispersion " + " ".join(f"{c}={v:.2f}" for c, v in disp.items())
    return ok, txt + (f"; WEAK: {weak}" if weak else "")


def check_background_flat(cfg, a_dir):
    """Each linear channel's residual *sky* gradient is gone — swing < a few x sky noise.

    The sky is isolated the same way the remover sampled it (object-clipped); measuring
    through the companion or tidal bridge would report their real light as 'gradient'.
    """
    rows, ok = [], True
    for c in ("Red", "Green", "Blue"):
        img = fitsio.read_fits(os.path.join(a_dir, f"lin_{c}.fits"))[0].astype(np.float64)
        H, W = img.shape
        yy, xx = np.mgrid[0:H, 0:W]
        outer = ((yy - H / 2) ** 2 + (xx - W / 2) ** 2) > (0.42 * min(H, W)) ** 2
        b0 = img[outer]
        sky = np.median(b0)
        sig = 1.4826 * np.median(np.abs(b0 - sky)) + 1e-9
        sel = outer & (img < sky + 2.5 * sig) & (img > sky - 4 * sig)   # sky only
        b = img[sel]
        A = np.c_[xx[sel], yy[sel], np.ones(b.size)]
        coef, *_ = np.linalg.lstsq(A, b, rcond=None)
        ptp = abs(coef[0]) * W + abs(coef[1]) * H
        good = ptp < 3.0 * sig
        ok &= good
        rows.append(f"{c}: swing={ptp:.1f}ADU ({ptp / sig:.1f}x noise)" + ("" if good else " !"))
    return ok, "  ".join(rows)


def check_finite(cfg, a_dir):
    """No NaN/Inf escaped into any linear product (WB, SCNR, continuum sub stay bounded)."""
    bad = []
    for name in ("lin_Red", "lin_Green", "lin_Blue", "lin_pureHa", "lin_superL"):
        img = fitsio.read_fits(os.path.join(a_dir, f"{name}.fits"))[0]
        if not np.all(np.isfinite(img)):
            bad.append(name)
    return (not bad), (f"all finite" if not bad else f"non-finite in {bad}")


def main():
    ap = argparse.ArgumentParser(prog="m51pipeline.verify.acceptance2")
    ap.add_argument("--config", default="m51pipeline/config.toml")
    cfg, man, a_dir = _load(ap.parse_args().config)
    checks = [
        ("plate-solve RMS < 1px", lambda: check_platesolve(man)),
        ("white-balance quality", lambda: check_wb_quality(man)),
        ("background flatness", lambda: check_background_flat(cfg, a_dir)),
        ("linear products finite", lambda: check_finite(cfg, a_dir)),
    ]
    print(f"\nPhase-A acceptance — {a_dir}\n" + "=" * 70)
    allok = True
    for name, fn in checks:
        ok, detail = fn()
        allok &= ok
        print(f"[{'PASS' if ok else 'FAIL'}] {name}\n        {detail}")
    print("=" * 70)
    print("RESULT:", "ALL PASS" if allok else "FAILURES PRESENT")
    return 0 if allok else 1


if __name__ == "__main__":
    raise SystemExit(main())
