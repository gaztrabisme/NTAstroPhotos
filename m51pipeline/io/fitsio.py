"""FITS I/O — the single seam between disk and arrays.

astropy.io.fits is the domain's standard library: it applies the unsigned
BZERO=32768 convention on read (matching our raw 16-bit frames) and writes proper
float32 headers. We do not hand-roll FITS parsing for production.
"""
from __future__ import annotations

import glob
import os

import numpy as np
from astropy.io import fits

# Structural cards astropy regenerates from the data; copying them from a uint16
# source header onto a float32 write would corrupt scaling, so we strip them.
_STRUCTURAL = ("BZERO", "BSCALE", "BITPIX", "NAXIS", "NAXIS1", "NAXIS2", "SIMPLE", "EXTEND")


def read_fits(path):
    """Return (data: float32 ndarray, header). BZERO/BSCALE auto-applied by astropy."""
    with fits.open(path, memmap=False) as hdul:
        hdu = hdul[0]
        return np.asarray(hdu.data, dtype=np.float32), hdu.header.copy()


def write_fits(path, data, header=None, **cards):
    """Write float32 FITS, creating parent dirs. Extra **cards merge into the header.

    Card values may be (value, comment) tuples for documented provenance.
    """
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    hdr = fits.Header() if header is None else header.copy()
    for k in _STRUCTURAL:
        hdr.pop(k, None)
    for k, v in cards.items():
        hdr[k] = v
    fits.PrimaryHDU(data=np.asarray(data, dtype=np.float32), header=hdr).writeto(
        path, overwrite=True
    )


def list_frames(pattern):
    """Sorted glob. Handles spaces in filenames natively — no shell, no quoting."""
    return sorted(glob.glob(pattern))
