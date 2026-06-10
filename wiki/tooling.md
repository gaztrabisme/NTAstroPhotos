# Tooling & Workflow (Cluster F) — TOOL-AGNOSTIC

> **One-line:** A fully **free** stack (Siril + GraXpert + StarNet + GHS + Cosmic Clarity) can do **every step** of our pipeline; the **only genuine capability gap** vs a PixInsight-centric stack is **BlurXTerminator's automatic, field-variable AI deconvolution / star-shape correction**. Everything else is parity-or-close. **No recommendation here — the pick is deferred to the build session.**

_Researched 2026-06-02 (main-loop fallback). Per the user's directive this page documents options neutrally and does NOT choose. Sources at bottom._

---

## 1. The tools

### Siril — free, open-source
- **Does:** calibration, registration (Lanczos by default), stacking, background extraction, **SPCC** photometric colour calibration (plate-solved), **GHS** stretch, manual deconvolution, StarNet hook, scripting via **SSF scripts** and **Python (sirilpy/pysiril)** → reproducible pipelines.
- **Notably fast** — preprocessing in minutes vs PixInsight's hours; stacking quality ~on par (FWHM within ~3% of PixInsight using Lanczos). ([CN: stacking quality test](https://www.cloudynights.com/topic/880049-testing-stacking-quality-of-siril-vs-pixinsight-vs-astro-pixel-processor/))
- **Lacks:** BXT-class AI deconvolution (has manual decon + the free **Cosmic Clarity** covers sharpening); a single integrated environment (you hop between apps).
- **Cost:** $0.

### PixInsight — paid, one-time (~€290)
- **Does:** everything, deeply — **WBPP** (Weighted Batch PreProcessing) automation, **PixelMath**, advanced masks, MultiscaleLinearTransform, full modular/scriptable (JS) environment. Host for the RC-Astro AI plugins.
- **Strengths:** maximum control, fine detail, the all-in-one integrated workspace; reference docs for nearly everything.
- **Costs:** steep learning curve; slower; the best AI tools (below) are **separate paid plugins** on top.

