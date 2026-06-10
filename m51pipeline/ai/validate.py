"""Spike validation: confirm AI-op outputs are finite, same-shape, and actually changed
vs the input super-L. Run inside the m51-ai container (astropy present). Pure stdlib+astropy.
"""
import sys
import numpy as np
from astropy.io import fits


def stats(path):
    d = fits.getdata(path).astype(np.float64)
    return d, dict(shape=d.shape, finite=bool(np.isfinite(d).all()),
                   min=float(d.min()), max=float(d.max()),
                   mean=float(d.mean()), std=float(d.std()))


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else "/work/io"
    ref, rs = stats(f"{base}/lin_superL.fits")
    print("input   ", rs)
    for name in ("superL_denoise.fits", "superL_decon.fits"):
        try:
            d, s = stats(f"{base}/{name}")
        except Exception as e:
            print(f"{name:18s} MISSING/ERR: {e}")
            continue
        same_shape = d.shape == ref.shape
        delta = float(np.abs(d - ref).mean()) if same_shape else float("nan")
        changed = same_shape and delta > 1e-12
        print(f"{name:18s}", s, f"| same_shape={same_shape} mean|Δ|={delta:.6g} changed={changed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
