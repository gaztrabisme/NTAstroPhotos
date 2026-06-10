"""Render — config-driven orchestration of Half 2. Pure glue, no new math.

Linear masters + [half2.*] -> calibrated linear color (Phase A) -> aesthetic image
(Phase B). Phase A is metric-gated (acceptance2). Phase B is human-gated (the pairwise
logger). Every number comes from config.toml; this file only sequences the stage
primitives and writes intermediates so each step is inspectable.

Run Phase A:  .venv/bin/python -m m51pipeline.tune.render --config m51pipeline/config.toml --phase a
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import tomllib

import numpy as np

from ..io import fitsio
from ..stages import (color, colorcal, crop, finish, gradient, hablend,
                      hacontinuum, lrgb, platesolve, preview, stretch)


def _load_cfg(path):
    with open(path, "rb") as f:
        return tomllib.load(f)


def _field_center(master_hdr, data_root):
    """Field RA/DEC (deg) from the reference frame's raw header (all lights are M51).

    Prefer the registration reference frame named in the master; fall back to the first
    top-level raw light that carries pointing cards (the masters drop OBJCTRA on combine).
    """
    from astropy.coordinates import SkyCoord

    ref = str(master_hdr.get("REFFRAME", "")).strip()
    candidates = (glob.glob(os.path.join(data_root, f"*{ref}*.fit")) if ref else []) \
        + sorted(glob.glob(os.path.join(data_root, "*.fit")))
    for p in candidates:
        h = fitsio.read_fits(p)[1]
        if "OBJCTRA" in h and "OBJCTDEC" in h:
            c = SkyCoord(h["OBJCTRA"], h["OBJCTDEC"], unit=("hourangle", "deg"))
            return float(c.ra.deg), float(c.dec.deg)
    raise RuntimeError("no raw light frame with OBJCTRA/OBJCTDEC found for the field prior")


def _galaxy_mask(shape, r):
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]]
    cy, cx = shape[0] / 2.0, shape[1] / 2.0
    return (yy - cy) ** 2 + (xx - cx) ** 2 < r ** 2


def phase_a(cfg, out_root):
    """Linear foundation: crop -> gradient -> plate-solve -> Gaia WB -> color combine."""
    h2 = cfg["half2"]
    mroot = os.path.join(out_root, "masters")
    names = ["Red", "Green", "Blue", "Halpha", "superL"]
    masters = {n: fitsio.read_fits(os.path.join(mroot, f"master_{n}.fits"))[0] for n in names}
    _, ref_hdr = fitsio.read_fits(os.path.join(mroot, "master_superL.fits"))
    a_dir = os.path.join(out_root, "half2", "phaseA")
    os.makedirs(a_dir, exist_ok=True)

    # 1) compute the shared crop bbox, but DON'T apply it yet — solve + colour-calibrate on
    # the FULL field so the star-poor frame keeps every Gaia star it has; crop the outputs last.
    bbox = crop.autocrop(masters, pad=h2["crop"]["pad"])
    shape = masters["superL"].shape

    # 2) plate-solve on the RAW (pre-gradient) super-L: detection needs the original
    # background statistics — gradient removal inflates the MAD via the unmasked galaxy and
    # starves the detector. The WCS is translation-invariant to that subtraction anyway.
    crval = _field_center(ref_hdr, cfg["paths"]["data_root"])
    ps = h2["platesolve"]
    xy, _flux = platesolve.find_peaks(masters["superL"], n=ps["n_peaks"], min_sep=6)
    solve_cat = platesolve.gaia_cone(crval, ps["search_radius_deg"],
                                     os.path.join(out_root, ps["solve_cache"]),
                                     (5.0, ps["solve_mag_limit"]), synthetic=False)
    wcs, rms, nmatch = platesolve.solve_wcs(xy, np.c_[solve_cat["ra"], solve_cat["dec"]],
                                            crval, shape, ps["scale_arcsec"])
    gaia = platesolve.gaia_cone(crval, ps["search_radius_deg"],
                                os.path.join(out_root, ps["cache"]),
                                h2["colorcal"]["mag_range"], synthetic=True)

    # 3) Gaia-color white balance — photometer on the FULL masters (keeps every star), before
    # any crop/gradient. Aperture photometry is locally-background-subtracted, so it is robust
    # to the not-yet-removed sky gradient.
    gx, gy = wcs.wcs_world2pix(np.asarray(gaia["ra"]), np.asarray(gaia["dec"]), 0)
    m = 12 < gx
    m &= (gx < shape[1] - 12) & (gy > 12) & (gy < shape[0] - 12)
    coords = np.c_[gy[m], gx[m]]
    jkc = {"Red": "r_jkc_mag", "Green": "v_jkc_mag", "Blue": "b_jkc_mag"}
    meas = {c: colorcal.measure_stars(masters[c], coords) for c in jkc}
    cat = {c: colorcal.mag_to_flux(np.asarray(gaia[jkc[c]])[m]) for c in jkc}
    good = np.all([np.isfinite(meas[c]) & (meas[c] > 0) for c in jkc], axis=0)
    meas = {c: meas[c][good] for c in jkc}
    cat = {c: cat[c][good] for c in jkc}
    scalars = colorcal.fit_scalars(meas, cat, sigma=h2["colorcal"]["sigma_clip"])
    disp = colorcal.scalar_dispersion(meas, cat)

    # 4) CROP to the common valid region BEFORE gradient removal. Super-L dims toward the edges
    # where the shifted channels don't overlap (centre=4 channels, edge=Lum only); fitting that
    # falloff corrupts the polynomial into a ramp. On the cropped common region the background
    # is uniform, so the degree-2 model is clean.
    masters = {n: crop.apply_crop(masters[n], bbox) for n in names}
    gmask = _galaxy_mask(masters["superL"].shape, h2["gradient"]["galaxy_mask_r"])
    if h2["gradient"]["enabled"]:
        for n in names:
            masters[n] = gradient.subtract_gradient(
                masters[n], mask=gmask, degree=h2["gradient"]["degree"],
                n_samples=h2["gradient"]["n_samples"], smoothness=h2["gradient"]["smoothness"])

    # 5) colour combine on the cropped, gradient-removed channels
    rgb = color.combine_rgb(masters["Red"], masters["Green"], masters["Blue"])
    rgb = colorcal.apply_wb(rgb, scalars, white_ref=h2["colorcal"]["white_ref"])
    rgb = color.scnr(rgb, amount=h2["color"]["scnr"])
    rgb = color.background_neutralize(rgb)        # equalise per-channel sky -> neutral dark bg
    rgb = color.chroma_denoise(rgb, sigma=h2["color"]["chroma_sigma"])

    # 6) linear Hα continuum subtraction (feeds the Phase-B blend)
    k = hacontinuum.auto_k(masters["Halpha"], masters["Red"], tuple(h2["hacontinuum"]["k_bounds"])) \
        if h2["hacontinuum"]["k"] == "auto" else float(h2["hacontinuum"]["k"])
    pure_ha = hacontinuum.continuum_subtract(masters["Halpha"], masters["Red"], k)

    # persist linear products (already cropped) + diagnostics
    for i, c in enumerate(("Red", "Green", "Blue")):
        fitsio.write_fits(os.path.join(a_dir, f"lin_{c}.fits"), rgb[..., i],
                          header=ref_hdr, WB_SCALE=float(scalars[c]), WB_DISP=float(disp.get(c, 0)))
    fitsio.write_fits(os.path.join(a_dir, "lin_pureHa.fits"), pure_ha, header=ref_hdr, HA_K=k)
    fitsio.write_fits(os.path.join(a_dir, "lin_superL.fits"), masters["superL"], header=ref_hdr)
    preview.save_png(rgb_to_gray(rgb), os.path.join(a_dir, "lin_rgb.png"))
    manifest = {"bbox": list(bbox), "platesolve_rms_px": rms, "platesolve_nmatch": int(nmatch),
                "wb_scalars": {k2: float(v) for k2, v in scalars.items()},
                "wb_dispersion": {k2: float(v) for k2, v in disp.items()},
                "ha_k": float(k), "n_wb_stars": int(good.sum()), "field_center": list(crval)}
    with open(os.path.join(a_dir, "manifest_phaseA.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    print("Phase A:", json.dumps(manifest, indent=2))
    return manifest


def ai_superL(cfg, out_root):
    """Optional Phase D: AI decon → denoise on the linear super-L. Writes lin_superL_ai.fits.

    The wiki's load-bearing ordering rule — decon on LINEAR data BEFORE denoise, both BEFORE the
    stretch ("after stretching the PSF relationships are gone") — is enforced here by the op
    sequence, not left to config. Each op is a graceful-skip remote call (stages/ai_tail): if the
    box is down the chain degrades to the owned super-L and phase_b proceeds on owned data.

    Returns the produced _ai path, or None when disabled / all-none / fully-skipped. A stale _ai
    from a prior run is removed when nothing is produced, so an A/B toggle is deterministic.
    """
    from ..stages import ai_tail

    a_dir = os.path.join(out_root, "half2", "phaseA")
    ai_path = os.path.join(a_dir, "lin_superL_ai.fits")
    ai = cfg["half2"].get("ai", {})
    ops = [o for o in ("decon", "denoise") if ai.get(o, "none") != "none"]
    if not ai.get("enabled", False) or not ops:
        return None
    src = os.path.join(a_dir, "lin_superL.fits")
    if not os.path.exists(src):
        print("[ai] lin_superL.fits missing — run Phase A first; skipping AI tail")
        return None
    cur = src
    for op in ops:                                  # decon BEFORE denoise — do not reorder
        cur = ai_tail.run_remote(cur, os.path.join(a_dir, f"lin_superL_{op}.fits"), op, cfg)
    if cur == src:                                  # every op skipped (box down) — no AI product
        if os.path.exists(ai_path):
            os.remove(ai_path)                      # don't let a stale _ai shadow the owned super-L
        print("[ai] all ops skipped — phase_b will use owned super-L")
        return None
    import shutil
    shutil.copyfile(cur, ai_path)
    print(f"[ai] super-L AI tail ({' -> '.join(ops)}) -> {ai_path}")
    return ai_path


def starless_candidate(cfg, out_root, name="m51"):
    """A/B candidate ONLY: StarNet2 star removal on the FINISHED (stretched) hero PNG.

    Deliberately NOT wired into the stretch path. The wiki (narrowband.md) warns AI star removal
    "eats HII knots" on galaxies — the spike confirmed StarNet pulls some galaxy-core signal into
    the star layer. So this produces `{name}_starless.png` + a star mask for side-by-side human QC
    (knots/core must survive) and never auto-ships. Graceful-skips if the box is down.
    """
    from ..stages import ai_tail

    b_dir = os.path.join(out_root, "half2", "phaseB")
    src = os.path.join(b_dir, f"{name}_sRGB.png")
    if not os.path.exists(src):
        print(f"[starless] {src} missing — run Phase B first")
        return None
    out = os.path.join(b_dir, f"{name}_starless.png")
    mask = os.path.join(b_dir, f"{name}_starmask.png")
    res = ai_tail.run_remote(src, out, "starless", cfg, mask_out=mask)
    if res == out:
        print(f"[starless] QC candidate -> {out}\n[starless]  ⚠ compare HII knots + cores vs {src} "
              "before using; discard if galaxy signal was removed (wiki).")
    return res


def superL_name(h2, a_dir):
    """Which super-L FITS phase_b reads — the byte-identical gate, isolated for testing.

    Prefer the AI tail's `lin_superL_ai.fits` ONLY when AI is enabled AND that file exists; in
    every other case return the owned `lin_superL.fits`. So with `[half2.ai] enabled=false` the
    luminance source is exactly the owned super-L and the render is byte-identical to the owned
    hero — AI is truly opt-in. (GraXpert rescales its output to [0,1]; harmless here — the super-L
    only feeds the percentile normalise in the luminance stretch, which is scale-invariant.)
    """
    if h2.get("ai", {}).get("enabled", False) and os.path.exists(os.path.join(a_dir, "lin_superL_ai.fits")):
        return "lin_superL_ai.fits"
    return "lin_superL.fits"


def ab_ai(cfg, out_root, name="m51"):
    """A/B harness: render the hero twice — owned (ai off) vs AI tail (ai on) — into one sheet.

    Nothing auto-ships. The owned 16-bit TIFF stays the archival master; the AI render is a
    labelled candidate the human picks from the contact sheet. We deep-copy the config so the
    two renders can't share mutable state, and force the AI side ON with a sensible default pair
    (decon -> denoise) if the config left both ops "none" — otherwise the "ai" panel would be a
    duplicate of "owned". If the box is unreachable, ai_superL graceful-skips and the AI panel
    simply equals owned (still an honest, non-crashing A/B).
    """
    import copy
    from .pairwise import contact_sheet

    b_dir = os.path.join(out_root, "half2", "phaseB")
    panels = []
    for tag, on in (("owned", False), ("ai", True)):
        c = copy.deepcopy(cfg)
        ai = c["half2"].setdefault("ai", {})
        ai["enabled"] = on
        if on and all(ai.get(o, "none") == "none" for o in ("decon", "denoise")):
            ai["decon"], ai["denoise"] = "graxpert", "graxpert"   # don't render a duplicate panel
        if on:
            ai_superL(c, out_root)
        phase_b(c, out_root, out_name=f"{name}_{tag}")
        panels.append(os.path.join(b_dir, f"{name}_{tag}_sRGB.png"))
    sheet = os.path.join(b_dir, f"{name}_ab_ai.png")
    contact_sheet(panels, ["owned", "AI tail"], sheet)
    print(f"[ab-ai] owned vs AI -> {sheet}  (human picks; owned TIFF stays the master)")
    return sheet


def rgb_to_gray(rgb):
    return np.asarray(rgb, np.float64) @ np.array([0.299, 0.587, 0.114])


def _ghs(n, p):
    return stretch.ghs(n, D=p["D"], b=p["b"], SP=p["SP"], LP=p["LP"], HP=p["HP"])


def _stretch_rgb(lin, channels, sp_cfg, black_pct, white_pct):
    """Stretch R/G/B through ONE shared black/white point and ONE transfer.

    Per-channel percentile normalisation re-balances the channels arbitrarily and throws
    away the calibrated colour (a green/cyan cast + crushed red). A shared black/white from
    the joint RGB distribution plus the same GHS curve on all three preserves R:G:B ratios.
    """
    stack = np.stack([np.asarray(lin[c], np.float64) for c in channels])
    blk, wht = np.percentile(stack, black_pct), np.percentile(stack, white_pct)
    norm = np.clip((stack - blk) / (wht - blk + 1e-12), 0.0, 1.0)
    return np.stack([_ghs(norm[i], sp_cfg) for i in range(len(channels))], axis=-1)


def phase_b(cfg, out_root, out_name="m51"):
    """Aesthetic image: stretch -> LRGB(Lab) -> Hα blend -> finish/export. Reads Phase-A linears.

    No metric gate here — the acceptance record is the human pairwise log. This function is
    pure config-driven orchestration so a tuning step is a one-line diff in [half2.*].
    """
    h2 = cfg["half2"]
    a_dir = os.path.join(out_root, "half2", "phaseA")
    b_dir = os.path.join(out_root, "half2", "phaseB")
    os.makedirs(b_dir, exist_ok=True)
    lin = {n: fitsio.read_fits(os.path.join(a_dir, f"lin_{n}.fits"))[0]
           for n in ("Red", "Green", "Blue", "pureHa")}
    sL = superL_name(h2, a_dir)
    if sL != "lin_superL.fits":
        print(f"[phase_b] luminance from AI super-L: {sL}")
    lin["superL"] = fitsio.read_fits(os.path.join(a_dir, sL))[0]

    # Aesthetic colour balance on top of the (photometric) Gaia WB. Blue is calibrated on the
    # fewest/faintest stars (highest dispersion) so the WB result skews red. "auto" measures the
    # bright-galaxy channel ratios and neutralises the core (so saturation later reveals real hue,
    # not a red wash); a [r,g,b] list overrides. Then re-zero the sky so the background stays
    # neutral. balance="auto" + neutralize is the shipped recipe; [1,1,1] = pure Gaia WB.
    cb = h2["color"].get("balance", [1.0, 1.0, 1.0])
    if cb == "auto":
        cb = color.auto_balance(lin["Red"], lin["Green"], lin["Blue"],
                                pct=h2["color"].get("balance_pct", 99.5),
                                blue_boost=h2["color"].get("balance_blue", 1.0))
    for i, c in enumerate(("Red", "Green", "Blue")):
        lin[c] = np.asarray(lin[c], np.float64) * cb[i]
    if h2["color"].get("balance_neutralize", False):
        cube = color.background_neutralize(np.stack([lin["Red"], lin["Green"], lin["Blue"]], -1))
        for i, c in enumerate(("Red", "Green", "Blue")):
            lin[c] = cube[..., i]

    st, sb, wp = h2["stretch"], h2["stretch"]["black_pct"], h2["stretch"]["white_pct"]
    rgb = _stretch_rgb(lin, ("Red", "Green", "Blue"), st["rgb"], sb, wp)
    superL_s = _ghs(stretch.normalize(lin["superL"], sb, wp), st["superL"])
    pure_ha_s = _ghs(stretch.normalize(lin["pureHa"], sb, wp), st["rgb"])

    lc = h2["lrgb"]
    img = lrgb.lrgb_combine(rgb, superL_s, L_weight=lc["L_weight"],
                            saturation=lc["saturation"], mask_protect_core=lc["mask_protect_core"])
    hb = h2["hablend"]
    w = hablend.recipe_weight(hb["recipe"], hb["w"]) if hb["recipe"] in ("subtle", "bold", "dramatic") else hb["w"]
    img = hablend.blend_red(img, pure_ha_s, w=w, w_lum=hb["w_lum"])
    if hb["magenta_control"]:
        img = hablend.magenta_control(img)

    # Heavy post-combine chroma blur: the eye reads detail from luminance, so colour speckle can
    # be smoothed hard with no loss of sharpness — this is what lets the saturation below be bold.
    cps = h2["color"].get("chroma_post", 0.0)
    if cps and cps > 0:
        img = color.chroma_denoise(img, sigma=cps)

    fn = h2["finish"]
    img = finish.saturate(img, fn["saturation"])
    # Sky chroma gate AFTER the final saturate, so colour can't be re-introduced into the sky.
    if fn.get("sky_chroma_hi", 0.0) > 0:
        img = finish.sky_chroma_gate(img, fn.get("sky_chroma_lo", 0.05), fn["sky_chroma_hi"])
    img = finish.local_contrast(img, fn["local_contrast"])
    hc = fn.get("hero_crop", "none")
    if hc == "auto":
        bbox = finish.auto_hero_bbox(rgb_to_gray(img), pad=fn.get("hero_pad", 0.1))
        if bbox:
            img = finish.hero_crop(img, bbox)
    elif isinstance(hc, list) and any(hc):
        img = finish.hero_crop(img, hc)
    paths = finish.export(img, b_dir, stem=out_name, formats=tuple(fn["export"]))
    preview.save_png(rgb_to_gray(img), os.path.join(b_dir, f"{out_name}_preview.png"), mode="linear")
    from PIL import Image
    Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)).save(
        os.path.join(b_dir, f"{out_name}_color.png"))
    print(f"Phase B: ha_w={w:.2f} -> {paths + [os.path.join(b_dir, out_name + '_color.png')]}")
    return img


def main():
    ap = argparse.ArgumentParser(prog="m51pipeline.tune.render")
    ap.add_argument("--config", default="m51pipeline/config.toml")
    ap.add_argument("--phase", default="ab", choices=["a", "b", "ab"])
    ap.add_argument("--name", default="m51")
    ap.add_argument("--starless", action="store_true",
                    help="also produce a StarNet2 starless A/B candidate from the hero (QC only)")
    ap.add_argument("--ab-ai", action="store_true", dest="ab_ai",
                    help="render owned vs AI-tail side-by-side into one contact sheet (nothing ships)")
    args = ap.parse_args()
    cfg = _load_cfg(args.config)
    out = cfg["paths"]["output_root"]
    if args.ab_ai:                   # standalone A/B: renders both panels itself, ignores --phase
        ab_ai(cfg, out, name=args.name)
        return 0
    if "a" in args.phase:
        phase_a(cfg, out)
    if "b" in args.phase:
        ai_superL(cfg, out)          # no-op unless [half2.ai].enabled and an op != "none"
        phase_b(cfg, out, out_name=args.name)
        if args.starless or cfg["half2"].get("ai", {}).get("star_removal", "none") != "none":
            starless_candidate(cfg, out, name=args.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
