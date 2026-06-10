# LRGB Compositing (Cluster C)

> **One-line:** Process colour and detail separately because the eye reads detail from **brightness, not colour**; for M51 specifically, PixInsight's colour standard *is* an average spiral galaxy so **SPCC is the ideal neutral baseline** — but note **our L (33 min) is thinner than our R (45 min)**, so we should build a **super-luminance** (L+R+G+B, later +Hα) rather than lean on L alone.

_Researched 2026-06-02 (main-loop fallback). Sources at bottom._

---

## 1. Theory / mechanism

**LRGB** = a sharp mono **L**uminance layer carrying detail + SNR, married to **R/G/B** that carry only colour. It works because of a fact about *us*, not the optics:

> **Under the hood:** the human visual system resolves fine detail almost entirely through **luminance** (brightness), and is far coarser at **chrominance** (colour). So you can deliberately **blur the colour data** and the eye won't notice — it pulls all the sharpness from the L layer. This is the exact same trick as JPEG/video **chroma subsampling**: store brightness at full res, colour at half. ([astro-photo.fr](https://astro-photo.fr/treatment2.html), [Wikipedia: LRGB](https://en.wikipedia.org/wiki/LRGB))

**CIE L\*a\*b\*** is the colour space that makes this clean: it splits an image into **L (lightness)** and **a, b (colour)** — exactly the luminance/chrominance separation LRGB exploits. LRGBCombination swaps your high-SNR mono L in for the Lab lightness channel while keeping the RGB's a/b. ([Light Vortex](https://www.lightvortexastronomy.com/tutorial-combining-monochrome-r-g-and-b-images-into-a-colour-rgb-image-and-applying-luminance.html))

**The payoff:** detail is "cheap" to collect in mono (no Bayer loss, all photons in one channel), and colour can be collected/processed more cheaply (binned, blurred, denoised hard) without hurting the look. **Put your effort into L; let colour be "good enough but smooth."**

