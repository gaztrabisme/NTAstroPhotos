# NTAstroPhotos — M51 Marketing Pipeline

A config-driven astrophotography pipeline that turns raw LRGB + Hα telescope frames
from the **Nha Trang Observatory** (0.5 m Ritchey–Chrétien, f/8) into a marketing-grade
hero image of **M51, the Whirlpool Galaxy**.

![M51 — Whirlpool Galaxy](docs/m51_hero.png)

*HaLRGB composite — NGC 5194 + 5195. 3.5 h total integration (Lum/R/G/B 180 s, Hα 300 s),
2× binned, sigma-clipped. Hα blended into luminance + red so the spiral-arm HII knots glow.*

## What this is

Owned, readable, reproducible Python — **numpy / scipy / astropy only**, no PixInsight,
no Siril. Every processing knob lives in [`m51pipeline/config.toml`](m51pipeline/config.toml);
a tuning change is a one-line diff, not a GUI session. Built so the observatory can rerun
it on future captures without owning a commercial license.

The brief is **visual wow, not photometry** — where a choice trades scientific fidelity
for impact, it takes the punchy option and logs it (see [`AGENTS.md`](AGENTS.md) and
[`wiki/decisions.md`](wiki/decisions.md)).

## Layout

| Path | What |
|---|---|
| `m51pipeline/__main__.py` | Half-1 orchestrator: calibrate → register → integrate → masters |
| `m51pipeline/stages/` | One module per image op (calibrate, gradient, hablend, stretch, finish, …) |
| `m51pipeline/tune/render.py` | Half-2 aesthetic render (Phase A linear foundation → Phase B hero) |
| `m51pipeline/tune/pairwise.py` | Contact-sheet A/B tuning harness |
| `m51pipeline/verify/` | Invariants + acceptance checks |
| `m51pipeline/ai/` | Phase D — **optional** GPU AI tail (denoise/decon/star-removal), spike-gated |
| `wiki/` | Project decisions, calibration/integration/post-processing notes, references |

Raw `Data/` (read-only) and all generated `output/` are gitignored — regenerable from code.

## Run

```bash
# Half 1 — calibration → integration → per-channel masters
python -m m51pipeline --config m51pipeline/config.toml

# Half 2 — aesthetic render to the hero
python -m m51pipeline.tune.render --config m51pipeline/config.toml --phase ab
```

## Phase D — optional AI tail

A toggle-off comparison layer on an RTX 5080 box, **A/B-compared against the owned output
and never a runtime dependency** (gated behind `[half2.ai] enabled=false`). The owned
16-bit TIFF stays the archival master; AI output is a labelled candidate. Spike findings
(what runs on GPU vs CPU, versions, timings) are recorded in
[`m51pipeline/ai/SPIKE.md`](m51pipeline/ai/SPIKE.md).