### Astro Pixel Processor (APP) — paid
- **Does:** ease-of-use + advanced algorithms (Adaptive Airy Disc debayer, Local Normalization, automatic mosaics). Fast.
- **Trade:** "coarser" than PixInsight — no PixelMath-level fine control; UI can confuse. Strongest for mosaics (not our use-case). ([astrobackyard stacking software](https://astrobackyard.com/astrophotography-image-stacking-software/))

### Specialist / helper tools
| Tool | Free? | Role | Notes |
|------|-------|------|-------|
| **GraXpert** | ✅ free | Gradient/background removal + AI denoise (decon coming) | Standalone or PI plugin; GPU-friendly (our RTX 5080 helps) |
| **StarNet v2** | ✅ free | Star separation | Standalone / Siril / PI |
| **Cosmic Clarity (Seti Astro)** | ✅ free | BXT-ish AI sharpen + denoise | Closest free analog to BXT; doesn't correct star *shape* across field |
| **BlurXTerminator (BXT)** | 💲 paid | AI deconvolution + field-variable star-shape correction | **PixInsight-only**; best-in-class; the key differentiator |
| **NoiseXTerminator (NXT)** | 💲 paid | AI denoise | PI + Affinity/PS plugin |
| **StarXTerminator (SXT)** | 💲 paid | AI star separation | Fewer artifacts than StarNet |

---

## 2. Capability matrix — mapped to OUR pipeline steps

✅ strong · 🟡 partial/manual · ⬜ not native

| Pipeline step | Siril (free) | GraXpert (free) | StarNet/Cosmic Clarity (free) | PixInsight | RC-Astro (paid) |
|---|---|---|---|---|---|
| Calibrate (our biasless recipe) | ✅ | ⬜ | ⬜ | ✅ (WBPP) | ⬜ |
| Register | ✅ | ⬜ | ⬜ | ✅ | ⬜ |
| Integrate (Winsorized σ, weights) | ✅ | ⬜ | ⬜ | ✅ | ⬜ |
| Gradient removal | ✅ | ✅ | ⬜ | ✅ (DBE/ABE) | ⬜ |
| Colour calibration (SPCC) | ✅ | ⬜ | ⬜ | ✅ | ⬜ |
| **Deconvolution** | 🟡 manual | 🟡 (coming) | 🟡 Cosmic Clarity | 🟡 (host) | ✅ **BXT** |
| Denoise | 🟡 | ✅ | ✅ Cosmic Clarity | 🟡 (host) | ✅ NXT |
| Star separation | ✅ (StarNet) | ⬜ | ✅ StarNet | ✅ | ✅ SXT |
| Hα continuum-subtract blend | 🟡 (PixelMath-lite / scripts) | ⬜ | ⬜ | ✅ (PixelMath, NBRGB) | ⬜ |
| GHS stretch | ✅ | ⬜ | ⬜ | ✅ | ⬜ |

**Reading it:** the free column covers every row at least 🟡; the only ✅-vs-🟡 step where paid clearly leads is **deconvolution** (BXT). Hα blending is also slightly easier in PixInsight (full PixelMath) than Siril.

---

## 3. Two fully-worked candidate workflows

### (A) Free / open path
1. **Siril** — calibrate (biasless: flats+pedestal, matched dark for Hα; `calibration.md`), register (Lanczos), integrate (Winsorized σ, weights).
2. **Siril** — background extraction (gentle) + **SPCC**.
3. **Cosmic Clarity** (or Siril manual decon) — sharpen the super-luminance (our BXT substitute).
4. **GraXpert** — AI denoise.
5. **StarNet** — separate stars (linear).
6. **GHS** (in Siril) — stretch starless + stars separately.
7. **Siril PixelMath / scripts** — continuum-subtracted Hα blend (`narrowband.md`); finish in **GIMP/Affinity** if needed.
- **Feasibility for us: high.** The honest loss is automatic field-variable star/aberration correction; mitigated because our optics (0.5 m RC) and oversampling give clean, round stars to begin with — so we need *less* of what BXT uniquely fixes. ([AstroBin: free stack vs PI+RC-Astro](https://www.astrobin.com/forum/c/astrophotography/deep-sky-processing-techniques/deep-sky-stacker-graxpert-siril-starnet-vs-pixinsight-rc-astro-bx-nx-sx/?page=1))

### (B) PixInsight-centric path
1. **WBPP** — calibrate + register + integrate (configure for our biasless recipe).
2. **DBE** + **SPCC**.
3. **BlurXTerminator** — deconvolution (best-in-class; before denoise).
4. **NoiseXTerminator** — denoise.
5. **StarXTerminator** — separate stars (linear).
6. **GHS** — stretch starless + stars.
7. **PixelMath / NBRGBCombination** — continuum-subtracted Hα blend; LRGBCombination; finish in-app.
- **Feasibility: high; ceiling slightly higher** on sharpening/star-shape and integrated convenience. Costs license + paid plugins + a steeper curve.

### (C) Hybrid (common in practice)
Siril for fast preprocessing/stacking → PixInsight for fine post. Many imagers do exactly this. ([CN test thread](https://www.cloudynights.com/topic/880049-testing-stacking-quality-of-siril-vs-pixinsight-vs-astro-pixel-processor/))

---

## 4. Neutral trade-off summary (for the build-session decision)

| Axis | Free stack | PixInsight(+RC-Astro) |
|------|-----------|----------------------|
| **Cost** | $0 | License + paid AI plugins |
| **Capability ceiling** | High; gap only at AI decon/star-shape | Highest (BXT) |
| **Learning curve** | Moderate, multi-app | Steep, single-app |
| **Speed** | Very fast (Siril) | Slower (WBPP) |
| **Reproducibility / scripting** | Strong (SSF + Python) — fits Gary's eng workflow | Strong (JS modules) |
| **Our-specific need for BXT** | Lower than average (clean RC optics, oversampled) | — |
| **GPU leverage (RTX 5080)** | GraXpert/Cosmic Clarity benefit | NXT/BXT benefit |

Things genuinely lost on the free path: (1) automatic field-variable star/aberration correction (BXT), (2) one integrated environment, (3) some polish/convenience. None are blocking for this project.

**No recommendation is made here, by design.** The decision belongs to the build session and depends on budget appetite, how much the BXT sharpening edge matters for a marketing hero shot, and Gary's preference for scriptable/reproducible (Siril+Python) vs integrated (PixInsight).

---

## 5. Open questions / uncertainties
- **Does our project actually need BXT?** For a *marketing* hero shot, the BXT sharpening edge is "nice-to-have." A controlled test (same stack through Cosmic Clarity vs BXT) in the build phase would settle it — flag as an experiment.
- **Reproducibility weight** — Gary's an engineer; a scripted Siril+Python pipeline is re-runnable and version-controllable, which may matter more than PixInsight's ceiling for a deliverable that might be re-processed.
- **Siril Hα/PixelMath depth** — verify Siril's PixelMath can express our continuum-subtraction cleanly, or whether that step wants PixInsight/GIMP.
- **Versions move fast** — Siril 1.4+ is absorbing GraXpert decon/denoise; re-check current feature parity at build time.

---

## 6. Sources
- [Cloudy Nights — Stacking quality: Siril vs PixInsight vs APP](https://www.cloudynights.com/topic/880049-testing-stacking-quality-of-siril-vs-pixinsight-vs-astro-pixel-processor/) — stack quality near-parity; Lanczos closes Siril↔PI FWHM gap; Siril much faster; hybrid workflows.
- [AstroBackyard — Image Stacking Software comparison](https://astrobackyard.com/astrophotography-image-stacking-software/) — PixInsight WBPP/control; APP ease+mosaics; Siril free/fast; "use what you want."
- [AstroBin — DSS+GraXpert+Siril+StarNet vs PixInsight+RC-Astro](https://www.astrobin.com/forum/c/astrophotography/deep-sky-processing-techniques/deep-sky-stacker-graxpert-siril-starnet-vs-pixinsight-rc-astro-bx-nx-sx/?page=1) — what the free stack misses; BXT field-variable correction; Cosmic Clarity as free analog; Siril manual decon.
- [RC Astro — BlurXTerminator](https://www.rc-astro.com/software/bxt/) — BXT capabilities; PixInsight-only; non-stationary PSF / aberration correction.
- [Siril — Deconvolution docs](https://siril.readthedocs.io/en/stable/processing/deconvolution.html) — Siril's manual deconvolution capability.
- [scopetrader — Free astrophoto tools](https://scopetrader.com/free-astrophoto-tools-you-can-use/) — the free-stack workflow (Siril/GraXpert/StarNet/GHS); GraXpert denoise praise.
