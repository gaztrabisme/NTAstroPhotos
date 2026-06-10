"""Orchestrator — sequences the deterministic Half-1 pipeline and writes the manifest.

No image math lives here: every numeric operation is a call into stages/*. This file
only walks the inventory, threads files through the on-disk contract, and records what
happened in run-manifest.json. Run: ``python -m m51pipeline --config m51pipeline/config.toml``

Flow: master dark -> per-channel {master flat, calibrate, cosmetic} -> pick one global
reference (best Lum) -> register every channel to it -> integrate -> 2x bin -> master.
Then super-luminance over the broadband masters, then preview PNGs.
"""
from __future__ import annotations

import argparse
import json
import os
import tomllib

import numpy as np

from .io import fitsio, inventory
from .stages import calibrate, cosmetic, integrate as integ, preview, register, resample, superlum


def load_cfg(path):
    with open(path, "rb") as f:
        return tomllib.load(f)


def _read_all(paths):
    return [fitsio.read_fits(p)[0] for p in paths]


def calibrate_cosmetic(cfg, filt, frames, master_flat, master_dark, dirs):
    """Calibrate then cosmetic-correct one channel; return (cosmetic_paths, nhotpix list)."""
    ped = cfg["pedestal"]["value"]
    dark_for_cal = master_dark if filt in cfg["darks"]["use_for"] else None
    cal_paths = calibrate.calibrate_channel(
        frames, master_flat, ped, os.path.join(dirs["calibrated"]), master_dark=dark_for_cal
    )
    c = cfg["cosmetic"]
    cos_dir = os.path.join(dirs["cosmetic"])
    cos_paths = cosmetic.cosmetic_channel(
        cal_paths, cos_dir, master_dark=master_dark,
        dark_k=c["dark_k"], frame_sigma=c["frame_sigma"], size=c["median_size"],
    )
    nhot = [int(fitsio.read_fits(p)[1].get("NHOTPIX", 0)) for p in cos_paths]
    return cos_paths, nhot


def register_integrate(cfg, filt, frames, cos_paths, ref_img, ref_stem, dirs):
    """Register a channel to the global reference, integrate, 2x bin -> binned master."""
    reg_dir = os.path.join(dirs["registered"], filt)
    aligned, shifts = [], []
    for cp in cos_paths:
        img, hdr = fitsio.read_fits(cp)
        dy, dx = register.phase_corr(ref_img, img)
        out = register.subpixel_shift(img, (dy, dx))
        aligned.append(out)
        shifts.append((float(dy), float(dx)))
        stem = os.path.basename(cp).split(".", 1)[0]
        fitsio.write_fits(os.path.join(reg_dir, stem + ".fits"), out, header=hdr,
                          XSHIFT=float(dx), YSHIFT=float(dy), REFFRAME=ref_stem)
    algo = cfg["integrate"][filt]["algo"]
    params = {k: v for k, v in cfg["integrate"][filt].items() if k != "algo"}
    w = integ.weights(aligned, [fr.quality for fr in frames]) if cfg["weighting"]["enabled"] \
        else np.ones(len(aligned)) / len(aligned)
    master = integ.integrate(np.stack(aligned), w, algo, params)
    if cfg["binning"]["apply"] == "post":
        master = resample.bin2x(master, cfg["binning"]["factor"])
    return master, shifts, algo


