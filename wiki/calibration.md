# Calibration (Cluster A)

> **One-line:** With an IMX571-class cooled CMOS, our missing bias is a non-issue and our 300s-only darks are fine for Hα but useless-for-subtraction on the 180s LRGB lights — so we calibrate LRGB with **flats (504-ADU synthetic pedestal) + CosmeticCorrection, no dark subtraction**, and calibrate Hα with its **matched 300s dark**. ⚠️ **The data is NOT dithered** (verified — [data-verification.md](data-verification.md)), so sigma-clip can't scrub the fixed hot pixels → **CosmeticCorrection (300s master-dark map + auto-detect, pre-registration) is load-bearing**, not a safety net.

_Researched 2026-06-02 (main-loop fallback; subagent gateway was 529-saturated). Sources at bottom._

---

## 1. Theory / mechanism — what each frame removes and why

Every raw sub is a sum of signals. Calibration peels them off in the right order:

| Frame | Removes | Physical mechanism | Scales with… |
|-------|---------|--------------------|--------------|
| **Bias** | Electronic offset pedestal | A fixed positive voltage added before the ADC so it never sees negative values. Pure read-time constant. | nothing (fixed) |
| **Dark** | Dark current + amp glow (+ the bias, baked in) | Thermally-generated electrons accumulate in each well even with the shutter closed; hot pixels leak fast. | exposure time × temperature |
| **Flat** | Vignetting, dust shadows, pixel-to-pixel gain | Optical/throughput variation across the field — a *multiplicative* error, corrected by **division**. | (illumination) |
| **Flat-dark** | The dark+bias content *of the flats* | Same as a dark, but at the flat's short exposure — replaces bias in CMOS workflows. | flat exposure |

**The load-bearing rule (verify this once and the rest follows):** *bias must always be removed — the only question is whether explicitly or implicitly.*

