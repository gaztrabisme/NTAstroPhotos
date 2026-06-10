# Frozen Contract — M51 Pipeline Half 1

This is the boundary between the two parallel build tracks. **Do not change signatures or
the on-disk layout** — they are what the other track and the orchestrator build against.
The two tracks share **no in-memory state**; they communicate only through the FITS files
below. Read `verify/invariants.py` for the executable spec of every function signature.

Hard rules (AGENTS.md): `Data/` is **read-only**; group by header `FILTER`, never filename;
filenames contain spaces (use `io.list_frames`, never shell globs); `OBJECT` is absent on
most lights — never filter on it. Each module ≤120 logic lines, one concern, visible control flow.

## Ground truth (verified against the raw frames)
- Lights `Data/*.fit`: Lum 11, Red 15, Green 10, Blue 9 @ EXPTIME 180; Halpha 15 @ 300. Shape 2088×3124, already `XBINNING=2`.
- Darks `Data/dark files/*.fit`: 15 @ 300s (FILTER card cosmetic — ignore). **Matched to Halpha only.**
- Flats `Data/flat files/*.fit`: 102. Our filters grouped by EXPTIME — Lum {2s×10, 5s×4}, Red {2s×1, 10s×1, 30s×4}, Green {30s×7}, Blue {30s×3}, Halpha {15s×2, 16s×1, 20s×10}. Exclude FILTER ∈ {Oiii-P, SII, V-P}.
- `EXPTIME` is a string `'180.'` → `float()`. Pedestal floor = **504 ADU** (master-dark median). Hot pixels read ~16760 ADU (threshold-detect; do not hard-code the value).

## Shared I/O (already built — `io/`)
- `fitsio.read_fits(path) -> (float32 ndarray, header)` — BZERO applied; values are physical ADU.
- `fitsio.write_fits(path, data, header=None, **cards)` — writes float32, creates dirs, merges cards.
- `fitsio.list_frames(pattern) -> sorted[str]` — space-safe.
- `inventory.scan(paths) -> list[Frame(path, filt, exptime, dateobs, quality)]`; `inventory.group_by(frames, 'filt'|'exptime')`; `inventory.load_sidecar(path) -> float|None` (only ~15 lights have one).

## On-disk data contract (the parallel boundary)
```
output/intermediates/masterdark_300s.fits            float32  + card NDARKS
output/intermediates/masterflat_{FILTER}.fits        float32  normalized median ≈ 1.0
output/intermediates/calibrated/{stem}.fits          float32  + card PEDESTAL, FILTER
output/intermediates/cosmetic/{stem}.fits            float32  + card NHOTPIX, FILTER
output/intermediates/registered/{FILTER}/{stem}.fits float32  + cards XSHIFT, YSHIFT, REFFRAME
output/masters/master_{FILTER}.fits                  float32  + cards NSUB, REJALGO, BINNED
output/masters/master_superL.fits                    float32  + card CHANNELS
output/previews/*.png
output/run-manifest.json                             param snapshot + per-stage counts (orchestrator writes)
```
`{stem}` = numeric prefix before the first dot (`00011367.M 51.fit` → `00011367`).

## CALIBRATION TRACK — `stages/calibrate.py` + `stages/cosmetic.py`
Consumes raw `Data/`. Emits `calibrated/` then `cosmetic/`. **Cosmetic runs after calibrate,
before any registration** — undithered fixed hot pixels can't be sigma-clipped at integration
and would smear into diagonal worm-trails if registered first. Cosmetic is **load-bearing**.

Behaviour (derive the exact arithmetic yourself; `verify/invariants.py` test_a/b/c is the spec):
- **Master dark**: median of the 15 dark arrays. Card `NDARKS`.
- **Master flat** (per FILTER): subtract pedestal, median within each EXPTIME group, normalize each group-master to its own median, median across the normalized group-masters → result median ≈ 1.0. Guard divide-by-~0 on the flat.
- **calibrate_light**: LRGB → pedestal-subtract then divide by master flat, **NO dark**. Halpha → subtract the matched master dark (which already carries the pedestal) then divide by master flat. Output stays **linear** float32.
- **Cosmetic**: union of (a) dark-map mask `master_dark > median + dark_k·mad_std` and (b) per-frame mask `|img − median_filter(img, size)| > frame_sigma·mad_std(residual)`; repair masked pixels from the size-3 median. Return `(img, nfixed)`; write card `NHOTPIX`. Must pass **release-blocking** test_c.

Must pass: `pytest verify/invariants.py -k "a or c"` (test_c is release-blocking).

## INTEGRATION TRACK — `register.py` + `integrate.py` + `resample.py` + `superlum.py`
Consumes `cosmetic/` (build against that float32 contract; for solo TDD, synthesize inputs).
Emits `registered/{FILTER}/`, then `masters/`, then `master_superL.fits`.
- **register**: `phase_corr(ref, img) -> (dy, dx)` (validated code below), `subpixel_shift(img, (dy, dx))` via `scipy.ndimage.fourier_shift`, `pick_reference(frames)` = highest sidecar Quality (fallback first). astroalign is an optional **lazy** Halpha-only fallback (`config[register].halpha_fallback`), default off — do not import it otherwise.
- **integrate**: `weights` = inverse variance `1/σ_bkg²` (× sidecar Quality when present), normalized. `percentile_clip` (Blue/Green, low N) and **hand-rolled** `winsor_clip` (Lum/Red/Halpha) — **NOT `astropy.stats.sigma_clip`**, which discards rather than clamps and changes per-pixel N. `integrate(stack, weights, algo, params) -> (H,W)`. Per-channel algo from `config[integrate.{FILTER}]`.
- **resample**: `bin2x(img, factor)` = reshape-mean → 1044×1562. Applied per `config[binning].apply` (`post` recommended).
- **superlum**: `super_luminance(masters_dict)` = inverse-variance weighted mean over L,R,G,B. **Halpha excluded.**

Must pass: `pytest verify/invariants.py -k "b or d or e or f"`.

## Validated phase-correlation (reuse verbatim — self-shift test confirmed it)
```python
def phase_corr(ref, img):
    A = ref[532:1556, 1050:2074].astype(float); B = img[532:1556, 1050:2074].astype(float)
    A -= A.mean(); B -= B.mean()
    F = np.fft.fft2(A) * np.conj(np.fft.fft2(B)); F /= np.abs(F) + 1e-9
    c = np.abs(np.fft.ifft2(F)); p = np.unravel_index(np.argmax(c), c.shape)
    dy = p[0] - (c.shape[0] if p[0] > c.shape[0] // 2 else 0)
    dx = p[1] - (c.shape[1] if p[1] > c.shape[1] // 2 else 0)
    return dy, dx   # shift to apply to `img` to align it onto `ref`
```
The crop window assumes the full 2088×3124 frame; for the 256×256 synthetic in test_e, crop adaptively (e.g. central half) so the same code path validates.
