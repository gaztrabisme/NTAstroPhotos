# Active Work

## Literature Foundation (Research Phase)
**Status:** ✅ COMPLETE + VERIFIED (2026-06-02) — all 7 pages written (main-loop fallback), then **adversarial verification pass** on the load-bearing trio (A/B/D) once the gateway recovered: found & fixed 3 real errors (calibration justification, Hα screen→max operator, drizzle reasoning/binning) + hardened the `OFFSET`/dither gates. C/E/F/G not re-run (physics-solid/low-stakes — see confidence ledger in decisions.md). 60+ cited sources. Ready for build phase.
**Goal:** Build a cited, verified knowledge base across 7 clusters to de-risk the build phase. No processing performed in this phase.

### Clusters & page status
- [x] A — calibration.md — **DONE + VERIFIED** (2026-06-02). Verdict: skip darks on 180s LRGB as a *tolerated approximation* (NOT "negligible dark current" — corrected; leaves fixed-pattern pedestal) + use 300s dark as hot-pixel MAP only; matched-dark subtract Hα (15 = bare min); synthetic pedestal for flats — 🚪 **`OFFSET` is now a hard GATE** (wrong constant → multiplicative gradient).
- [x] B — integration.md — **DONE + VERIFIED** (2026-06-02). Verdict: oversampled→no drizzle (too few dithered subs; **2× binning is the SNR lever**); rejection as a **band** (Percentile for B(9)/G(10), Winsorized for rest); cull only catastrophic, weight rest; LocalNormalization confirmed (multi-night, Scale≥256).
- [x] C — lrgb.md — **DONE** (main-loop, 2026-06-02). Verdict: SPCC baseline (M51=spiral=PI white ref!); KEY — our L (33min) < R (45min), so build super-luminance L+R+G+B(+Hα); soft/denoised chroma; manage desaturation via lightness mask.
- [x] D — narrowband.md — **DONE + VERIFIED** (2026-06-02). Verdict: continuum-subtract pure Hα (Hagen method primary — bw unknown); blend on STARLESS *after QC* (removers eat HII knots on galaxies); inject into Red via **`max()`/NBRGB — NOT screen** (corrected); **Hα-into-luminance discouraged for galaxies**; 3 graded recipes (Recipe 3 = validate vs reference). TODO: find Hα filter bandwidth.
- [x] E — post-processing.md — **DONE** (main-loop, 2026-06-02). Verdict: linear→nonlinear; gradient(gentle)→decon BEFORE denoise→star-separate(linear)→GHS stretch (protect core/star colour)→Hα blend→recombine stars last.
- [x] F — tooling.md — **DONE** (main-loop, 2026-06-02, NO pick per directive). Verdict: free stack (Siril+GraXpert+StarNet+GHS+Cosmic Clarity) covers every step; only real gap vs PixInsight = BXT AI field-variable deconvolution. Decision deferred to build.
- [x] G — m51-references.md — **DONE** (main-loop, 2026-06-02). Verdict: 3.5h yields sharp portrait of the pair + pink HII arms; NOT the faint tidal stream/IFN/Hα cliffs (need 50–500h). Market as portrait, not deep-field.

### Next Steps
- [x] Synthesise cross-cluster decisions into decisions.md
- [x] Resolve the load-bearing calibration call (from cluster A) → recorded as build-phase starting recipe in decisions.md
- [x] Assemble master bibliography (sources.md)
- [x] Brief user; hand off to **build phase** (pipeline implementation)

