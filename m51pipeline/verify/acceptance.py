"""Real-data acceptance checks — run AFTER the end-to-end pipeline.

Synthetic invariants (verify/invariants.py) prove the math; these prove the run on the
actual M51 frames behaved. Each check prints PASS/FAIL with evidence. The hot-pixel
checks are RELEASE-BLOCKING (undithered data => a missed hot pixel becomes a worm-trail).

Run: .venv/bin/python -m m51pipeline.verify.acceptance --config m51pipeline/config.toml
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
    out = cfg["paths"]["output_root"]
    with open(os.path.join(out, "run-manifest.json")) as f:
        manifest = json.load(f)
    return cfg, manifest, out


def _coord_clean(img, y, x, r=4, k=3.0):
    """True if pixel (y,x) is within k*std of its surrounding neighborhood median."""
    y0, y1 = max(0, y - r), min(img.shape[0], y + r + 1)
    x0, x1 = max(0, x - r), min(img.shape[1], x + r + 1)
    nb = img[y0:y1, x0:x1].astype(np.float64)
    center = float(img[y, x])
    ring = np.concatenate([nb[0], nb[-1], nb[:, 0], nb[:, -1]])  # border = neighborhood
    return abs(center - np.median(ring)) <= k * (np.std(ring) + 1e-9), center, float(np.median(ring))


def check_hotpix_cosmetic(cfg, out):
    """RELEASE-BLOCKING: the 5 known hot coords are clean in EVERY cosmetic frame."""
    coords = [tuple(c) for c in cfg["cosmetic"]["known_coords"]]
    cos_dir = os.path.join(out, "intermediates", "cosmetic")
    paths = fitsio.list_frames(os.path.join(cos_dir, "*.fits"))
    worst = 0.0
    bad = []
    for p in paths:
        img = fitsio.read_fits(p)[0]
        for (y, x) in coords:
            ok, center, med = _coord_clean(img, y, x)
            worst = max(worst, abs(center - med))
            if not ok:
                bad.append((os.path.basename(p), (y, x), center, med))
    return (not bad), f"{len(paths)} frames x {len(coords)} coords; worst |dev|={worst:.1f} ADU; {len(bad)} violations"


def check_hotpix_masters(cfg, out):
    """The 5 hot coords (mapped to binned scale) are clean in every final master."""
    coords = [tuple(c) for c in cfg["cosmetic"]["known_coords"]]
    f = cfg["binning"]["factor"] if cfg["binning"]["apply"] == "post" else 1
    bad = []
    for filt in cfg["filters"]["lights"] + ["superL"]:
        p = os.path.join(out, "masters", f"master_{filt}.fits")
        if not os.path.exists(p):
            continue
        img = fitsio.read_fits(p)[0]
        for (y, x) in coords:
            ok, c, m = _coord_clean(img, y // f, x // f)
            if not ok:
                bad.append((filt, (y // f, x // f), c, m))
    return (not bad), f"{len(coords)} coords across all masters; {len(bad)} violations"


def check_survivors(cfg, manifest):
    """Each master integrated exactly nlights - |cull| subs (no silent frame loss)."""
    rows, ok = [], True
    for filt, ch in manifest["channels"].items():
        ncull = len(cfg["cull"].get(filt, []))
        expect = ch["nlights"] - ncull
        got = ch.get("nsub", -1)
        ok &= (got == expect)
        rows.append(f"{filt}:{got}/{expect}")
    return ok, "  ".join(rows)


def check_snr_trend(cfg, out):
    """Each binned master's background noise is below a single sub's (SNR improved)."""
    rows, ok = [], True
    for filt in cfg["filters"]["lights"]:
        reg = fitsio.list_frames(os.path.join(out, "intermediates", "registered", filt, "*.fits"))
        master = fitsio.read_fits(os.path.join(out, "masters", f"master_{filt}.fits"))[0]
        sub = fitsio.read_fits(reg[0])[0]
        # robust background sigma via MAD on a corner (avoid the galaxy), ignoring the
        # 0-fill ring left by non-wrapping registration so it doesn't inflate the estimate.
        def bsig(a):
            c = a[: a.shape[0] // 4, : a.shape[1] // 4]
            c = c[c != 0]
            return 1.4826 * np.median(np.abs(c - np.median(c)))
        ns, nm = bsig(sub), bsig(master)
        ok &= (nm < ns)
        rows.append(f"{filt}: master {nm:.1f} < sub {ns:.1f}" if nm < ns else f"{filt}: !{nm:.1f}>={ns:.1f}")
    return ok, "  ".join(rows)


def check_previews(cfg, out):
    """A PNG exists and is non-trivial for every master + super-L."""
    pdir = os.path.join(out, "previews")
    names = [f"master_{f}.png" for f in cfg["filters"]["lights"]] + ["master_superL.png"]
    missing = [n for n in names if not (os.path.exists(os.path.join(pdir, n))
                                        and os.path.getsize(os.path.join(pdir, n)) > 1000)]
    return (not missing), f"{len(names) - len(missing)}/{len(names)} previews present"


def main():
    ap = argparse.ArgumentParser(prog="m51pipeline.verify.acceptance")
    ap.add_argument("--config", default="m51pipeline/config.toml")
    cfg, manifest, out = _load(ap.parse_args().config)

    checks = [
        ("hotpix in cosmetic frames (BLOCKING)", lambda: check_hotpix_cosmetic(cfg, out)),
        ("hotpix in final masters (BLOCKING)", lambda: check_hotpix_masters(cfg, out)),
        ("survivor counts", lambda: check_survivors(cfg, manifest)),
        ("SNR trend (master < sub noise)", lambda: check_snr_trend(cfg, out)),
        ("previews present", lambda: check_previews(cfg, out)),
    ]
    print(f"\nAcceptance — output: {out}\n" + "=" * 70)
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
