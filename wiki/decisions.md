# Key Decisions

## [2026-06-02] Run a literature-foundation research phase before building
**Context:** Marketing-grade M51 from 3.5 h of irreplaceable integration with known calibration gaps (300 s darks vs 180 s LRGB lights, no bias). Build-phase errors in calibration are silent and poison everything downstream.
**Decision:** Commission a dedicated research phase (7 clusters) and capture it in a wiki before any processing.
**Forks settled with user:** deep-research per cluster · **tool-agnostic** (defer Siril-vs-PixInsight to build) · all seven clusters (A–G).
**Execution note:** subagent dispatch was 529-overloaded for the entire phase, so all 7 pages were researched **in the main loop** instead (serial web research + synthesis). Same rigour, slower. 57 unique cited sources.

---

## [2026-06-02] Adversarial verification pass on the load-bearing pages
**Context:** Serial main-loop research skipped the planned refute-step (one researcher's bias propagates uncorrected). Gateway recovered, so ran **adversarial verifiers** (job: *refute*, with fresh independent sources) on the three load-bearing/soft pages — **calibration (A), integration (B), narrowband (D)**. The four physics-solid/low-stakes pages (C, E, F, G) were not re-run. **It earned its cost — three real errors + one false alarm.** Material findings, folded back into the pages:
1. **Calibration Claim-1 justification was partly wrong.** "Negligible dark current" doesn't justify skipping darks — darks also remove per-pixel fixed-pattern pedestal (DCNU/FPN/RTS) + defect hot pixels. The *action* (skip darks on LRGB) survives as a **tolerated approximation**; the reasoning was corrected and the residual pedestal is now an acknowledged cost.
2. **Synthetic flat pedestal → `OFFSET` is now a hard GATE,** not a footnote: a *wrong* constant bakes a multiplicative gradient into every channel.
3. **Drizzle reasoning fixed + binning promoted.** "Skip drizzle" holds, but because we have too few dithered subs — not because drizzle is pointless on oversampled data. **2× binning (IntegerResample) is the real oversampled-SNR lever** (now first-class). Rejection is a **band**: Percentile for the 9-sub Blue / 10-sub Green, Winsorized for the rest.
4. **Hα blend operator was wrong.** "Screen into Red" contradicted every source the page cited → corrected to **`max()` / weighted-add / NBRGBCombination** (screen reserved for star-layer restoration). **Hα-into-luminance demoted** to *discouraged for galaxies* (desaturates broadband, blows core — M82 precedent); thin-L is solved by super-luminance. Added **star-removal QC** (removers eat HII knots on galaxies) + **over-subtraction warning** (kills faint signal at 75 min).
5. **False alarm — then a twist.** The verifier flagged a "single- vs multi-night contradiction"; I first dismissed it (I'd fed it a wrong "single-night" premise, and AGENTS.md's "5/14→05/19" *looked* multi-night). **⚠️ The data verification below overturned my dismissal:** LRGB is all 05-14, Hα all 05-19 → each channel is single-session → LN's multi-night rationale does NOT hold. The verifier was right; I was wrong twice before the data settled it. LN is now optional/A-B.

---

## [2026-06-02] Data verification — both calibration GATES closed with the raw data
**Context:** Before building, verified the two load-bearing data facts directly against `Data/` headers + pixels (read-only). Full results + method in [`data-verification.md`](data-verification.md).
- **OFFSET/pedestal ✅ SATISFIED:** no `OFFSET` keyword exists, but the pedestal is empirically uniform across lights *and* flats (dark median **504 ADU**; all frame types floor ~501). → synthetic pedestal **≈ 504 ADU**, `flats == lights` confirmed. Gate closed.
- **Dither ❌ NOT DITHERED:** field locked to the sensor on both nights (identical hot-pixel coords across all frames/filters; phase-corr = 0, method validated). **→ sigma-clip can't remove the fixed hot pixels → CosmeticCorrection is now LOAD-BEARING** (well-matched: stable hot-pixel population + 300 s master-dark map; temp set-points all 5 °C, so the map is valid).
- **Date fact corrected:** each channel is single-session → **LocalNormalization demoted to optional/A-B** (overturns my own earlier "multi-night → use LN" call).
- **Bonus confirmations:** inventory matches AGENTS.md exactly; flats present for all 5 filters (Blue only 3 — thin master); all set-point 5 °C.
**Effect:** the biggest residual *data* risk is retired — no surprises left to find in the raw frames before build.

---

## [2026-06-03] Tooling: own a config-driven Python pipeline (not Siril/PixInsight)
**Context:** The deliverable is **three things, not one** — (a) marketing-grade M51 images, (b) reproducible code the observatory owns, (c) a config-driven tool they rerun on future data. That reframes the tooling fork: an app (Siril/PixInsight) delivers (a) but not (b)/(c).
**Decision:** Build a lean **Python pipeline on `numpy + scipy + astropy`** (+ Pillow for previews). `astropy.io.fits` is the domain's standard library (BZERO/unsigned handled, proper FITS writes); everything else is plain array code. **Rejected** ccdproc / photutils / skimage / astroalign as failing the lean bar (each adds indirection where ~15–40 lines of numpy is clearer and more legible for the observatory). astroalign kept only as an **optional lazy Hα-registration fallback** (default off). The **config file is the keystone** — every path/param/knob lives there; a param sweep is a one-line diff.
**Split:** **Half 1 = deterministic** (calibrate→cosmetic→register→integrate→2×bin→super-L→preview; one correct answer, verified by metrics). **Half 2 = aesthetic** (stretch, Hα blend, colour, stars; matter of taste, tuned by the user's pairwise human-in-the-loop loop).

## [2026-06-03] Half 1 built + verified (contract-first parallel team)
**Pattern:** solo foundation + frozen `CONTRACT.md`/on-disk contract + 6-test synthetic harness → 2 parallel TDD subagents (Calibration | Integration) against the frozen contract, disjoint files, on-disk-FITS-only handoff → solo wire + end-to-end run → cold adversarial calibration review. Every stage module ≤120 logic lines.
**Result:** all 6 invariants green; all real-data acceptance gates PASS (hot coords cleared everywhere [release-blocking], exact survivor counts, master-noise ≪ sub-noise, clean previews with spiral + NGC 5195 + resolved Hα knots). Outputs: linear `master_{LRGB,Halpha}.fits` + `master_superL.fits` (1044×1562, 2× binned) + manifest; `Data/` untouched.
**Two build-time corrections (verified against the data):**
1. **🔵 Inter-filter pointing offsets up to ~322 px.** The field is locked *within* a channel (consecutive subs phase-corr≈0) but the LRGB/Hα sub-sequences were re-pointed between filters (raw Red vs Lum-ref dx=235/dy=−17, real). This **refines** the data-verification "phase-corr=0 across filters" note (that was within-channel). → registration uses a **single global reference (best Lum)** for all channels; masters verified co-registered (inter-channel phase-corr=(0,0)). Per-channel registration would ghost the super-L.
2. **🔴→✅ Non-wrapping registration.** Those large shifts via circular `fourier_shift` wrapped opposite edges in. `subpixel_shift` → `scipy.ndimage.shift(order=1, mode='constant', cval=0)`: non-wrapping, crop-safe, graceful on future meridian flips; finite-fill so integration/super-L need no NaN logic.
**Tuning:** `dark_k` 8→**50** from the measured master dark (median 504, mad_std 1.48, long warm tail) — flags ~0.2% genuinely-hot, not 44k marginal; `frame_mask` (per-frame) is the workhorse, dark-map is insurance.
**🔴→✅ Adversarial calibration review (cold, refute-job) — found 1 real bug, recipe otherwise sound.** Headline attacks FAILED to refute (verified on real data): LRGB pedestal-before-division correct; Hα does NOT double-subtract pedestal (calibrated Hα sky median = 14 ADU); Hα/dark exposure+temp match (both 300s/5°C); foreign-flat exclusion byte-exact; flat normalization = 1.000; dark_k=50 flags all 5 hot coords + only 0.2%. **The one real bug: the divide-by-zero guard was dead** — `_FLOOR=1e-6` with `np.abs()` missed the ~5 NEGATIVE dead-flat pixels (≈−0.0002) per channel, so `signal/flat` hit −28M ADU and `abs()` even let a negative flat flip the signal's sign; only luck (downstream `frame_mask`) scrubbed it. **Fixed at source:** `_FLOOR`→**0.1** (physical min flat response) + `np.where(flat < _FLOOR, _FLOOR, flat)` (rejects negatives, clamps bounded+finite, no NaN cascade). Re-verified: dead pixels → bounded 24960 not −28M; invariants green; re-ran end-to-end.
**Deferred refinements (recorded, low priority for an aesthetic target):** (a) sub-pixel phase_corr (integer-only now — minor softening on oversampled data); (b) SNR-weight the cross-EXPTIME flat-group combine (currently equal-weight median injects a little thin-group flat noise); (c) a "single-pixel-ness" gate on `frame_mask` (exceed neighbors, not just the median) — verified NOT eating cores now (star FWHM preserved +2%), but tightens the margin; (d) background gradient removal (faint rings/thin-Blue-flat residual in previews); (e) Hα bandwidth + seeing — all Half-2 / future-hardening.

---

## The integrated pipeline (what the 7 clusters converge on)

Research across all clusters converges on one coherent, **tool-agnostic** linear→nonlinear pipeline. This is the build-phase **starting recipe**:

**Calibration (A)** — *biasless, per channel:* ✅ **gates closed: pedestal ≈504 ADU (uniform); NOT dithered → CosmeticCorrection load-bearing** ([data-verification.md](data-verification.md)).
- **LRGB (180 s):** divide **504-ADU**-pedestal-subtracted flats; **no dark subtraction** — a *tolerated approximation* (skips real fixed-pattern pedestal, not free; justified by aesthetic target + the CC fallback, **not** by "negligible dark current"); **CosmeticCorrection is load-bearing** (no dither → sigma-clip won't remove the fixed hot pixels) — use the 300 s master dark as a **hot-pixel map** + aggressive auto-detect, run before registration. Map is valid (set-points all 5 °C; hot-pixel population stable).
- **Hα (300 s):** subtract the **matched 300 s master dark** (15 = bare minimum; shoot more if possible) + pedestal-subtracted flats; CosmeticCorrection auto-detect.
- CosmeticCorrection runs **after calibration, before registration.**

**Integration (B)** — register (Lanczos; near-identity — undithered) → **LocalNormalization optional/A-B** (single-session per channel — *not* multi-night; Scale ≥256 if used, can add blotch on thin B/G) → rejection as a **band**: **Percentile for B(9)/G(10), Winsorized for L/R/Hα** (kills transients; **won't** remove the undithered fixed hot pixels — CC does that upstream); **PSFSignalWeight** weighting (matters most for the variable Hα subs). **Cull only catastrophic subs**, weight the rest. **No drizzle** (oversampled + undithered) → **2× binning (IntegerResample) is the SNR lever instead**, esp. for faint Hα/bridge.

**Luminance (C)** — ⭐ build a **super-luminance = L+R+G+B (+ optional Hα)** because our L (33 min) is thinner than R (45 min). Highest-leverage SNR move in the project.

**Colour (C)** — RGB combine → BackgroundNeutralization → **SPCC** (M51 is a spiral; PixInsight's white reference *is* an average spiral galaxy) → SCNR → chrominance-only denoise (colour may be soft).

**Linear post (E)** — gradient removal (**gentle** — protect tidal structure) → **deconvolution on super-L BEFORE denoise** → light denoise → **star separation while linear**.

**Stretch (E)** — **GHS** (symmetry point near background; protect bright core + star colour; RGB mode), starless and stars **separately**.

**Hα blend (D)** — ⭐ the wow lever: **continuum-subtract** a pure-Hα (Hagen synthetic method primary — `Ha_bw` unknown; start low, watch for over-subtraction killing faint knots), blend **on the starless image** *after QC* (confirm star removal didn't eat HII knots/core; mask the nucleus — else use non-starless NBRGB), inject into **Red** via **`max()` / weighted-add / NBRGBCombination — *not* screen**. **Hα-into-Luminance is discouraged for galaxies** (use super-luminance for thin-L instead). Three graded recipes (subtle→dramatic); Recipe 3 = validate vs a real M51 reference before shipping.

**Finish (E)** — LRGBCombination (lightness mask, manage desaturation) → post-stretch denoise/local contrast → saturation (masked) → modest star reduction → **recombine stars last** → crop the pair → export.

**Realistic outcome (G)** — a **sharp, vibrant portrait of the NGC 5194+5195 pair with glowing pink star-forming arms**. NOT the faint extended tidal stream / IFN / Hα cliffs (those need 50–500 h). Market as a portrait, not a deep-field.

---

## Cross-cluster tension to resolve in build
- **LocalNormalization (B) vs continuum subtraction (D):** LN improves integration but can **destroy** continuum subtraction. → Keep a **separate non-LN, linear Hα+R pair** specifically for the Hα continuum step; use LN for the normal integrations.

## Must-verify before/early in build (cheap checks, big consequences)
1. ✅ **DONE — `OFFSET`/pedestal** (A) — no keyword exists; measured **≈504 ADU**, uniform across lights & flats. Gate closed. ([data-verification.md](data-verification.md))
2. ✅ **DONE — Dither status** (A/B) — **NOT dithered** (verified 3 ways). → CosmeticCorrection load-bearing; LN demoted to optional. Gate closed.
3. ⬜ **Hα filter bandwidth** (D) — *still open* (not in headers). Use Hagen's synthetic continuum method as primary; bandwidth formula only as a cross-check.
4. ⬜ **Seeing on the imaging nights** (B) — *still open* (no header keyword; could estimate from integrated-star FWHM in build). Sets sharpening headroom; doesn't change "oversampled→no drizzle / bin instead".

## Open / deferred decisions (build session owns these)
- **Tool choice** (F) — free stack (Siril+GraXpert+StarNet+GHS+Cosmic Clarity) covers every step; **only real gap = BXT AI field-variable deconvolution.** Weigh cost vs the marginal sharpening edge (our clean RC optics need it less). Gary's reproducibility preference (scripted Siril+Python) is a factor.
- **Hα blend intensity** (D) — produce all three graded recipes, pick by eye against the wow brief.
- ~~**How much Hα into super-luminance** (C/D)~~ — **largely resolved by the re-check: discouraged for galaxies.** Keep Hα in Red; at most a minimal knot-masked touch into L. Solve thin-L with the broadband super-luminance, not narrowband.

## Candidate build-phase experiments
- **Software-bin for SNR** (B) — *promoted from experiment to recommendation* by the re-check (it's the correct oversampled-SNR lever); still A/B *how much* it helps faint Hα/bridge vs resolution given up.
- **BXT vs Cosmic Clarity** (E/F) — same stack both ways; settle whether paid decon is worth it for a marketing shot.

## Rejected / closed approaches
### Scaled darks for the 180 s LRGB lights — REJECTED
**Why considered:** reuse the 300 s darks for the 180 s lights.
**Why rejected — the mechanism:** dark scaling multiplies the *thermal* signal but the fixed **bias pedestal** must be removed first — and we have **no bias**. Also, variance-based scaling misbehaves on CMOS. So scaling is doubly closed. Skip darks on LRGB entirely instead.
### Drizzle integration — REJECTED
**Why:** drizzle only reconstructs *undersampled* data. At 0.388″/px we're **oversampled** for any realistic seeing → drizzle adds nothing but file size and noise.
### Raw Hα added straight into Red — REJECTED
**Why:** the Hα frame carries stellar/continuum signal too → shifts colour balance and **bloats stars magenta**. Use continuum subtraction + starless blending instead.

## Forks still owned by the user (unchanged)
- **Tool choice** — Siril-centric (free) vs PixInsight-centric; decided in build, informed by `tooling.md`.
- **Hα blend intensity** — how hard to push for the wow brief; graded recipes in `narrowband.md`.

---

## Confidence ledger (post-verification, 2026-06-02)
Honest read of where the foundation stands after the adversarial pass:

| Page | Confidence | Note |
|------|-----------|------|
| **calibration (A)** | **High — gates CLOSED** | Pedestal ≈504 ADU verified uniform; data **not dithered** → CosmeticCorrection load-bearing (now planned for, not a surprise). Justification corrected; biasless-skip is a tolerated approximation. The two gates that were the risk are resolved. |
| **integration (B)** | **High** | Drizzle reasoning + binning fixed; rejection now per-channel. **LN corrected to optional/A-B** (single-session per channel, *not* multi-night — my earlier call was wrong, data settled it). No-dither handled upstream by CC. Cull/weight philosophy was already solid. |
| **narrowband (D)** | **High after fixes** | Had the one real technical error (screen→max) + a galaxy-specific blind spot (star removal eating knots, Hα-in-L). Now corrected and matches real M51 workflows (Brecher). |
| **lrgb (C)** | **High, unverified** | Physics-solid (super-luminance SNR), *not* adversarially re-checked. Super-luminance ⭐ stands. |
| **post-processing (E)** | **Medium-high, unverified** | Step-order is mainstream; decon-before-denoise has some community dispute we may have flattened. Re-check if it becomes load-bearing. |
| **tooling (F)** | **High, low-stakes** | Capability matrix; no decision made (deferred to you). |
| **m51-references (G)** | **High, low-stakes** | Expectation-setting; corroborated by the surface-brightness ladder. |

**Bottom line:** the three load-bearing pages are now genuinely verified (errors found *and fixed*), **and the two data gates that were the largest residual risk are now closed against the raw frames** (pedestal ≈504 uniform; not dithered → CC load-bearing; LN demoted). C/E carry physics-solid claims that weren't independently refuted — flag them if a costly call rests on one. Remaining open items are minor and build-resolvable: **Hα filter bandwidth** (use Hagen's method) and **seeing** (estimate from FWHM). The foundation is fortified; the build can start on solid ground.
