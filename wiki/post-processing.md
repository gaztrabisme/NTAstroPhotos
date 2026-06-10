# Post-Processing Pipeline (Cluster E)

> **One-line:** Do the heavy lifting **while linear** (gradient removal → deconvolution → denoise, in that order), **separate stars early and add them back last**, and stretch with **GHS** (Generalized Hyperbolic Stretch) so M51's bright core is protected while the faint tidal structure lifts and star colour survives.

_Researched 2026-06-02 (main-loop fallback). Tool choice (free vs paid equivalents) is deferred to `tooling.md`; this page is the ordered logic. Sources at bottom._

---

## 1. Theory / mechanism — and why order is everything

**The master rule: linear before nonlinear.** A stacked sub is *linear* — pixel value ∝ photons. Stretching is the nonlinear step that brightens faint signal so the eye can see it, but it also **exaggerates noise and breaks the mathematical relationships** several tools depend on. So all the physics-based operations happen *first*, while the data is still honest. ([opticalmechanics](https://www.opticalmechanics.com/mastering-deep-sky-astrophotography-processing/))

**Why each step sits where it does:**

- **Gradient removal first** (DBE/ABE or **GraXpert**). Light-pollution/sky gradients are a smooth additive background; remove them before anything keys off the background level. Faint extended structure (our tidal tails) only survives if the gradient model doesn't eat it — so model gently. ([astrobackyard workflow](https://astrobackyard.com/astrophotography-processing-workflow/))
- **Colour calibration** (SPCC) on the RGB while linear — see `lrgb.md`.
- **Deconvolution while linear** (classic Richardson-Lucy needs a PSF + star mask and is prone to ringing; **BlurXTerminator** is the AI PSF-aware version). It *must* be linear: after stretching, the PSF relationships are gone. ([chaoticnebula deconvolution](https://chaoticnebula.com/pixinsight-deconvolution/))
  - **Critical: deconvolution BEFORE denoising.** BXT "does not like de-noised data" — denoise first and you cripple the sharpening. This is the single most-cited ordering rule. ([Stargazers Lounge: process order](https://stargazerslounge.com/topic/404784-process-ordering-for-blur-xterminator-noise-xterminator-and-spcc/))
- **Denoise after decon** (**NoiseXTerminator** / GraXpert denoise / classic TGV+MLT). A little linear denoise to "knock the fizz off," the rest after stretch. ([AstroBin NXT/GraXpert](https://www.astrobin.com/forum/c/equipment-forums/pleiades-astrophoto-pixinsight/seeking-noisexterminator-and-graxpert-denoise-preferences-and-recommendations-in-pixinsight/))
- **Star separation early, while linear** (**StarNet v2** / **StarXTerminator**). Splitting into *starless* + *stars* lets you stretch and process the galaxy hard without bloating stars — and is what makes our Hα blend magenta-proof (`narrowband.md`). Add the star layer back **last**, via screen blend. If you deconvolve a starless image, **generate the PSF before removing stars.** ([astronomy.com: AI star removal](https://www.astronomy.com/observing/how-to-remove-stars-from-images-with-ai-tools/))

**The stretch — why GHS over plain HistogramTransformation.** A histogram stretch pivots the whole midtone up, which **blows out bright cores and desaturates bright stars**. **GHS** lets you place contrast precisely: set the **symmetry point (SP)** near "where background gives way to signal," and the curve lifts faint structure while *flattening* the high end — protecting M51's bright core and keeping star colour. Use **RGB mode, not Colour mode** (Colour mode clips and isn't invertible). ([Siril GHS tutorial](https://siril.org/tutorials/ghs/), [PixInsight GHS docs](https://www.ghsastro.co.uk/doc/tools/GeneralizedHyperbolicStretch/GeneralizedHyperbolicStretch.html))

---

## 2. Applied to OUR data ⭐

M51's processing tension is exactly the one GHS solves: a **very bright core**, **mid-bright spiral arms**, and **faint outer tidal structure** — a huge dynamic range in one frame. Plus we want the **Hα knots** to pop (`narrowband.md`) and we're working a **thin luminance** that we've already deepened into a super-L (`lrgb.md`).

- **Deconvolution earns its keep here.** We're *oversampled* (0.388″/px, `integration.md`) → there's genuine detail headroom for BXT/decon to recover sharpness in the arms and dust lanes. Apply to the **super-luminance**, linear, before denoise.
- **Gradient removal must be gentle** — the faint tidal bridge/tails are low-surface-brightness and a too-aggressive background model will subtract them as "gradient." Prefer GraXpert with high smoothness / few sample points away from the galaxy, or hand-placed DBE samples avoiding the tidal stream.
- **Go starless** (decided in `narrowband.md`): separate stars from the super-L and from the RGB while linear; do all galaxy work + Hα blend on the starless; recombine a lightly-reduced star layer at the very end.
- **Stretch with GHS**, SP just above our background (recall background floor ≈ 480–500 ADU pre-stretch), HP/shadow protections to flatten the core. Stretch starless and stars **separately**.
- **Star reduction** modest — our stars are points (good optics), so reduce only to keep them from competing with the galaxy, not to erase them.
- **Watch our small-N noise** (esp. Blue, 9 subs): the post-stretch denoise pass matters more for us than for a deep dataset; lean on NXT/GraXpert-denoise but protect the HII knots and arm detail with masks.

---

## 3. Recommended ordered pipeline

**Linear stage (per super-L and RGB):**
1. **Crop** edge/stacking artifacts (improves auto-stretch + gradient fit).
2. **Gradient removal** (GraXpert / DBE) — gentle, protect tidal structure.
3. **SPCC** colour calibration (RGB only; spiral-galaxy white ref).
4. **Generate PSF** (if using classic decon / for record), then **deconvolution** (BlurXTerminator or RL+star-mask) on the **super-L** — *before* any denoise.
5. **Light linear denoise** (NXT / TGV) — just enough.
6. **Star separation** (StarXTerminator/StarNet) on super-L and RGB → keep `starless` + `stars` layers.

**Stretch (linear → nonlinear):**
7. **GHS** on `starless` super-L and `starless` RGB separately (RGB mode; SP near background; protect highlights). Stretch the `stars` layer separately and gently.

**Nonlinear stage (on starless):**
8. **LRGB combine** super-L into RGB (`lrgb.md`): chrominance NR, lightness mask, manage saturation.
9. **Hα blend** (`narrowband.md`): continuum-subtracted pureHa screened into Red (+ Luminance), graded recipe.
10. **Post-stretch denoise + local contrast** (LocalHistogramEqualization / HDRMT on the core), masked to protect knots and arms.
11. **Saturation** recovery (masked) — make the pink HII regions and blue clusters sing.

**Finish:**
12. **Star reduction** (modest) on the `stars` layer.
13. **Recombine stars** (screen blend) — last.
14. Final crop/framing of the NGC 5194+5195 pair; export (16-bit TIFF master + 8-bit sRGB for web).

---

## 4. Open questions / uncertainties
- **Decon vs linear-denoise order is mildly debated** — consensus is decon-first, but BXT is noise-sensitive; if decon amplifies noise badly on our small-N data, try a *whisper* of denoise before it and compare. ([Stargazers Lounge](https://stargazerslounge.com/topic/404784-process-ordering-for-blur-xterminator-noise-xterminator-and-spcc/))
- **StarNet vs StarXTerminator** — StarXT generally leaves fewer artifacts; StarNet is free. Quality vs cost call → `tooling.md`.
- **How hard to deconvolve** — oversampling helps, but our wobbly Hα subs raised that channel's FWHM; don't over-sharpen the Hα-derived structure.
- **GHS + AI star removal interaction** — AI removers struggle with GHS-stretched bright stars; that's *why* we remove stars while linear (before GHS). If ever removing after a stretch, keep GHS local-intensity `b=0`.
- **Free-tool parity** — Siril has GHS + background extraction + StarNet hooks, but no BXT-class decon; impact on our result assessed in `tooling.md`.

---

## 5. Sources
- [opticalmechanics — Mastering Deep-Sky Processing](https://www.opticalmechanics.com/mastering-deep-sky-astrophotography-processing/) — the linear→nonlinear principle; what belongs in each stage.
- [astrobackyard — Processing Workflow](https://astrobackyard.com/astrophotography-processing-workflow/) — canonical step order; gradient removal early.
- [chaoticnebula — PixInsight Deconvolution](https://chaoticnebula.com/pixinsight-deconvolution/) — decon must be linear; PSF modelling; ringing control.
- [Stargazers Lounge — Process ordering for BXT/NXT/SPCC](https://stargazerslounge.com/topic/404784-process-ordering-for-blur-xterminator-noise-xterminator-and-spcc/) — the BXT-before-NXT rule; decon before denoise.
- [AstroBin — NoiseXTerminator & GraXpert preferences](https://www.astrobin.com/forum/c/equipment-forums/pleiades-astrophoto-pixinsight/seeking-noisexterminator-and-graxpert-denoise-preferences-and-recommendations-in-pixinsight/) — what GraXpert/NXT do; linear vs nonlinear denoise.
- [astronomy.com — AI star removal (StarNet/StarXTerminator)](https://www.astronomy.com/observing/how-to-remove-stars-from-images-with-ai-tools/) — star separation rationale; remove early, add back last.
- [Siril — GHS Transformations tutorial](https://siril.org/tutorials/ghs/) — GHS mechanism; symmetry point; contrast placement; star-removal interaction.
- [PixInsight — GeneralizedHyperbolicStretch docs](https://www.ghsastro.co.uk/doc/tools/GeneralizedHyperbolicStretch/GeneralizedHyperbolicStretch.html) — RGB vs Colour mode (colour clipping); protecting bright cores & star colour; inverse-GHS saturation trick.
