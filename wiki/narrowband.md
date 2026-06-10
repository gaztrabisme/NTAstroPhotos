# Narrowband (Hα) Blending / HaLRGB (Cluster D) — the wow lever

> **One-line:** Build a **continuum-subtracted "pure Hα"** (stellar/continuum signal removed so only nebular emission remains), do the blend on **starless images** so stars can't go magenta (but **verify star-removal didn't eat the HII knots/core** — a real risk on a galaxy), then inject Hα into **Red** with **`max()` / weighted-add / NBRGBCombination — *not* screen** (for the pink HII knots). Folding Hα into **Luminance is discouraged for galaxies** (it desaturates broadband detail and can blow the core). Graded subtle → dramatic.
>
> _Corrections in this revision (adversarial re-check, 2026-06-02): the original "screen blend" was the wrong operator and contradicted every source cited here; Hα-into-luminance has been demoted from "bold lever" to discouraged-for-galaxies; star-removal QC and an over-subtraction warning added._

_Researched 2026-06-02 (main-loop fallback). This is the project's signature aesthetic move. Sources at bottom._

---

## 1. Theory / mechanism

**What Hα gives M51.** The Whirlpool's spiral arms are studded with **hundreds of HII regions** — clouds of hydrogen ionized by young hot O/B stars, glowing at 656.3 nm (deep red). The arm pinks sit right alongside the **blue** young-star clusters and dark dust lanes; that pink-against-blue contrast *is* the iconic M51 look. The interaction with NGC 5195 compresses gas and triggers the star formation, so the Hα traces the arms — plus a fainter patch **north of NGC 5195** and the rarely-imaged "Hα cliff." ([Wikipedia: Whirlpool](https://en.wikipedia.org/wiki/Whirlpool_Galaxy), [Science 2.0](https://www.science20.com/news_articles/m51_new_look_whirlpool_galaxy))

