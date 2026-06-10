# Registration & Integration (Cluster B)

> **One-line:** We're **oversampled** (0.388″/px) → **no drizzle**, and **2× binning** is the SNR lever instead; with **9–15 subs/channel** use **Winsorized Sigma Clipping** (drop to **Percentile** for the 9-sub Blue), **cull only catastrophic subs, weight the rest** (SNR grows as √N). **LocalNormalization is optional/A-B here** (each channel is a single short session — verified — not multi-night), and **the data is NOT dithered** so sigma-clip won't remove fixed hot pixels → CosmeticCorrection (pre-registration) carries that load.

_Researched 2026-06-02 (main-loop fallback; subagent gateway 529-saturated). Sources at bottom._

---

## 1. Theory / mechanism

**Registration** = geometrically aligning every sub onto a common reference so the same star lands on the same pixel. Done by detecting stars, solving a transform (translation/rotation/scale, optionally local distortion), and resampling sub-pixel. **CosmeticCorrection must already have run** (see `calibration.md`) — alignment *smears* uncorrected hot pixels into diagonal "worm" trails.

**Integration** = combining the registered subs pixel-by-pixel. Two distinct jobs that people conflate:
- **Pixel rejection** — at each pixel, across the stack, throw out outlier values (cosmic rays, plane trails, residual hot pixels, satellites). This is *per-pixel*, not per-frame.
- **Frame weighting** — give better subs more influence on the mean. This is *per-frame*.

### Why √N is the master equation
Stacking beats down random noise: SNR improves as **√N** (N = number of subs / total integration). This single fact drives every culling decision below — dropping a sub *always* costs you √N signal, so a sub must be actively *harmful* to be worth removing.

### Rejection algorithms — and why frame count decides which
Rejection works by estimating a per-pixel center (median) and spread (sigma), then clipping values too far out. With **few frames the sigma estimate itself is noisy**, so robust variants matter:

| Algorithm | Mechanism | Best when |
|-----------|-----------|-----------|
| **Percentile clipping** | Clips by fixed percentile of the stack | Very small N (3–6) |
| **Winsorized sigma clipping** | Sigma clipping but outliers are *pulled to the clip bound* (winsorized) before recomputing sigma → robust sigma estimate | **N < ~20** ← us |
| **Linear-fit clipping** | Fits a line through each pixel's values across frames; rejects off-line points | N ≥ ~20–25 |
| **(Generalized) ESD** | Iterative extreme-Studentized-deviate test | Large N, well-behaved |

The mainstream rule is really a **band, not a single threshold** (sharpened by the adversarial re-check): **Percentile clipping for ≤~8 subs · Winsorized sigma for ~8–20 · linear-fit for 20+.** Sigma-based rejection needs enough samples to estimate σ robustly; below ~8–10 the σ estimate is itself dominated by the outliers you're trying to reject, which is why Percentile (fixed-fraction, no σ estimate) is the safer tool at the very low end. Winsorized is also specifically good at killing transient artifacts (planes/satellites) with limited data. ([chaoticnebula](https://chaoticnebula.com/pixinsight-image-integration/), [dslr-astrophotography](https://dslr-astrophotography.com/detailed-pixel-rejection-methods/), [CN — avoid Winsorized on small stacks](https://www.cloudynights.com/forums/topic/660833-does-winsorized-sigma-clipping-make-sense/))