- **Matched (unscaled) darks** carry the bias inside them. Subtracting a same-exposure dark removes dark **and** bias in one step → **no separate bias needed.** ([PixInsight calibration guide](https://www.pixinsight.com/tutorials/master-frames/), [AAVSO](https://www.aavso.org/bias-frames-and-cmos-cameras-scaled-and-unscaled-darks))
- **Scaled darks ("dark optimization")** multiply the *thermal* part by a factor `k` to match a different exposure. But the bias pedestal is **fixed** — if you scale a dark that still contains bias, you wrongly multiply the pedestal too and corrupt the calibration. So scaling **requires** subtracting a master bias *first*. ([Landmann PixInsight guide PDF](https://sh-cosmiccanvas.s3.us-west-2.amazonaws.com/Resources/20200902_GuideToPIsImageCalibration.pdf))

**Why this matters for us:** we have *no bias*, so the scaled-dark path is closed. And PixInsight's optimizer computes `k` by **variance minimization**, which "works better when read noise is negligible" and **breaks on amp glow** (amp glow is a structured pattern, not a linear-with-time signal) — so even with bias, scaling is discouraged on CMOS. Adam Block's blunt summary: *"Dark Optimization FOR CMOS does not make sense."* ([CN: Dark Scaling with IMX455/IMX571](https://www.cloudynights.com/topic/801195-dark-scaling-with-latest-cmos-imx455imx571/))

### The IMX571 changes the stakes
The reason darks are mandatory on old sensors — amp glow + high dark current — is **essentially absent** here:
- **Zero amp-glow circuitry** (confirmed by users, not just marketing). ([CN 809056](https://www.cloudynights.com/topic/809056-is-it-true-there-is-no-need-for-darks-with-an-asi2600mm-camera-imx571-chip/))
- **Dark current at 0 °C ≈ 0.0022 e⁻/s/px.** Over a 300s exposure that's ~0.7 e⁻ total — *below the read noise.* At our +5 °C set-point it's modestly higher but still negligible vs read + sky shot noise. ([ZWO spec via Astronomics](https://astronomics.com/products/zwo-asi2600mm-p25-monochrome-cooled-camera-aps-c-26mp-imx571-2025))

So dark-current **shot noise** is genuinely negligible here. **But — correction from an adversarial re-check (2026-06-02) — low dark current is *not by itself* a reason to skip darks.** Darks also remove **fixed-pattern components that cooling does *not* shrink**: per-pixel dark-current non-uniformity (DCNU/DSNU), random-telegraph (RTS) pixels, and **defect-driven hot pixels** (hot because of leakage defects, not thermal activation). Skipping dark *subtraction* on the LRGB is therefore a **tolerated approximation**, not a free lunch — justified by (a) the aesthetic target, (b) dither + sigma-clip + CosmeticCorrection as the fallback that scatters/patches the residue, and (c) accepting a small fixed-pattern pedestal we never fully remove. Hot pixels specifically are still better handled cosmetically (they're nonlinear, so subtraction doesn't fully kill them). ([CN 809056 — measured IMX571: skipping darks "ill advised", uneven per-pixel pedestal needs a master dark](https://www.cloudynights.com/topic/809056-is-it-true-there-is-no-need-for-darks-with-an-asi2600mm-camera-imx571-chip/), [Kasson — cooling kills dark-current *shot noise*, not defect hot pixels](https://blog.kasson.com/the-last-word/dark-current-in-cmos-sensors-where-it-comes-from-and-how-cooling-helps/), [chaoticnebula](https://chaoticnebula.com/cosmetic-correction/))

---

## 2. Applied to OUR data ⭐

Our calibration set (from AGENTS.md): **darks = 15×300s only; flats = 102 per-filter (0.2–30s); NO bias; NO flat-darks.** Lights: LRGB @180s, Hα @300s.

### Problem 1 — LRGB lights (180s) have no matching dark and no bias
Three options, evaluated:
1. ❌ **Subtract the 300s dark anyway** — over-subtracts dark current and injects the dark's read noise; wrong exposure. Don't.
2. ❌ **Scale the 300s dark to 180s** — needs a master bias we don't have, *and* variance-scaling is unreliable on CMOS. Closed.
3. ✅ **Don't subtract darks at all (tolerated approximation).** IMX571 dark-current shot noise at 180s is far below read/sky noise, and it's a mainstream IMX571 workflow ("I stopped using darks… no noticeable difference"). **What we knowingly accept:** the per-pixel fixed-pattern pedestal (DCNU/FPN) is *not* removed — only the hot pixels get patched (below). On a hard stretch this can show as faint background mottle, worst in the thin Blue stack. We take that trade for the wow target; a dissenting expert camp would shoot 180s darks (or a bias-substitute) instead. ([CN 809056](https://www.cloudynights.com/forums/topic/809056-is-it-true-there-is-no-need-for-darks-with-an-asi2600mm-camera-imx571-chip/page/2/))

   …because option 3 leaves **hot pixels** *and* fixed-pattern residue, patch what we can: **reuse the 300s master dark as a hot-pixel *reference map*** in CosmeticCorrection (`Use Master Dark`) — never subtracted, just tells the tool where the defective pixels live. A non-matching dark is valid for *mapping*; because 300s ≥ 180s it **over-includes** (flags a few pixels that aren't hot at 180s) rather than missing them — the safe failure direction. **Precondition:** the 300s darks must share the lights' **temperature set-point** (both ~5 °C per AGENTS.md §2 — verify the dark headers) or the map degrades. Add `Auto Detect` (sigma) for the rest. ([chaoticnebula](https://chaoticnebula.com/cosmetic-correction/), [Diffraction Limited — hot-pixel maps vs exposure/temperature](https://cdn.diffractionlimited.com/help/maximdl/Dark_Frame_Calibration.htm))

### Problem 2 — flats can't be bias- or flat-dark-calibrated
Flat-fielding is a **division**, and the math only holds if the offset pedestal is removed from the flats first. With no bias and no flat-darks, use a **synthetic constant pedestal**: subtract the camera's offset value as a single constant from flats (and lights) before division. The offset is a fixed electronic constant, so a constant subtraction does the same job a bias would *for the mean*. ([opticalmechanics](https://www.opticalmechanics.com/mastering-flats-darks-and-bias-for-clean-deep-sky-images/), [britastro](https://britastro.org/forums/topic/bias-frames-for-cmos))
- 🚪 **GATE (promoted from caveat by the adversarial re-check):** flat-fielding is a *division*, so `(A+c)/(B+c) ≠ A/B` unless `c` equals the **true** offset. A *wrong* constant doesn't leave a tiny residual — it bakes a **multiplicative gradient** into every channel. So this path is only safe once we **confirm the `OFFSET` value from the FITS headers (not just the ≈480–500 ADU eyeballed from sample frames in AGENTS.md §4) AND confirm flats and lights share it.** If `OFFSET` can't be confirmed, fall back to synthesizing flat-darks from the shortest frames instead. Don't confuse camera `OFFSET` with the FITS `PEDESTAL` keyword (PixInsight auto-applies the latter — mixing them double-subtracts). ([Diffraction Limited — (A+offset)/(B+offset) ≠ A/B](https://diffractionlimited.com/calibrating-cmos-images/))
- **Residual caveat:** even with the right `c`, a constant removes only the *mean* offset, not fixed-pattern bias structure. On a well-behaved IMX571 this residual is tiny and acceptable for an aesthetic target.

### Problem 3 — Hα (300s) is the easy channel
We **have** matched 300s darks → straight **unscaled subtraction** (removes dark + embedded bias in one step, no separate bias needed). Flats still need the synthetic pedestal. Residual hot pixels → CosmeticCorrection auto-detect.

### Dither dependency — RESOLVED: NOT dithered ([data-verification.md](data-verification.md))
Sigma-clip rejection leans on **dithering** to scatter hot pixels so they become per-pixel outliers. **Verified 2026-06-02: this data was NOT dithered** — the field is locked to the same sensor pixels on both nights (the same hot pixels sit at identical coordinates across every frame, filter, and night; phase-correlation = 0). **So sigma-clipping will NOT reject the fixed hot pixels** — they survive integration as fixed dots (not "walking worms" — that framing only applies to small *linear* dither; with zero dither you get stationary dots). **CosmeticCorrection is therefore load-bearing.** Mitigation is well-matched: the hot-pixel population is **stable** and the 300 s master dark contains those same defects → `Use Master Dark` map + aggressive `Auto Detect` will catch them. Run **after calibration, BEFORE registration** (registration is near-identity here anyway). Accept that low-level fixed-pattern (DCNU) won't average down — small on IMX571. ([chaoticnebula](https://chaoticnebula.com/cosmetic-correction/))

---

## 3. Recommended recipe

> 🚪 **Both gates now CLOSED with data** (verified 2026-06-02 — see [`data-verification.md`](data-verification.md)):
> - **OFFSET/pedestal ✅ SATISFIED** — no `OFFSET` keyword exists, but the pedestal is empirically uniform across lights *and* flats (dark mode/median **504 ADU**; all frame types floor at ~501). Use **synthetic pedestal ≈ 504 ADU**; `flats == lights` confirmed (no gradient risk).
> - **Dither ❌ NOT DITHERED** — the field is locked to the sensor on both nights (identical hot-pixel coords across all frames/filters; phase-corr = 0). **Consequence: sigma-clipping will NOT remove the fixed hot pixels → CosmeticCorrection is now LOAD-BEARING, not optional.** The 300 s master-dark hot-pixel map is well-matched (the hot-pixel population is stable across 5 days). Temp set-point matches (all 5 °C), so the map is valid.

**Shared:** keep one offset value across lights+flats (verify `OFFSET` consistency in headers). Sort frames by header `FILTER`, not filename (AGENTS.md §8).

### LRGB (L, R, G, B @ 180s)
1. Master flat per filter = combine flats after subtracting **synthetic pedestal ≈ 504 ADU** (verified — dark master median; lights & flats share it; [data-verification.md](data-verification.md)). NB **Blue has only 3 flats** (thin master), and Red/Hα flats span multiple exposures — group/scale before combining.
2. Calibrate lights: **flat only** (pedestal-subtracted), **no dark subtraction**.
3. **CosmeticCorrection**: `Use Master Dark` (the 300s master, as a *map* only) + `Auto Detect` (σ≈3–4). Tune via real-time map preview.
4. → register → sigma-clipped integration (see `integration.md`).

### Hα (@ 300s)
1. Master dark = combine the 15×300s darks.
2. Master flat (Hα) = pedestal-subtracted flats.
3. Calibrate lights: **subtract matched 300s master dark + divide master flat.**
4. **CosmeticCorrection**: `Auto Detect` (master dark already removed most hot pixels; map optional).
5. → register → integrate.

---

## 4. Open questions / uncertainties
- ~~**Dither status unknown**~~ — **RESOLVED: not dithered** ([data-verification.md](data-verification.md)) → CosmeticCorrection load-bearing (above).
- ~~**Exact offset value**~~ — **RESOLVED: ~504 ADU**, uniform across lights & flats (no `OFFSET` keyword exists; measured from the dark master).
- **Synthetic pedestal vs a real pseudo-flat-dark** — if banding/over-correction shows in flats, consider synthesizing flat-darks from the shortest available frames, or measure a per-column offset. Low priority for an aesthetic target.
- **Do we even need darks on Hα?** Arguably the same "skip darks" logic applies, but since we *have* matched 300s darks, using them is the safe win — keep them. **Caveat (adversarial re-check):** 15 darks is the acceptable *minimum*, not comfortable — master-dark noise doesn't average down with the lights, so a 15-frame master injects ~26% of single-frame dark read noise into a stack of only 15 Hα subs. If more 300s darks can be shot (free with a cooled cam, reusable as a library), pushing the Hα master to **20–30** is the single cheapest quality win. If not, A/B whether subtracting a thin 15-dark master beats using it as a *map* only (like LRGB).
- Camera model is *inferred* IMX571-class (AGENTS.md §2); if it's actually IMX455 (full-frame) the dark-current numbers are similar — conclusions unchanged.

---

## 5. Sources
- [PixInsight — Master Calibration Frames](https://www.pixinsight.com/tutorials/master-frames/) — official: matched darks carry bias; when bias is/ isn't needed.
- [Bernd Landmann — Guide to PixInsight's ImageCalibration (PDF)](https://sh-cosmiccanvas.s3.us-west-2.amazonaws.com/Resources/20200902_GuideToPIsImageCalibration.pdf) — the math of dark optimization & why scaling needs bias; variance-minimization `k`.
- [AAVSO — Bias frames and CMOS (scaled vs unscaled darks)](https://www.aavso.org/bias-frames-and-cmos-cameras-scaled-and-unscaled-darks) — the rule: bias required only for scaled darks.
- [Cloudy Nights — No darks needed with ASI2600MM/IMX571?](https://www.cloudynights.com/topic/809056-is-it-true-there-is-no-need-for-darks-with-an-asi2600mm-camera-imx571-chip/) — real-world IMX571 no-dark practice; "if you use flats you need *some* dark/bias reference."
- [Cloudy Nights — Dark Scaling with IMX455/IMX571](https://www.cloudynights.com/topic/801195-dark-scaling-with-latest-cmos-imx455imx571/) — why variance-scaling fails on amp-glow CMOS; Adam Block quote.
- [ZWO ASI2600MM spec (Astronomics)](https://astronomics.com/products/zwo-asi2600mm-p25-monochrome-cooled-camera-aps-c-26mp-imx571-2025) — dark-current figures (0.0022 e⁻/s/px @0 °C), zero-amp-glow claim (marketing — corroborated by users).
- [astrojolo — CMOS calibration challenge](https://astrojolo.com/gears/cmos-calibration-challenge/) — biasless workflow; flat-darks replace bias; pedestal must come out before flat division.
- [opticalmechanics — Mastering Flats, Darks, Bias](https://www.opticalmechanics.com/mastering-flats-darks-and-bias-for-clean-deep-sky-images/) — offset/pedestal removal before division; synthetic-pedestal validity & its mean-only caveat.
- [britastro — Bias Frames for CMOS](https://britastro.org/forums/topic/bias-frames-for-cmos) — short-exposure CMOS bias unreliability; offset-consistency requirement.
- [chaoticnebula — PixInsight Cosmetic Correction](https://chaoticnebula.com/cosmetic-correction/) — master-dark-as-map vs auto-detect; run before registration; dither interplay.
