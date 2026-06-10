"""In-container op dispatch for the M51 AI tail — one visible entry point per op.

Runs INSIDE the m51-ai image (built by the sibling Dockerfile). Wraps two external tools
discovered in the spike (see SPIKE.md), nothing more:
  - GraXpert (pip, onnxruntime) -> decon (deconv-obj) and denoise (denoising), on LINEAR FITS
  - StarNet2 2.5.1 ORT CLI       -> starless, on a STRETCHED 8/16-bit PNG/TIFF

Spike reality baked in here so callers don't re-learn it:
  * No GPU. onnxruntime's CUDA EP needs CUDA 12; the box is CUDA 13, so every tool runs on
    the CPU execution provider. We pass `-gpu false` to GraXpert to skip the failed-EP probe.
  * GraXpert's `-output` takes a STEM and appends `.fits`; it also RESCALES output to [0,1].
  * Decon MUST precede denoise on linear data (wiki ordering) — enforced by the caller
    (render.py / ai_tail.py), not here; this file runs exactly one op per invocation.

  python run.py --op decon    --in lin_superL.fits --out lin_superL_decon.fits
  python run.py --op denoise  --in lin_superL.fits --out lin_superL_dn.fits
  python run.py --op starless --in m51_hero.png    --out m51_starless.png [--mask m51_mask.png]
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys

STARNET = os.environ.get("STARNET_BIN", "/opt/starnet2/starnet2")
# GraXpert command name per op (-cmd value). Both write a FITS; both run CPU here.
GRAXPERT_CMD = {"decon": "deconv-obj", "denoise": "denoising"}


def _run(argv):
    """Echo + run a child tool, streaming its output; raise on non-zero so the caller skips."""
    print("+", " ".join(argv), flush=True)
    subprocess.run(argv, check=True)


def op_graxpert(op, src, dst):
    """decon/denoise via GraXpert. `-output` is a stem (.fits appended); rename to dst exactly."""
    stem = dst[:-5] if dst.endswith(".fits") else dst
    _run(["graxpert", src, "-cmd", GRAXPERT_CMD[op], "-output", stem, "-gpu", "false"])
    produced = stem + ".fits"
    if produced != dst and os.path.exists(produced):
        os.replace(produced, dst)


def op_starless(src, dst, mask=None):
    """Star removal via the self-contained StarNet2 ORT bundle (stretched PNG/TIFF in/out)."""
    argv = [STARNET, "-i", src, "-o", dst]
    if mask:
        argv += ["-m", mask]
    _run(argv)


def main():
    ap = argparse.ArgumentParser(prog="run.py")
    ap.add_argument("--op", required=True, choices=["decon", "denoise", "starless"])
    ap.add_argument("--in", dest="src", required=True)
    ap.add_argument("--out", dest="dst", required=True)
    ap.add_argument("--mask", default=None, help="starless only: optional star-mask output")
    a = ap.parse_args()
    if not os.path.exists(a.src):
        ap.error(f"input not found: {a.src}")
    if a.op == "starless":
        op_starless(a.src, a.dst, a.mask)
    else:
        op_graxpert(a.op, a.src, a.dst)
    if not os.path.exists(a.dst):
        print(f"ERROR: op '{a.op}' produced no output at {a.dst}", file=sys.stderr)
        return 1
    print(f"ok: {a.op} -> {a.dst}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
