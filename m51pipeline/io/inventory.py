"""Header-driven inventory.

Group frames by the FITS ``FILTER``/``EXPTIME`` keywords, never by filename:
AGENTS.md sec.8 — filename suffixes are inconsistent (``.M 51``, ``.Dark``, none) and
``OBJECT`` is absent on most lights. Sidecars (``*.info.txt``, present for only a
subset) carry a per-frame Quality prior used later for inverse-variance weighting.
"""
from __future__ import annotations

import os
from collections import defaultdict
from dataclasses import dataclass

from astropy.io import fits


@dataclass
class Frame:
    path: str
    filt: str
    exptime: float
    dateobs: str
    quality: float | None = None  # from sidecar if present, else None


def _stem(path):
    """Numeric stem before the first dot: ``00011367.M 51.fit`` -> ``00011367``."""
    return os.path.basename(path).split(".", 1)[0]


def load_sidecar(path):
    """Return the Quality score from ``{stem}.info.txt`` beside *path*, or None.

    Sidecars exist for only some frames; absence is normal and must not raise.
    """
    side = os.path.join(os.path.dirname(path), _stem(path) + ".info.txt")
    if not os.path.exists(side):
        return None
    with open(side, encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.strip().startswith("Quality"):
                try:
                    return float(line.split("=", 1)[1])
                except (IndexError, ValueError):
                    return None
    return None


def scan(paths):
    """Read headers for *paths*; return list[Frame]. EXPTIME parses '180.' -> 180.0."""
    out = []
    for p in paths:
        with fits.open(p, memmap=False) as hdul:
            h = hdul[0].header
        out.append(
            Frame(
                path=p,
                filt=str(h.get("FILTER", "?")).strip(),
                exptime=float(h.get("EXPTIME", h.get("EXPOSURE", "nan"))),
                dateobs=str(h.get("DATE-OBS", "")),
                quality=load_sidecar(p),
            )
        )
    return out


def group_by(frames, key):
    """Group frames into {key_value: [Frame, ...]}. *key* is 'filt' or 'exptime'."""
    groups = defaultdict(list)
    for fr in frames:
        groups[getattr(fr, key)].append(fr)
    return dict(groups)
