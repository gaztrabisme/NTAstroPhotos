# Master Bibliography

Curated from the 7 cluster pages (57 unique URLs total). Each cluster page carries its
own full inline citations; this is the authoritative cross-cutting list by theme.

## Official tool documentation (highest authority)
- [PixInsight — Master Calibration Frames](https://www.pixinsight.com/tutorials/master-frames/) — calibration; matched-dark/bias logic.
- [PixInsight — SPCC documentation](https://pixinsight.com/doc/docs/SPCC/SPCC.html) — spectrophotometric colour calibration; spiral-galaxy white reference.
- [PixInsight — GeneralizedHyperbolicStretch docs](https://www.ghsastro.co.uk/doc/tools/GeneralizedHyperbolicStretch/GeneralizedHyperbolicStretch.html) — GHS; RGB-vs-Colour mode; core/star-colour protection.
- [Siril — GHS Transformations tutorial](https://siril.org/tutorials/ghs/) — GHS mechanism; symmetry point; star-removal interaction.
- [Siril — Deconvolution docs](https://siril.readthedocs.io/en/stable/processing/deconvolution.html) — Siril manual decon.
- [RC Astro — BlurXTerminator](https://www.rc-astro.com/software/bxt/) — AI field-variable deconvolution; PixInsight-only.
- [Bernd Landmann — Guide to PixInsight ImageCalibration (PDF)](https://sh-cosmiccanvas.s3.us-west-2.amazonaws.com/Resources/20200902_GuideToPIsImageCalibration.pdf) — dark-optimization math; why scaling needs bias.

## Papers / primary
- [arXiv astro-ph/9808087 — Drizzle (Fruchter & Hook)](https://arxiv.org/pdf/astro-ph/9808087) — drizzle reconstructs *undersampled* images.
- [arXiv astro-ph/0006026 — HII photometry of M51](https://arxiv.org/pdf/astro-ph/0006026) — catalogue of M51 HII regions.
- [AAVSO — Bias frames and CMOS](https://www.aavso.org/bias-frames-and-cmos-cameras-scaled-and-unscaled-darks) — bias required only for scaled darks.

## Authoritative community guides
- [NightPhotons — Advanced Narrowband Combination (Charles Hagen)](https://www.nightphotons.com/guides/advanced-narrowband-combination/) — continuum-subtraction (synthetic-colour) method.
- [Light Vortex Astronomy — Combining LRGB with Narrowband](https://www.lightvortexastronomy.com/tutorial-combining-lrgb-with-narrowband.html) — bandwidth PixelMath formula; screen-blend.
- [Light Vortex Astronomy — Combining RGB + Luminance](https://www.lightvortexastronomy.com/tutorial-combining-monochrome-r-g-and-b-images-into-a-colour-rgb-image-and-applying-luminance.html) — LRGBCombination mechanics.
- [chaoticnebula — Cosmetic Correction](https://chaoticnebula.com/cosmetic-correction/) · [Image Integration](https://chaoticnebula.com/pixinsight-image-integration/) · [Deconvolution](https://chaoticnebula.com/pixinsight-deconvolution/) · [SPCC](https://chaoticnebula.com/color-balancing-with-pixinsight-spectrophotometric-color-calibration/) — hot-pixel maps; Winsorized rejection; linear decon; colour.
- [astrojolo — CMOS calibration challenge](https://astrojolo.com/gears/cmos-calibration-challenge/) — biasless workflow; flat-darks; pedestal-before-division.
- [opticalmechanics — Mastering Deep-Sky Processing](https://www.opticalmechanics.com/mastering-deep-sky-astrophotography-processing/) · [Flats/Darks/Bias](https://www.opticalmechanics.com/mastering-flats-darks-and-bias-for-clean-deep-sky-images/) — linear→nonlinear; synthetic pedestal.
- [astrobackyard — Processing Workflow](https://astrobackyard.com/astrophotography-processing-workflow/) · [Stacking Software](https://astrobackyard.com/astrophotography-image-stacking-software/) · [M51](https://astrobackyard.com/m51-whirlpool-galaxy/) — step order; tool comparison; target.
- [Keen Astro — SubframeSelector weighting](https://keenastro.com/knowledge-base/subframe-selector-analysing-and-weighting-your-data/) — cull trash, weight the rest.
- [Stargazers Lounge — BXT/NXT/SPCC ordering](https://stargazerslounge.com/topic/404784-process-ordering-for-blur-xterminator-noise-xterminator-and-spcc/) — decon before denoise.

## Key forum threads / discussions
- [Cloudy Nights — No darks needed with IMX571?](https://www.cloudynights.com/topic/809056-is-it-true-there-is-no-need-for-darks-with-an-asi2600mm-camera-imx571-chip/) — IMX571 dark-current practice.
- [Cloudy Nights — Dark Scaling with IMX455/IMX571](https://www.cloudynights.com/topic/801195-dark-scaling-with-latest-cmos-imx455imx571/) — why scaling fails on CMOS.
- [Cloudy Nights — Stacking quality Siril vs PI vs APP](https://www.cloudynights.com/topic/880049-testing-stacking-quality-of-siril-vs-pixinsight-vs-astro-pixel-processor/) — near-parity; Lanczos; speed.
- [Cloudy Nights — best way to add continuum Hα to RGB](https://www.cloudynights.com/topic/946231-what-is-the-best-way-to-add-continuum-ha-to-rgb/) — why raw Hα contaminates.
- [Cloudy Nights — M51, 11 months in](https://www.cloudynights.com/topic/963592-m51-11-months-into-astrophotography/) — 2 h vs 13 h; reference recipe.
- [AstroBin — free stack vs PixInsight+RC-Astro](https://www.astrobin.com/forum/c/astrophotography/deep-sky-processing-techniques/deep-sky-stacker-graxpert-siril-starnet-vs-pixinsight-rc-astro-bx-nx-sx/?page=1) — what the free path misses.

## Reference imagery (M51 "what good looks like")
- [galactic-hunter — M51 531-Hour (Deep Sky Collective)](https://www.galactic-hunter.com/post/m51-the-whirlpool-galaxy) — full faint extent + Hα cliffs at extreme integration.
- [Steeve Body — M51 & Hydrogen cliffs](https://steevebody.com/portfolio/m51/) · [Astrocat — tidal stream + IFN](https://astrocat.info/the-whirlpool-galaxy-m51-a-tidal-stream-and-ifn/) · [Urban Astrophotography — 15 h M51](https://urbanastrophotography.com/the-whirlpool-galaxy-2/) — surface-brightness ladder references.
- [Wikipedia — Whirlpool Galaxy](https://en.wikipedia.org/wiki/Whirlpool_Galaxy) — structure & interaction.

_Hardware spec sources (ZWO/Astronomics) are marketing-flavoured; corroborated by user reports where cited. See per-page Sources sections for the complete 57-URL list._
