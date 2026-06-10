# Data Verification — build-phase ground truth

> **One-line:** Empirical read-only checks on the raw `Data/` headers + pixels (2026-06-02) to settle the two calibration **GATES** before build. Result: **pedestal/OFFSET gate ✅ satisfied (~504 ADU, uniform); dither gate ❌ NOT dithered** — which makes CosmeticCorrection load-bearing. Also corrected a date fact that overturns the earlier "multi-night" LocalNormalization call.

_Method: pure-Python FITS header reader + numpy pixel stats (no astropy, per AGENTS.md §7). `Data/` treated read-only. Scripts in `/tmp/fits*.py` (this session)._

---

## 1. Gate verdicts

### 🚪 OFFSET / synthetic-flat pedestal → ✅ SATISFIED
- **No `OFFSET` or `GAIN` keyword exists** — the camera logs as generic `INSTRUME='ASCOM Camera'` via TheSkyX 10.5.0; TheSkyX didn't write those cards. So the gate **cannot** be met by reading a header — it must be (and was) met by **measuring the pedestal**.
- **The pedestal is empirically uniform across frame types:**
  | Frame | min | mode | median | darkest-corner |
  |-------|-----|------|--------|----------------|
  | DARK 300s | 453 | **504** | **504** | 505 |
  | Lum light | 501 | 2847 | 2855 | 2754 (sky) |
  | Hα light | 477 | 520 | 520 | 520 |
  | Flats (L/R/G/B/Hα) | **501** | — | — | illuminated |
- Every frame type — LRGB lights, Hα lights, **and all flats** — bottoms at **min ≈ 501**, and the dark's mode/median is **504**. → a single fixed offset (~501–504 ADU) shared by **lights and flats**. The driver ran one fixed offset all run; that's what the gate needed.
- **Build action:** use a **synthetic pedestal ≈ 504 ADU** (the dark master's median = the principled offset estimate; dark current at 300 s/5 °C is negligible, so the dark median ≈ pure offset). Subtract it from flats (and lights) before flat-division. `flats == lights` on pedestal is confirmed, so no multiplicative-gradient risk from a mismatched constant.

### 🚪 Dither → ❌ NOT DITHERED (the consequential finding)
Confirmed on **both** sessions (LRGB 05-14, Hα 05-19) by three independent methods:
1. **Brightest-pixel coordinates are identical across all frames, filters, and both nights** — `(y583,x2597) (y856,x2789) (y70,x2016) (y895,x1796) (y1915,x867)`, all ~17 900 ADU. They're **sensor hot pixels**, fixed; their stability across filters/nights also proves the `.fit` files are **raw/unregistered**.
2. **Phase-correlation = 0 px** for every consecutive pair (Lum and Hα). Method validated by a self-shift test (artificial (+7,+11) roll recovered exactly).
3. **Galaxy-core centroid stable to ±0.3 px** across all Lum frames.
- The header `OBJCTRA/OBJCTDEC` jitter (tens of arcsec) was **guide corrections the autoguider absorbed** — the field never moved on the sensor. `info.txt` `RedXShift=0/BlueXShift=0` corroborates (no dither offsets recorded).

---

## 2. Implications — these change the build

- **CosmeticCorrection is LOAD-BEARING for LRGB, not optional.** Without dither, sigma-clipping **cannot** remove the fixed hot pixels (they're consistent across subs, not outliers) — they survive integration as fixed dots. The defense is the **300 s master dark as a hot-pixel MAP + aggressive Auto-Detect, run BEFORE registration.**
  - **Well-matched:** the hot-pixel population is **stable** (identical coords 5 days apart) and the 300 s dark contains these same defects → the map will catch them.
  - **Framing correction:** no dither produces **fixed hot dots, not walking-noise worms** (worms need small *linear* dither). Easier to patch cosmetically — but they will **not** average/clip out on their own.
- **Fixed-pattern noise (DCNU/bias structure) does not average down** without dither. On IMX571 it's small (low dark current) and accepted for an aesthetic target; flats handle large-scale, CC handles point defects, residual low-level pattern is tolerated.
- **Hα:** undithered too, but it gets the **matched 300 s dark** → its hot pixels are removed by *subtraction* (not reliant on dither). With only 1–2 stars/frame **and** no dither, register Hα with **near-identity / minimal** alignment — don't depend on star-based registration.
- **Registration generally:** near-identity (sub-pixel guiding residuals only, ±0.3 px). Still run StarAlignment for those residuals, but expect tiny shifts; hot pixels move <0.3 px → stay fixed → CC must handle them pre-registration.
- **Confirmed hot-pixel sanity targets** for CC tuning: `(y583,x2597) (y856,x2789) (y70,x2016) (y895,x1796) (y1915,x867)`.

---

## 3. Corrected fact — NOT "multi-night" in the way that matters
- **LRGB = all 2026-05-14** (per filter: Blue 11:56–12:21, Green 12:31–12:59, Red 13:06–13:49, Lum 16:32–17:25 UTC — each a single ~25–55 min session). **Hα = all 2026-05-19.**
- The "5/14→05/19" span is **LRGB-night + Hα-night**, *not* a 5-night spread. **Each channel is integrated from a single short session.**
- → **LocalNormalization's multi-night transparency rationale does NOT apply.** LN is **optional / A-B-tested** (within-session airmass change over ~25–55 min is the only weak justification), and on these small stacks (esp. B=9, G=10) it can *add* background blotch. **This corrects my own earlier over-correction of the integration verifier** — its instinct was closer to right than my "multi-night" rebuttal.

---

## 4. Other verified facts
- **Inventory matches AGENTS.md exactly:** Blue 9 · Green 10 · Hα 15 · Lum 11 · Red 15 = 60 lights. Darks 15×300 s. Flats 102.
- **All frames `SET-TEMP=5 °C`** (lights, flats, darks; CCD-TEMP 4.3–5.2) → the **hot-pixel-map temp-match precondition (calibration.md) is satisfied** — the 300 s darks share the lights' set-point.
- **Flats present for all 5 needed filters:** Lum 14 · Red 6 · Green 7 · **Blue 3** · Hα 13 (+ ignore Oiii-P 10, SII 11, V-P 38). Notes: **Blue has only 3 flats** (thin master — combine carefully); **Red flats span 2/10/30 s and Hα flats 15/16/20 s** (group/scale by exposure before combining); flats dated **05-14**, so for Hα (05-19) they're 5 days old (minor dust-shift risk — inspect).
- **Darks** captured 2026-05-21 (after lights), 300 s, set-point 5 °C — matched for Hα.
- **Camera/software:** generic `ASCOM Camera`, TheSkyX 10.5.0 Build 10305; no GAIN/OFFSET cards; 16-bit, BZERO=32768, 3124×2088, bin 2×2.

---

## 5. Net effect on confidence
Both gates are now **closed with data, not assumptions.** The pedestal gate passed cleanly. The dither gate **failed** — but it's a *known, manageable* failure that we've now planned for (CC load-bearing + stable hot-pixel map), not a surprise mid-build. The one belief this overturned was my own ("multi-night → use LN"); corrected here and in `integration.md`/`decisions.md`. **Biggest residual data risk is now retired.**