**The classic failure mode:** the L layer usually has **much higher contrast** than the RGB. When you substitute it in, the result can look **muted/desaturated** — the bright luminance "washes out" the colour. Fixing this is most of the LRGB craft. ([astroimages.weebly](https://astroimages.weebly.com/lrgb-combine.html))

### Colour calibration: accurate vs aesthetic
Two routes to a colour baseline:
- **Background Neutralization + Color Calibration** (manual, reference-star based), or
- **SPCC** (SpectroPhotometric Color Calibration) — calibrates against **Gaia star spectra**, accounting for your sensor + filter curves. Physically grounded, repeatable. Needs a **plate-solve** (astrometry) on the image + downloaded star databases. ([PixInsight SPCC docs](https://pixinsight.com/doc/docs/SPCC/SPCC.html))

Crucial detail for us: PixInsight's white reference is **"an average face-on spiral galaxy"** (averaged S0–Sdm spectra), *not* sunlight. ([SPCC docs](https://pixinsight.com/doc/docs/SPCC/SPCC.html)) So for a spiral galaxy target, SPCC's standard is almost tailor-made. SPCC isn't *strictly* required for an aesthetic image, but the mainstream and sane approach is **SPCC first for a neutral, documented baseline → then aesthetic tweaks to taste.** ([Night Sky Pics](https://nightskypics.com/pixinsight-spectrophotometric-color-calibration/), [chaoticnebula SPCC](https://chaoticnebula.com/color-balancing-with-pixinsight-spectrophotometric-color-calibration/))

---

## 2. Applied to OUR data ⭐

**Win #1 — M51 is a spiral, and so is PixInsight's white reference.** Run **SPCC** (PixInsight) or **Siril's SPCC** as the colour baseline. We already have RA/DEC in the FITS headers (AGENTS.md §3), so plate-solving is trivial. This gives a defensible neutral colour starting point; we then push saturation/aesthetics deliberately (and log it, per the wow-brief).

**Win #2 / the wrinkle — our luminance is THIN.** Integration times: **L = 33 min**, R = 45, G = 30, B = 27, Hα = 75. Normally L is the *deepest* channel; here **R is deeper than L.** Leaning on a 33-min L alone wastes the SNR sitting in the other channels. So:
- Build a **super-luminance**: integrate L **+ R + G + B** (all carry galaxy detail) into a combined luminance with much higher SNR than L alone. Optionally fold **Hα** into luminance too (the spiral-arm structure boost — see `narrowband.md`).
- **Heads up — why this is the right call:** SNR adds in quadrature across independent exposures. A 33-min L plus ~102 min of RGB roughly *doubles+* the effective luminance integration. The cost is a slightly "synthetic" luminance colourimetry, which is irrelevant because luminance is colourless by definition. This is the single highest-leverage SNR decision in our whole pipeline.

**Win #3 — colour can be soft.** Our RGB (27–45 min/channel) is enough for smooth colour if we **denoise chrominance hard and even blur it slightly** before combine — the L (super-L) carries the detail. Don't burn anxiety over RGB sharpness.

**Manage desaturation:** because our super-L will be high-contrast, expect the muted-colour effect. Counter it: reduce chroma noise *before* saturating, enable **Chrominance Noise Reduction** in LRGBCombination, apply L through a **lightness mask** (protect the bright galaxy core + star colours), and consider applying L at **<100%** strength.

**The inverted slider gotcha:** in LRGBCombination, **Saturation < 0.5 = MORE saturation**, > 0.5 = less. Counterintuitive; don't crank it the wrong way. ([theastrogeek](https://www.theastrogeek.com/dark_sky_journal/pixinsight-lrgb-combine-tutorial))

---

## 3. Recommended recipe

**On the RGB (colour) side:**
1. Combine R, G, B → linear RGB (ChannelCombination).
2. **BackgroundNeutralization** → **SPCC** (plate-solved; spiral-galaxy white ref). Aesthetic tweaks deferred to non-linear stage.
3. **SCNR** (remove green cast — galaxies have no green; a green tint is always an artifact).
4. **Chrominance noise reduction** while still linear-ish (TGVDenoise / MultiscaleLinearTransform targeting **Chrominance** only). Colour may be gently blurred.

**On the luminance side:**
5. Build **super-luminance** = integrate L+R+G+B (+optionally Hα). This is the layer that gets the heavy lifting (deconvolution, stretch, sharpening — see `post-processing.md`).

**Combine:**
6. Stretch RGB and super-L to comparable brightness (LRGBCombination works in linear or non-linear; most do it non-linear).
7. **LRGBCombination**: insert super-L as lightness; enable **Chrominance Noise Reduction**; set Saturation (remember <0.5 = more); apply through a **lightness mask** protecting core + stars; consider L weight <1.0 if colour washes out.
8. Recover saturation (CurvesTransformation on saturation, masked) and verify **star colours** survived.

---

## 4. Open questions / uncertainties
- **How much Hα to fold into super-luminance** — couples to `narrowband.md`; decide blend weight there. Too much Hα-in-L makes arms glow but can flatten non-Hα detail.
- **Siril vs PixInsight LRGB** — both can do it (Siril has SPCC + L-as-luminance via Lab); mechanics differ. Tool choice deferred (`tooling.md`).
- **Super-luminance colour neutrality** — combining filters with unequal depth can tint the *luminance*; irrelevant for L (colourless) but verify it doesn't bias SPCC if you accidentally feed super-L into colour steps. Keep colour and luminance pipelines separate.
- **Do we even need a separate L?** With R deeper than L, one could argue for pure deep-RGB. But super-luminance (L+RGB) strictly dominates either alone — keep LRGB.

---

## 5. Sources
- [Wikipedia — LRGB](https://en.wikipedia.org/wiki/LRGB) — definition; high-quality mono + lower-quality colour.
- [astro-photo.fr — LRGB treatment](https://astro-photo.fr/treatment2.html) — luminance carries detail+noise; colour can be Gaussian-blurred; synthetic-L via Lab.
- [Light Vortex — Combining RGB + applying Luminance](https://www.lightvortexastronomy.com/tutorial-combining-monochrome-r-g-and-b-images-into-a-colour-rgb-image-and-applying-luminance.html) — LRGBCombination mechanics; Lab lightness substitution.
- [astroimages.weebly — LRGB Combine](https://astroimages.weebly.com/lrgb-combine.html) — L higher contrast than RGB → muted colour failure mode.
- [The Astro Geek — PixInsight LRGB step by step](https://www.theastrogeek.com/dark_sky_journal/pixinsight-lrgb-combine-tutorial) — inverted saturation slider (<0.5 = more); chrominance noise.
- [PixInsight — SPCC documentation](https://pixinsight.com/doc/docs/SPCC/SPCC.html) — Gaia-based; spiral-galaxy white reference; plate-solve requirement.
- [Night Sky Pics — SPCC in PixInsight](https://nightskypics.com/pixinsight-spectrophotometric-color-calibration/) — SPCC vs manual; SPCC-first-then-tweak workflow.
- [chaoticnebula — SPCC](https://chaoticnebula.com/color-balancing-with-pixinsight-spectrophotometric-color-calibration/) — accounts for sensor + filter curves; setup.
- [Rob Gendler — Color CCD Imaging with Luminance Layering](http://www.robgendlerastropics.com/LRGB.html) — classic reference on luminance layering.
