# AGENTS.md — NT AstroPhotos (M51 Marketing Imagery)

> Context capture for the Nha Trang Observatory astrophotography project.
> Read this before touching the data. Updated 2026-06-02 (initial survey session).

## 1. Mission

Produce **stunning, marketing-grade images of M51 (the Whirlpool Galaxy)** from raw
telescope frames captured by the Nha Trang Observatory. The deliverable is *visual
wow*, not photometric science — colour, depth, drama, and a clean hero shot for
promotional use. Scientific accuracy is secondary; aesthetic impact is the brief.

**Implication for every processing decision:** when a choice trades scientific fidelity
for visual punch (e.g. blending Hα into luminance to make the spiral-arm star-forming
regions glow pink), take the punchy option — but log it here so it's a *choice*, not an
accident.

## 2. The Instrument (Nha Trang Observatory)

Confirmed from FITS headers + public sources:

| Spec | Value | Source |
|------|-------|--------|
| Telescope | 0.5 m Ritchey–Chrétien ("Space Eagle"), Marcon (Italy) | VNSC / press |
| Aperture | 500 mm (APTDIA), 785,000 mm² effective (central obstruction) | header |
| Focal length | 4000 mm → **f/8** | header |
| Mount | ATCS, controlled via Maestro (Software Bisque) | header |
| Capture software | TheSkyX 10.5.0 (build 10305) | header |
| Camera | Mono CMOS, generic "ASCOM Camera" label. Native 6248×4176 @ 3.76 µm → **26 MP IMX571-class mono** (e.g. QHY268M / ASI2600MM). `COLORCCD=0`. | inferred from header |
| Filter wheel | LRGB + Hα used here; observatory also has Oiii, SII, photometric V (seen in flats) | header |
| Cooling | Set-point 5 °C, frames at ~4–5 °C CCD-TEMP | header |
| Site | Hon Chong Hill, Nha Trang. Lat +12°16′, Lon ~109°E (header stores `-109` = West-positive convention) | header |
| Operator | Vietnam National Space Center (VNSC) | press |

