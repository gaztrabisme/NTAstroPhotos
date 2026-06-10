# Wiki Index — NT AstroPhotos (M51 Marketing Imagery)

Persistent knowledge base for the Nha Trang Observatory M51 project. Read this first.
See `../AGENTS.md` for the raw dataset survey (instrument, inventory, calibration gaps).

## Meta
- [log.md](log.md) — Chronological session record
- [decisions.md](decisions.md) — Key decisions + rationale (incl. rejected approaches)
- [active-work.md](active-work.md) — Current workstream + next steps
- [sources.md](sources.md) — Master bibliography (papers, guides, threads)
- [data-verification.md](data-verification.md) — **Build-phase ground truth** — empirical checks on the raw `Data/` (pedestal=504, NOT dithered, inventory/temps confirmed)

## Research Foundation (Phase: Literature, 2026-06-02)
One page per research cluster. Each is a cited, verified synthesis tied to *our* data.

- [calibration.md](calibration.md) — **(A)** Darks/flats/bias theory; resolving our 300s-dark / no-bias gaps
- [integration.md](integration.md) — **(B)** Registration, rejection algos, quality-weighting, cull-vs-stack
- [lrgb.md](lrgb.md) — **(C)** LRGB compositing, luminance recombination, colour calibration
- [narrowband.md](narrowband.md) — **(D)** HaLRGB blending recipes — the "wow" lever
- [post-processing.md](post-processing.md) — **(E)** Gradient removal, star separation, deconv, denoise, stretch
- [tooling.md](tooling.md) — **(F)** Siril vs PixInsight vs APP (tool-agnostic; choice deferred to build)
- [m51-references.md](m51-references.md) — **(G)** What a hero M51 looks like; target-specific notes

_Status: **Half 1 BUILT + verified** (2026-06-03) — owned config-driven Python pipeline (`m51pipeline/`, numpy+scipy+astropy) produces co-registered linear masters + super-L; all synthetic invariants + real-data acceptance gates pass. Key build finding: inter-filter pointing offsets up to ~322px → global-reference registration + non-wrapping shift. See [decisions.md](decisions.md) + [active-work.md](active-work.md). Half 2 (aesthetic, pairwise-tuned) is the next plan._
_Research foundation: **complete + verified + data-gates closed** (2026-06-02). Seven pages researched in the main loop (gateway was 529-down); **adversarially re-checked A/B/D** (found & fixed 3 real errors); then **verified the two calibration gates against the raw `Data/`** — pedestal **≈504 ADU** (uniform), **NOT dithered** (→ CosmeticCorrection load-bearing), inventory/temps confirmed. C/E/F/G physics-solid/low-stakes, not re-run. 60+ cited sources. See [decisions.md](decisions.md) for the integrated recipe + **confidence ledger**, and [data-verification.md](data-verification.md) for ground truth. Next: build phase (only Hα bandwidth + seeing remain, both build-resolvable)._