**Why naive "add Hα to Red" goes wrong.** Your Hα sub doesn't contain *only* nebular Hα — it also records **continuum**: stars, the galaxy's stellar disk, reflected/dust light, all of which emit at 656 nm too. Dump that whole frame into Red and you (a) shift the entire colour balance red, and (b) **bloat stars and turn them magenta** (red Hα added on top of a star that's already in R/G/B → red+blue heavy = magenta). ([CN: best way to add continuum Hα](https://www.cloudynights.com/topic/946231-what-is-the-best-way-to-add-continuum-ha-to-rgb/))

**The fix — continuum subtraction.** Isolate the *extra* Hα signal over what Red already shows, so you add only genuine nebula:

> **Under the hood:** the general form is `pureHa = Ha − k·R` (with R as the continuum estimate). The bandwidth-weighted formula (Light Vortex) `pureHa = (Ha·R_bw − R·Ha_bw)/(R_bw − Ha_bw)` is just one way to pick `k` from `R_bw≈100nm`, `Ha_bw≈3–7nm`. Stretch the result so everything is **pure black except the HII regions**; stars (pure continuum) subtract to ~zero — which is why they can't bloat or go magenta. ([Light Vortex: LRGB+Narrowband](https://www.lightvortexastronomy.com/tutorial-combining-lrgb-with-narrowband.html))

> ⚠️ **`k` is a sharp, double-edged knob, and the bandwidth ratio is only a *starting guess* (adversarial re-check).** The true scaling depends on filter transmission profiles, continuum colour, and PSF differences, so it's tuned empirically — and **`Ha_bw` is unknown for our data**, so the formula can't be trusted blind. **Too-high `k` over-subtracts:** faint HII knots and the diffuse Hα (e.g. the patch north of NGC 5195) go negative/clip to black, and PSF-mismatched stars leave dark holes. At only **75 min of Hα** those faint regions have marginal SNR to begin with — over-subtraction can erase the very signal we're after. So: start low, watch for black halos/negative pixels, and tune up.

Because of the unknown bandwidth, the **primary** method here is **Charles Hagen's synthetic-colour continuum subtraction** (NightPhotons), which derives the scale without hand-guessing it — treat the bandwidth formula as a sanity cross-check, not the main path. ([NightPhotons: Advanced Narrowband Combination](https://www.nightphotons.com/guides/advanced-narrowband-combination/); optimal-scale methods exist too, e.g. the [skewness-transition factor](https://arxiv.org/pdf/1311.3665)) Note: it needs **linear** data, and **LocalNormalization can corrupt it** — do continuum subtraction on linear, non-locally-normalized frames (see `integration.md`: also register both to the common reference and DBE both first).

**Why blend on starless images — and the galaxy-specific catch.** If you **remove the stars first** (StarXTerminator/StarNet), blend Hα into the starless galaxy, then add an unmodified star layer back at the very end, magenta stars become *structurally impossible* — the blend never touches a star.

> ⚠️ **But star removal is *not* free on a galaxy (adversarial re-check).** M51 is a star-dense field with a bright stellar **nucleus** and compact **HII knots that read as stellar** to an AI star-remover — and NightPhotons (our own primary source) warns that losing narrowband structure to star removal is *"very common with galaxy narrowband signal."* So starless is an **option, not a free default**: run star removal on *linear* data, **mask the nucleus**, then **compare starless vs with-stars and confirm the HII knots and core survived** before committing. If star removal damages the knots, use the **non-starless route as a co-equal path**: NBRGBCombination (or `max`-blend) + targeted magenta control (SCNR-on-inverted, or selective magenta desaturation). ([NightPhotons — structure loss "common with galaxy narrowband"](https://www.nightphotons.com/guides/advanced-narrowband-combination/), [RC-Astro — mask the core](https://www.rc-astro.com/starxterminator-usage-notes/), [remoteastrophotography: SCNR invert](https://remoteastrophotography.com/using-scnr-with-an-inverted-image-to-reduce-or-eliminate-magenta-stars-in-narrowband-images/))

---

## 2. Applied to OUR data ⭐

**We're well-positioned:** Hα is our **deepest channel (75 min)** vs 180 s broadband — so the HII regions have strong SNR to push. M51's arms are exactly where Hα pays off, and we have the matching Red (45 min) needed for continuum subtraction.

**Filter bandwidth unknown — flag.** The formula needs `Ha_bw`. The observatory's Hα filter width isn't in our notes (could be 3, 5, or 7 nm). **Action:** read it off the filter/FITS metadata or observatory spec in the build phase; if unknown, the Hagen synthetic method sidesteps the guess entirely. Use `R_bw≈100nm` for a standard Red.

**Go starless for the blend.** Given the wow brief and that star removal also fixes our wobbly-Hα-sub star quality, the recommended flow is: star-removal → blend on starless → recombine stars last. Ties into `post-processing.md` (StarXTerminator/StarNet).

**Hα into luminance — discouraged for galaxies (corrected).** It's tempting (our L is thin at 33 min) but the adversarial re-check is clear: Hα is a **narrow, spatially-discrete** signal, so folding it into luminance imprints HII-knot-weighted structure onto the channel that's supposed to carry **broadband** detail (dust lanes, stellar disk) — it desaturates colour, flattens non-Hα structure, and can **blow the core** (documented failure on M82, also a galaxy). The thin-L problem is better solved by the **super-luminance L+R+G+B** (see `lrgb.md`), *not* by smuggling narrowband into L. If you touch luminance with Hα at all, mask tightly to the brightest knots and keep the weight minimal. **Prefer Hα-into-Red only.** ([CN — narrowband luminance desaturates broadband objects](https://www.cloudynights.com/topic/967330-narrowband-luminance/), [why luminance misses narrowband on galaxies](https://scopetrader.com/why-luminance-frames-miss-narrowband-nebula-details/))

**Keep it M51-natural underneath.** Set an aesthetic RGB baseline where the two galaxies average to neutral (so NGC 5194 reads slightly blue/young, NGC 5195 yellow/old) — then the added Hα pink *pops* against the blue arms instead of muddying everything. ([universemap M51](https://universemap.net/whirlpool-galaxy-m51/))

---

## 3. Graded recipes (subtle → dramatic)

All assume: continuum-subtracted **pureHa** built from linear Ha+R; blending done **non-linear on the starless galaxy** (after the star-removal QC in §1 — confirm knots/core survived, else use the non-starless NBRGB path); **stars added back last via *screen* blend** (screen is the *correct* operator here — restoring a stars-included layer — which is the only place it belongs). Tune weights `w` by eye.

> **Operator note (correction):** for injecting the *continuum-subtracted* Hα into Red, use **`max(R, w·pureHa)`** or a small **weighted add `R + w·pureHa`** — **not screen**. After continuum subtraction the Hα layer is near-black, and screen lightens toward white: it would wash out/desaturate and amplify any residual background pedestal. NBRGBCombination is the packaged equivalent. (Reserve `screen` for the final star-layer restoration.)

### Recipe 1 — Subtle / natural ("it's there but tasteful")
- Inject **pureHa into Red only** via `max`, low weight: `R' = max(R, w·pureHa)` (or `R + w·pureHa`), `w ≈ 0.3–0.5`.
- Result: pink HII knots appear along the arms, overall colour stays believable. Good default for a "credible but striking" hero shot.

### Recipe 2 — Bold ("the arms light up")
- Hα into Red harder via `max`/weighted-add: `R' = max(R, w·pureHa)` at `w ≈ 0.6–0.8`. Use NBRGBCombination if you want photometric control of the scale (keep the galaxy scale **low, ~1.2**, not nebula-level ~4).
- **Keep it in colour, not luminance.** If you want extra arm contrast, prefer pushing the *Red/saturation*, not folding Hα into L (discouraged for galaxies — §2). At most a **light, knot-masked** touch: `L' = L + wL·(pureHa − bg)`, `wL ≲ 0.15`, tightly masked to the brightest knots, and back off if the core brightens or colour flattens.
- Boost saturation on the pinks (masked) so the HII regions read clearly.

### Recipe 3 — Dramatic ("marketing money shot") — ⚠️ validate before shipping
- Strong Hα-into-Red (`w ≈ 0.8–1.0`, `max`/weighted-add). **Resist the heavy luminance fold** the first draft called for here (`wL ≈ 0.4–0.6` is exactly the move that desaturates broadband detail and blows the core on a galaxy) — if used at all, keep it minimal and knot-masked.
- Optional: a touch of Hα into Blue suppressed to keep the knots **pink/magenta-red** rather than pure red (taste-dependent — verify it doesn't look cartoonish).
- Heavy masked saturation on HII regions; ensure dust lanes stay dark for contrast.
- **Guardrail (hardened by the re-check):** the failure mode for a *marketing* shot isn't subtlety — it's an over-cooked result a technical audience instantly reads as fake (uniform neon-pink arms, lost dust-lane contrast, flattened disk). **Treat Recipe 3 as an internal comparison candidate, not an automatic deliverable: validate it side-by-side against a real M51 reference (`m51-references.md`) before it ships.** Back off `w` the moment the galaxy stops looking like a galaxy.

**Order relative to stretch & stars:** continuum-subtract (linear) → stretch galaxy & pureHa separately (Ha background → near-black) → remove stars → blend on starless → finish (denoise/sharpen) → **add stars back last**.

---

## 4. Open questions / uncertainties
- **Hα filter bandwidth** — needed for the bandwidth formula; find it or use Hagen's synthetic method. (Build-phase action.)
- **How hard to push** — Recipes 2–3 weights are taste calls; produce all three and pick. The brief says favour punch, but M51's pink-vs-blue contrast is strongest when dust lanes stay dark — don't flood.
- **Hα into Blue?** — pushes knots toward magenta; community-divisive. Try, but it's the first thing to cut if it looks fake.
- **LocalNormalization off for continuum subtraction** — must remember; it can destroy the subtraction. (Conflicts slightly with `integration.md`'s LocalNormalization recommendation — resolve by keeping a non-LN'd linear Ha+R pair specifically for the continuum step.)
- **Faint Hα north of NGC 5195 / the "Hα cliff"** — our 75 min may catch the bright knots but probably not these faint extensions; manage expectations (see `m51-references.md`).

---

## 5. Sources
- [NightPhotons — Advanced Narrowband Combination (Charles Hagen)](https://www.nightphotons.com/guides/advanced-narrowband-combination/) — the recommended controllable continuum-subtraction (synthetic-colour) method; needs linear data; LocalNormalization warning.
- [Light Vortex Astronomy — Combining LRGB with Narrowband](https://www.lightvortexastronomy.com/tutorial-combining-lrgb-with-narrowband.html) — the bandwidth PixelMath formula `(Ha·Rbw − R·Habw)/(Rbw − Habw)`; stretch-to-black; screen into L and R.
- [Cloudy Nights — best way to add continuum Hα to RGB](https://www.cloudynights.com/topic/946231-what-is-the-best-way-to-add-continuum-ha-to-rgb/) — why raw Hα contaminates colour/stars; subtraction vs simple add; 50/50 and sum-into-red shortcuts.
- [AstroBin — Methods of incorporating Hα into RGB or Luminance](https://ssr.app.astrobin.com/forum/topic/78610/methods-of-incorporating-ha-into-rgb-or-luminance) — screen-blend-into-L-and-R workflow; Ha background near-black.
- [remoteastrophotography — SCNR on inverted image for magenta stars](https://remoteastrophotography.com/using-scnr-with-an-inverted-image-to-reduce-or-eliminate-magenta-stars-in-narrowband-images/) — magenta = opposite of green; fallback star-colour fix.
- [Wikipedia — Whirlpool Galaxy](https://en.wikipedia.org/wiki/Whirlpool_Galaxy) — HII regions in inner arms; pink-vs-blue-vs-dust structure; NGC 5195 interaction driving star formation.
- [Science 2.0 — A New Look in the Whirlpool](https://www.science20.com/news_articles/m51_new_look_whirlpool_galaxy) — Hα extends beyond arms; faint emission north of NGC 5195.
- [arXiv astro-ph/0006026 — HII photometry of M51](https://arxiv.org/pdf/astro-ph/0006026) — scientific catalogue of M51 HII regions (context for where the knots are).
- [astrodoc.ca — Ron Brecher's M51 workflow](https://astrodoc.ca/m51/) — real M51 precedent: ContinuumSubtraction → NBRGBCombination on starless, low galaxy scale (~1.2). *(Added in adversarial re-check.)*
- [RC-Astro — StarXTerminator usage notes](https://www.rc-astro.com/starxterminator-usage-notes/) — star removal can clip bright cores; mask the nucleus. *(Re-check.)*
- [Cloudy Nights — Narrowband luminance](https://www.cloudynights.com/topic/967330-narrowband-luminance/) · [ScopeTrader — luminance misses narrowband on galaxies](https://scopetrader.com/why-luminance-frames-miss-narrowband-nebula-details/) — why Hα-into-L desaturates/corrupts broadband galaxy detail. *(Re-check.)*
- [arXiv 1311.3665 — skewness-transition scaling factor](https://arxiv.org/pdf/1311.3665) — optimal continuum-subtraction scale `μ` is an empirically-determined nuisance parameter, not a clean bandwidth ratio. *(Re-check.)*