Sources: [VietnamPlus](https://en.vietnamplus.vn/first-space-observatory-to-open-in-nha-trang-post104724.vnp),
[VnExpress](https://e.vnexpress.net/news/travel/places/stargazing-from-vietnam-s-second-space-observatory-3729165.html),
[VNSC](https://vnsc.org.vn/en/projects/vietnam-space-center-project/).

### Derived imaging geometry
- **Image scale:** 0.388″/px (binned 2×2: 7.52 µm @ 4000 mm).
- **Field of view:** ~20.2′ × 13.5′ (3124 × 2088 binned).
- **Target fit:** M51 spans ~11′ × 7′ — frames comfortably with room around the pair
  (NGC 5194 + companion NGC 5195). Good hero-shot framing.

## 3. Data Inventory

All frames: 16-bit FITS, `BITPIX=16`, `BZERO=32768` (unsigned), **3124 × 2088**, binned
2×2. Target = M51 (`OBJCTRA≈13h30m`, `OBJCTDEC≈+47°12′`) for *every* light, even where
`OBJECT` is blank.

### Light frames — `Data/*.fit` (60 frames, 2026-05-14 → 05-19)
| Filter | Exp | Count | Integration |
|--------|-----|-------|-------------|
| Lum    | 180 s | 11 | 33 min |
| Red    | 180 s | 15 | 45 min |
| Green  | 180 s | 10 | 30 min |
| Blue   | 180 s | 9  | 27 min |
| Hα     | 300 s | 15 | 75 min |
| **Total** | | **60** | **~3.5 h** |

### Calibration
- **Darks** — `Data/dark files/` : 15 × **300 s** only (FILTER keyword "Halpha" is
  meaningless on a dark). Captured 2026-05-21.
- **Flats** — `Data/flat files/` : 102 frames, dawn/dusk, 2026-05-14. Per-filter, short
  exposures (0.2–30 s). Includes flats for **all 5 light filters** *plus* extras for
  Oiii-P, SII, V-P (other observing programs — ignore).
- **Bias** — **none present.**

### Sidecar files
- `*.info.txt` — per-frame registration/quality report (Quality score, star count,
  eccentricity, circularity, centroid). Format from an external registration tool.
- `*.stackinfo.txt` — references the source archive path
  `E:/RAW PIC LƯU TRỮ/May 14-19 2026_m51/` ("RAW PIC ARCHIVE", Vietnamese).

## 4. Data Quality (verified this session)

Pixel stats on sample frames (median / max, 16-bit):
- Lum: median ~2855, max ~18k — strong signal, **0% saturation**.
- Hα: median ~518 (dark sky, as expected for narrowband), max ~18k — no clipping.
- Blue: median ~1387.
- Bias/offset floor ≈ 480–500 ADU. Plenty of headroom; **nothing is blown out** →
  good raw material for aggressive stretching.

**Frame quality varies** (from `*.info.txt`): Quality scores range ~0.39–0.78, with
some Hα subs showing high eccentricity (0.45) and few detected stars → likely
guiding/tracking wobble on individual subs. **Cull low-quality frames before
integration** rather than stacking everything blindly.

## 5. Calibration Gaps & Decisions ⚠️

These are the load-bearing decisions for this project. Revisit before processing.

1. **Dark/light exposure mismatch.** Darks are 300 s; LRGB lights are 180 s. Only the
   **Hα (300 s) lights have matching darks.** No bias frames exist, so classic dark
   *scaling* (which needs bias subtraction first) isn't clean.
   - *Decision (wow-priority):* For LRGB, rely on the cooled-CMOS low dark current +
     sigma-clipped integration + background extraction; use the 300 s master dark only
     for hot-pixel / cosmetic correction. Apply full dark calibration to Hα.
2. **No bias frames.** Flats can't be bias-calibrated perfectly. CMOS bias is low and
   stable, so flat-fielding remains usable; accept minor imperfection.
3. **Flats present for every light filter** — good. Extra-filter flats (Oiii/SII/V) are
   noise; don't feed them to the wrong channel.

## 6. Intended Pipeline (not yet built — next session)

High level, LRGB + Hα → **HaLRGB** for maximum wow:
1. Calibrate (flats for all; darks per §5) → register → sigma-clip integrate **per channel**.
2. Combine R/G/B → colour; use L as luminance.
3. **Blend Hα into Red and/or Luminance** so the HII star-forming knots in the spiral
   arms glow pink/red — the signature "wow" of M51.
4. Background extraction, colour calibration (aesthetic, not photometric), stretch,
   star/nebula separation, denoise, sharpen, star-size control.
5. Final crop/framing of the NGC 5194 + 5195 pair as the hero composition.

Candidate tooling: **Siril** (free, scriptable) or **PixInsight** (pro), plus
GraXpert (background/denoise) and StarNet/StarXTerminator (star separation). Decide
in the build session.

## 7. Environment & Tooling Notes

- **No `astropy` locally**, but **`numpy` 2.4.6 is available.** FITS headers are plain
  ASCII (2880-byte blocks, 80-char cards); a ~15-line pure-Python reader works fine for
  surveying. For real processing, install astropy/Siril or use the dedicated app.
- **GPU workstation available** (`ssh bppc@100.106.185.34`, RTX 5080 16GB) if any step
  wants acceleration (denoise/upscale models). See `~/.claude/CLAUDE.md`.
- Data is ~1.5 GB of FITS under `Data/`.

## 8. Conventions & Gotchas

- **Filenames contain spaces** (`00010789.M 51.fit`) — always quote/escape in scripts.
- **Group by the header `FILTER` keyword, not the filename.** Filename suffixes are
  inconsistent (`.M 51`, `.Dark`, `.FlatField`, or none).
- **Unsigned pixel data:** read big-endian int16 then add `BZERO` (32768).
- **`OBJECT` is blank on 26/60 lights** but they are all M51 (verified by RA/DEC) —
  don't filter on `OBJECT`.
- Darks' `FILTER` value is cosmetic; ignore it.
- Treat raw `Data/` as **read-only**; write all products to a separate output dir.

## 9. Session Log

- **2026-06-02 — Survey & context capture (this session).** Inventoried all 177 FITS
  files, parsed headers, confirmed observatory specs, ran pixel sanity checks, mapped
  calibration gaps. **Deliverable: this AGENTS.md.** No processing performed yet.
  - Open questions for next session: confirm exact camera model with the observatory;
    decide Siril vs PixInsight; agree how hard to push the Hα blend.