### → BUILD PHASE (next session) — verify-first checklist
- [x] ✅ **Dither status** — VERIFIED **NOT dithered** (3 methods; [data-verification.md](data-verification.md)) → CosmeticCorrection now load-bearing; LN demoted to optional.
- [x] ✅ **Camera OFFSET / pedestal** — VERIFIED **≈504 ADU**, uniform across lights & flats (no header keyword; measured from dark master).
- [ ] **Hα filter bandwidth** — still open (not in headers); use Hagen synthetic continuum method as primary (Half 2).
- [ ] **Seeing** on imaging nights — still open (no header keyword); estimate from integrated-star FWHM in build.
- [x] Decide **tooling** — DECIDED: **owned config-driven Python pipeline** (`numpy+scipy+astropy`), NOT Siril/PixInsight. Driver = the 3-part deliverable (photos + reproducible code + a tool the observatory reruns). See decisions.md.
- [x] Implement **Half 1** (deterministic linear masters) — BUILT + verified (see below). Half 2 (aesthetic, pairwise-tuned) is the next plan.

## Half 1 — BUILD (deterministic linear masters) — ✅ DONE + VERIFIED (2026-06-03)
Pipeline `m51pipeline/` built via a **contract-first parallel team** (solo foundation+contract → 2 parallel TDD tracks [calibrate/cosmetic | register/integrate/resample/superlum] → solo wire+run → cold adversarial calibration review). Stack: numpy 2.4.6 + scipy + astropy 7.2.0 + Pillow, in `.venv`. Config (`config.toml`) is the keystone — every knob is a one-line diff.
- **All 6 synthetic invariants green** + **all real-data acceptance checks PASS**: hot coords cleared in all 60 cosmetic frames + every master (release-blocking gate); survivor counts exact (L11/R15/G10/B9/Hα15); per-channel master noise ≪ single-sub; previews show the spiral + NGC 5195 companion, tight stars, no worm-trails; Hα HII knots resolved (the Half-2 "wow" lever).
- **KEY FINDING — inter-filter pointing offsets.** The field is locked *within* a channel (hot pixels identical, phase-corr≈0 for consecutive subs) BUT the LRGB/Hα sub-sequences were pointed up to **~322 px apart** on the sensor (re-centred between filters). Raw Red vs Lum-ref = dx=235, dy=−17, real. This refines the earlier "phase-corr=0 across filters" note (that held within-channel/same-pointing). → Registration MUST use a **single global reference** (best Lum frame) across all channels, not per-channel, or the channels ghost in super-L. Verified: masters phase-corr to (0,0) inter-channel.
- **Edge-wrap fix.** Those large shifts via circular `fourier_shift` wrapped the opposite edge in. Switched `subpixel_shift` → `scipy.ndimage.shift(order=1, mode='constant', cval=0)` — non-wrapping, crop-safe, degrades gracefully on a future meridian-flip (vs catastrophic wrap). Finite-fill so integration/super-L need no NaN logic.
- **dark_k tuned 8→50** from the measured master dark (median 504, mad_std 1.48, long warm tail): flags the ~0.2% genuinely-hot population, not 44k marginal pixels. `frame_mask` is the per-frame workhorse; dark-map is insurance.
- **Open (carry to Half 2):** integer-only phase_corr (sub-pixel refinement deferred — minor softening on oversampled data); background gradient/thin-Blue-flat residual visible in previews (Half-2 gradient removal); Hα bandwidth + seeing.

**Data-verification by-products to carry into build:** synthetic pedestal = **504 ADU**; CosmeticCorrection is **load-bearing** (undithered fixed hot pixels — 300 s master-dark map + auto-detect, pre-registration); LRGB=05-14 / Hα=05-19 single-session each (LN optional); Blue has only **3 flats** (thin master); Red/Hα flats span multiple exposures (group before combine).

### Breadcrumbs
- 2026-06-02: Research-first chosen because data is irreplaceable (3.5h integration) and calibration errors are silent + downstream-poisoning. See AGENTS.md §5 for the three load-bearing gaps.
- 2026-06-02 15:37: First dispatch wave (all 7 + 1 retry) failed — HTTP 529 gateway overload, 0 tokens each, nothing ran. Capacity issue, not the task. Staggered auto-retry scheduled for 15:50 (≤3 agents/batch, skips already-written pages). If 529 persists on retry, will pause and surface rather than hammer.