**The rejection↔SNR tradeoff:** rejection discards real signal too, so it *lowers* stack SNR — and that cost bites harder when you have few subs to spare. So tune to reject *only* true outliers, not aggressively. Typical start: **KL≈4.0 (low), KH≈3.0 (high)**; leave defaults unless a specific artifact survives. ([chaoticnebula](https://chaoticnebula.com/pixinsight-image-integration/))

### Drizzle — when it does anything (and the nuance the first pass missed)
Drizzle reconstructs sampling detail **only for undersampled, well-dithered data**. It does **not** invent resolution. Undersampled ≈ pixel scale coarser than seeing ÷ 2–3 (e.g. 2″ seeing → critical ≈ 0.66″/px). ([arXiv Drizzle paper](https://arxiv.org/pdf/astro-ph/9808087), [HighPointScientific](https://www.highpointscientific.com/astronomy-hub/post/astro-photography-guides/undersampling-and-oversampling-in-astrophotography))

**Correction (adversarial re-check):** drizzle has a *second*, resolution-independent function the first pass ignored — at **scale 1×** it avoids the interpolation/resampling artifacts (ringing, aliasing) that normal StarAlignment bakes in, and renders noise at a finer scale. The PixInsight team recommends 1× drizzle even for oversampled data *for this reason*. **BUT** that benefit is gated on **well-dithered data AND ≥15 subs** — which only R and Hα meet, and only if dithering was used. So for us the practical conclusion (skip drizzle) survives, but the *reason* is "too few dithered subs," not "drizzle is pointless on oversampled data." The genuine SNR lever for oversampled data is **2× binning (IntegerResample)** — see below. ([Adam Block — PI team recommends scale-1 drizzle to avoid resampling artifacts](https://forum.adamblockstudios.com/forums/discussion/963/), [Urban Astrophotography — when to bin oversampled data](https://urbanastrophotography.com/index.php/2024/04/16/pixinsight-guide-integerresample-knowing-when-to-bin-your-data/))

### Normalization
**LocalNormalization** equalizes background and gradient/transparency differences between subs *before* integration — important for multi-night data where sky brightness varied. It markedly improves rejection (outliers stand out better against a normalized background). ([Stirling Astrophoto](https://stirlingastrophoto.com/posts/localnormalization-and-reference-image/))

---

## 2. Applied to OUR data ⭐

**Sampling:** 0.388″/px is **finer than critical sampling** for any realistic seeing (even superb 1.2″ seeing wants ~0.4–0.6″/px; typical 2–3″ seeing wants 0.7–1.0″/px). We are **oversampled, never undersampled** → **no drizzle** (resolution gain is zero, and we lack the ≥15-dithered-subs to earn even scale-1's artifact-cleanup — see theory). The resolution we have to spare is better *spent* than wasted: **2× binning (IntegerResample) is our SNR lever** — it halves linear resolution we don't need and roughly doubles per-pixel SNR, which matters most for the faint Hα knots and any bridge/tidal structure. Treat binning as a first-class option (test it on the faint stuff), not an afterthought.

**Frame counts:** L 11 · R 15 · G 10 · B 9 · Hα 15. **R and Hα (15) sit comfortably in the Winsorized-sigma band; L (11) is fine; but B (9) and G (10) are at/below the ~8–10 statistical floor for σ-based rejection.** For **Blue and Green, A/B Percentile clipping against Winsorized** and set rejection limits *gently* — these channels can least afford lost pixels, and 9 samples can't robustly estimate σ. Blue is doubly exposed (it also gets *no* dark subtraction), so integration rejection + CosmeticCorrection are its only hot-pixel defenses — lean harder on CC there.

**The wobbly Hα subs (our key cull decision):** AGENTS.md flags some Hα subs with eccentricity ~0.45 and few detected stars = tracking wobble. The research is unambiguous: **don't crop to the "best 20%."** With only 15 Hα subs, each one is ~5 min of our deepest channel. Rule:
- **Cull** a sub only if it's *catastrophic* — trailed/doubled stars, a cloud, a tracking failure that registration can't solve. Use the sidecar `*.info.txt` Quality scores (0.39–0.78) + eccentricity to *flag*, then eyeball (Blink) before disabling.
- **Keep and down-weight** the merely-mediocre via **PSFSignalWeight** (PixInsight's combined FWHM+SNR quality score). A slightly soft sub still adds signal. ([Keen Astro](https://keenastro.com/knowledge-base/subframe-selector-analysing-and-weighting-your-data/), [CN: accept/reject subs](https://www.cloudynights.com/topic/765600-how-does-one-choose-to-accept-or-reject-subs/))
- Note FWHM and SNR **don't strongly correlate** — a low-SNR sub may be sharp. Don't cull on one metric alone.
- **Honest weight on weighting (adversarial re-check):** PSFSignalWeight is the right metric and rarely hurts, but its SNR payoff is **largest when subs vary and shrinks toward zero when they're homogeneous.** So it matters mainly for the **wobbly Hα subs** (which genuinely vary); for the tight LRGB sets it's cheap insurance, not a major lever. The real low-N gains are in the *cull* decision and in *not over-rejecting* — don't oversell weighting.

**LocalNormalization — optional/A-B, NOT multi-night-justified (corrected by data, [data-verification.md](data-verification.md)):** the lights are **not** spread across nights — **LRGB is all 05-14** (each filter a single ~25–55 min session) and **Hα all 05-19**, so every channel integrates from *one short session*. *(I earlier "rebutted" the adversarial verifier by claiming multi-night; the actual DATE-OBS shows that was wrong — the verifier's instinct was closer to right.)* So LN's classic multi-night-transparency rationale **does not apply**; the only weak justification is within-session airmass drift over the session. Treat LN as **optional and A-B-tested on the final stretched result**, especially on the thin **B(9)/G(10)** stacks where few reference candidates + a small Scale can *add* background blotch — if used, pick the reference by PSFSignalWeight + eyeball, keep **Scale ≥256**. ([chaoticnebula — LN scale/artifacts](https://chaoticnebula.com/pixinsight-local-normalization/))

**Dithering — NOT present (verified, [data-verification.md](data-verification.md)).** The field is locked to the sensor (identical hot-pixel coords across all frames; phase-corr = 0). Two consequences for integration: **(1)** sigma-clip rejection **cannot** remove the fixed hot pixels (they're consistent, not per-pixel outliers) — they're handled upstream by **CosmeticCorrection** (`calibration.md`), which is now load-bearing; rejection still kills *transients* (satellites/cosmic rays) that do differ per frame. **(2)** Registration is **near-identity** (sub-pixel guiding residuals only, ±0.3 px) — still run StarAlignment for those, but for the low-star **Hα** set you can register with minimal/identity alignment rather than relying on star detection.

**Reference frame:** pick the highest-quality sub per channel (best `info.txt` score / lowest FWHM, round stars) as the registration + normalization reference.

---

## 3. Recommended recipe (per channel)

1. **SubframeSelector** — measure FWHM, eccentricity, SNRWeight; import the sidecar `info.txt` scores as a sanity cross-check. **Blink** the flagged subs.
2. **Cull** only catastrophic subs (trails, clouds, unsolvable wobble). Expect to drop ~0–2 per channel, not a third.
3. **StarAlignment** to the best reference sub (global registration; enable local distortion only if corners show field rotation — unlikely at our 20′×13.5′ on a well-corrected RC).
4. **LocalNormalization** against the same reference — **optional/A-B** (single-session data; see §2). Skip or test both on the final stretch.
5. **ImageIntegration**: **Winsorized Sigma Clipping**, KL≈4 / KH≈3, **PSFSignalWeight** weighting, additive+scaling normalization. Iterate KL/KH only if a specific artifact survives.
6. Sanity-check the **median noise-reduction** value ImageIntegration reports; if aggressive rejection is hurting it, loosen the clips.
7. (Hα) same recipe; accept that the wobbly subs slightly raise the integrated FWHM — we deliberately trade a little sharpness for the 75 min of depth that powers the wow blend.

---

## 4. Open questions / uncertainties
- **Seeing at Nha Trang on these nights** — unknown; assumed 1.5–3″. Doesn't change the "oversampled → no drizzle" conclusion (robust across that whole range), but it sets how much sharpening headroom we really have (see `post-processing.md`).
- **Exact cull count** — data-dependent; decide at Blink time, not in advance.
- **2× binning is now a recommendation, not just an experiment** (see §2) — the correct SNR lever for oversampled data. Still worth A/B-ing *how much* it helps the faint Hα/bridge vs the resolution given up, but it's no longer a maybe.
- **Registration of low-star Hα subs** — if a wobbly sub has too few stars to solve, it auto-drops; verify the survivor count.
- **The continuum-subtraction Hα+R pair is a separate, non-LN product** (see `narrowband.md`): LocalNormalization can *destroy* continuum subtraction, so build an un-normalized linear Hα and R specifically for it — **but still register both to the common reference, and run DBE/ABE on both before subtracting** (a gradient in either transfers into the result). The non-LN choice is about normalization, not skipping gradient removal.

---

## 5. Sources
- [chaoticnebula — PixInsight Image Integration](https://chaoticnebula.com/pixinsight-image-integration/) — Winsorized<20 / Linear-fit 20+ rule; KL4/KH3 defaults; rejection lowers SNR.
- [dslr-astrophotography — A detailed look into Pixel Rejection](https://dslr-astrophotography.com/detailed-pixel-rejection-methods/) — mechanism of each rejection algorithm; percentile for tiny N.
- [Keen Astro — SubframeSelector: Analysing and Weighting](https://keenastro.com/knowledge-base/subframe-selector-analysing-and-weighting-your-data/) — cull trash, weight the rest; PSFSignalWeight.
- [Cloudy Nights — How does one choose to accept or reject subs?](https://www.cloudynights.com/topic/765600-how-does-one-choose-to-accept-or-reject-subs/) — over-culling hurts SNR (√N); FWHM/SNR weak correlation.
- [Stirling Astrophoto — LocalNormalization & reference image](https://stirlingastrophoto.com/posts/localnormalization-and-reference-image/) — what LocalNormalization fixes; reference choice.
- [arXiv astro-ph/9808087 — Drizzle (Fruchter & Hook)](https://arxiv.org/pdf/astro-ph/9808087) — the primary drizzle paper; reconstruction of *undersampled* images.
- [HighPointScientific — Undersampling & Oversampling](https://www.highpointscientific.com/astronomy-hub/post/astro-photography-guides/undersampling-and-oversampling-in-astrophotography) — pixel-scale vs seeing; oversampling defined.
- [Stellar Nomads — Pixel Scale Explained](https://www.stellarnomads.com/pixel-scale-astrophotography/) — 1–3″/px practical sampling band.