def main():
    ap = argparse.ArgumentParser(prog="m51pipeline")
    ap.add_argument("--config", default="m51pipeline/config.toml")
    args = ap.parse_args()
    cfg = load_cfg(args.config)

    data_root = cfg["paths"]["data_root"]
    out = cfg["paths"]["output_root"]
    inter = os.path.join(out, "intermediates")
    dirs = {
        "calibrated": os.path.join(inter, "calibrated"),
        "cosmetic": os.path.join(inter, "cosmetic"),
        "registered": os.path.join(inter, "registered"),
    }
    masters_dir = os.path.join(out, "masters")
    ped = cfg["pedestal"]["value"]
    manifest = {"config": cfg, "master_dark": {}, "channels": {}, "superL": {}}

    # --- inventory ---
    lights = inventory.scan(fitsio.list_frames(os.path.join(data_root, "*.fit")))
    by_filt = inventory.group_by(lights, "filt")
    excl = set(cfg["filters"]["exclude_flats"])
    flat_frames = [f for f in inventory.scan(fitsio.list_frames(os.path.join(data_root, "flat files", "*.fit")))
                   if f.filt not in excl]
    flats_by_filt = inventory.group_by(flat_frames, "filt")

    # --- master dark (300s, Halpha-matched) ---
    dark_paths = fitsio.list_frames(os.path.join(data_root, "dark files", "*.fit"))
    master_dark = calibrate.build_master_dark(_read_all(dark_paths))
    fitsio.write_fits(os.path.join(inter, "masterdark_300s.fits"), master_dark, NDARKS=len(dark_paths))
    manifest["master_dark"] = {"ndarks": len(dark_paths), "median": float(np.median(master_dark))}

    # --- pass 1: per-channel master flat -> calibrate -> cosmetic ---
    cos_by_filt = {}
    for filt in cfg["filters"]["lights"]:
        frames = by_filt[filt]
        groups = {fr.exptime: [] for fr in flats_by_filt[filt]}
        for fr in flats_by_filt[filt]:
            groups[fr.exptime].append(fitsio.read_fits(fr.path)[0])
        mflat = calibrate.build_master_flat(groups, ped)
        fitsio.write_fits(os.path.join(inter, f"masterflat_{filt}.fits"), mflat)
        cos_paths, nhot = calibrate_cosmetic(cfg, filt, frames, mflat, master_dark, dirs)
        cos_by_filt[filt] = (frames, cos_paths)
        manifest["channels"][filt] = {
            "nlights": len(frames), "flat_groups": {str(k): len(v) for k, v in groups.items()},
            "uses_dark": filt in cfg["darks"]["use_for"],
            "flat_median": float(np.median(mflat)), "nhotpix": nhot,
        }

    # --- global registration reference: best-quality Lum frame ---
    ref_frame = register.pick_reference(by_filt["Lum"])
    ref_stem = os.path.basename(ref_frame.path).split(".", 1)[0]
    ref_cos = os.path.join(dirs["cosmetic"], ref_stem + ".fits")
    ref_img = fitsio.read_fits(ref_cos)[0]

    # --- pass 2: register -> integrate -> bin -> master ---
    binned_masters = {}
    for filt in cfg["filters"]["lights"]:
        frames, cos_paths = cos_by_filt[filt]
        master, shifts, algo = register_integrate(cfg, filt, frames, cos_paths, ref_img, ref_stem, dirs)
        binned_masters[filt] = master
        fitsio.write_fits(os.path.join(masters_dir, f"master_{filt}.fits"), master,
                          NSUB=len(frames), REJALGO=algo, BINNED=cfg["binning"]["factor"], REFFRAME=ref_stem)
        m = manifest["channels"][filt]
        m.update({"reference": ref_stem, "shifts": shifts, "nsub": len(frames), "algo": algo,
                  "master_shape": list(master.shape), "master_bkg_sigma": float(np.std(master))})

    # --- super-luminance (broadband only; Halpha excluded) ---
    sl_channels = cfg["superlum"]["channels"]
    sl = superlum.super_luminance({c: binned_masters[c] for c in sl_channels})
    fitsio.write_fits(os.path.join(masters_dir, "master_superL.fits"), sl, CHANNELS=",".join(sl_channels))
    manifest["superL"] = {"channels": sl_channels, "shape": list(sl.shape)}

    # --- previews ---
    pv = cfg["preview"]
    prev_dir = os.path.join(out, "previews")
    for filt, master in binned_masters.items():
        preview.save_png(master, os.path.join(prev_dir, f"master_{filt}.png"),
                         thumb_max=pv["thumb_max"], mode=pv["stretch"], sigma=pv["sigma"])
    preview.save_png(sl, os.path.join(prev_dir, "master_superL.png"),
                     thumb_max=pv["thumb_max"], mode=pv["stretch"], sigma=pv["sigma"])

    with open(os.path.join(out, "run-manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"DONE. masters -> {masters_dir} ; previews -> {prev_dir} ; manifest -> {out}/run-manifest.json")


if __name__ == "__main__":
    main()
