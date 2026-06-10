"""Finish — final masked saturation, optional local contrast, hero crop, export.

The last touches (post-processing.md): a gentle global saturation lift, an optional CLAHE-like
local-contrast pass to bring out arm structure, a hero crop framing the NGC 5194+5195 pair,
and export to a 16-bit TIFF (the archival master) plus an 8-bit sRGB PNG (the shareable). All
operate on the [0,1] nonlinear image; nothing here is physics, only presentation.
"""
from __future__ import annotations

import os

import numpy as np

_LUMA = np.array([0.299, 0.587, 0.114])


def saturate(rgb, amount=1.15):
    """Scale chroma about the per-pixel luma (amount=1 is a no-op)."""
    a = np.asarray(rgb, np.float64)
    luma = (a @ _LUMA)[..., None]
    return np.clip(luma + (a - luma) * amount, 0.0, 1.0)


def local_contrast(rgb, strength=0.3, sigma=30.0):
    """Unsharp-mask-style local contrast on luminance only (keeps colour stable)."""
    if strength <= 0:
        return np.asarray(rgb, np.float64)
    from scipy.ndimage import gaussian_filter

    a = np.asarray(rgb, np.float64)
    luma = a @ _LUMA
    blur = gaussian_filter(luma, sigma)
    detail = luma - blur
    new_luma = np.clip(luma + strength * detail, 1e-6, None)
    return np.clip(a * (new_luma / np.clip(luma, 1e-6, None))[..., None], 0.0, 1.0)


def sky_chroma_gate(rgb, lo=0.05, hi=0.18):
    """Force colour to zero where luminance is below the sky level; ramp to full on the galaxy.

    The dark sky carries no real colour, only amplified per-channel noise — which is what paints
    it blue/red. Splitting luma/chroma and scaling the chroma by a luminance ramp (0 below `lo`,
    1 above `hi`) neutralises the sky to clean grey/black while leaving galaxy colour untouched.
    """
    a = np.asarray(rgb, np.float64)
    luma = a @ _LUMA
    m = np.clip((luma - lo) / (hi - lo + 1e-9), 0.0, 1.0)
    chroma = a - luma[..., None]
    return np.clip(luma[..., None] + chroma * m[..., None], 0.0, 1.0)


def auto_hero_bbox(luma, pad=0.10):
    """Bounding box of the bright galaxy pair (+ fractional pad) for the hero crop.

    Heavily smooth the luminance so point stars wash out but the extended galaxy survives, then
    bound the pixels above a fraction of the smoothed peak. Returns (y0,y1,x0,x1) or None.
    """
    from scipy.ndimage import gaussian_filter

    a = gaussian_filter(np.asarray(luma, np.float64), 15)
    mask = a > 0.10 * float(a.max())
    ys, xs = np.where(mask)
    if ys.size == 0:
        return None
    H, W = a.shape
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    py, px = int((y1 - y0) * pad), int((x1 - x0) * pad)
    return (max(0, y0 - py), min(H, y1 + py), max(0, x0 - px), min(W, x1 + px))


def hero_crop(rgb, bbox=None):
    """Crop to a framing bbox (y0,y1,x0,x1); None = no crop."""
    if not bbox:
        return rgb
    y0, y1, x0, x1 = bbox
    return np.asarray(rgb)[y0:y1, x0:x1]


def _write_tiff16_rgb(path, arr16):
    """Minimal baseline (uncompressed, little-endian) 16-bit RGB TIFF — no PIL/tifffile.

    PIL cannot write 16-bit *RGB* (only grayscale), and a print/marketing TIFF is a real
    deliverable, so we emit the format by hand: an 8-byte header, a 10-tag IFD, the
    BitsPerSample triple, then chunky RGB16 pixel data. ~one screen, zero new dependency.
    """
    import struct

    H, W = arr16.shape[:2]
    ifd_off = 8
    n = 10
    bps_off = ifd_off + 2 + n * 12 + 4          # BitsPerSample array sits after the IFD
    data_off = bps_off + 6
    out = bytearray()
    out += struct.pack("<2sHI", b"II", 42, ifd_off)

    def e(tag, typ, count, val):
        return struct.pack("<HHII", tag, typ, count, val)

    out += struct.pack("<H", n)
    out += e(256, 4, 1, W) + e(257, 4, 1, H) + e(258, 3, 3, bps_off) + e(259, 3, 1, 1)
    out += e(262, 3, 1, 2) + e(273, 4, 1, data_off) + e(277, 3, 1, 3) + e(278, 4, 1, H)
    out += e(279, 4, 1, H * W * 3 * 2) + e(284, 3, 1, 1)
    out += struct.pack("<I", 0)                 # no next IFD
    out += struct.pack("<3H", 16, 16, 16)       # BitsPerSample
    out += np.ascontiguousarray(arr16, dtype="<u2").tobytes()
    with open(path, "wb") as f:
        f.write(out)


def export(rgb, out_dir, stem="m51", formats=("tiff16", "png8")):
    """Write the finished image. tiff16 = archival 16-bit; png8 = 8-bit sRGB shareable."""
    from PIL import Image

    os.makedirs(out_dir, exist_ok=True)
    a = np.clip(np.asarray(rgb, np.float64), 0.0, 1.0)
    paths = []
    if "tiff16" in formats:
        p = os.path.join(out_dir, f"{stem}_16bit.tiff")
        _write_tiff16_rgb(p, (a * 65535.0 + 0.5).astype(np.uint16))
        paths.append(p)
    if "png8" in formats:
        p = os.path.join(out_dir, f"{stem}_sRGB.png")
        Image.fromarray((a * 255.0 + 0.5).astype(np.uint8)).save(p)
        paths.append(p)
    return paths
