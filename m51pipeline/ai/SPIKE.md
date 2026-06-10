# Phase D Spike — what actually runs on the box (2026-06-03)

Goal of the spike (plan Step 0): build the dedicated AI env and **prove each op runs** on the
Nha Trang GPU box against one real frame, recording GPU-vs-CPU, versions, and timings — before
wiring anything into the render path. Spike-first because the box is bleeding-edge (RTX 5080 /
SM120 / CUDA 13) and the tools could have broken on it. Result: **all three ops run**, with one
big honest surprise — *none of them use the GPU*.

## The box

| | |
|---|---|
| Host | `bppc@192.168.2.42` (LAN; Tailscale `100.106.185.34`) |
| GPU | NVIDIA RTX 5080 16 GB, **CUDA 13.1**, SM120 (compute 12.0) |
| Docker | 29.x, `bppc` in docker group (no sudo) |

## Headline finding: nothing runs on the GPU (and that's fine)

All three tools share **onnxruntime** as their inference backend. onnxruntime's CUDA execution
provider needs **CUDA 12 / cuDNN 9**; the box is **CUDA 13**, so the CUDA EP fails to load:

```
Failed to load library libonnxruntime_providers_cuda.so: libcublasLt.so.12: cannot open shared object file
Failed to create CUDAExecutionProvider. Require cuDNN 9.* and CUDA 12.*
Used inference providers: ['CPUExecutionProvider']
```

Every op falls back to the **CPU execution provider**. For our frame sizes (super-L 940×1409,
hero 1234×853) CPU is fast enough (see timings), so we did **not** chase a CUDA-12 sidecar.

**Consequence for the deliverable:** the "dedicated env" does NOT need a CUDA base image. We
dropped the 20 GB `nvcr.io/nvidia/pytorch:26.01-py3` spike base for a **lean `python:3.11-slim`
CPU image, 1.75 GB** (`m51pipeline/ai/Dockerfile`). It hauls in nothing the code never touches.

## The three ops

Input linear frame: `lin_superL.fits` (940×1409, raw ADU, range ≈ [−17, 1422], mean 2.36).
Input stretched frame: `m51_hero.png` (1234×853, the shipped Phase-B hero sRGB).

| Op | Tool | Domain | Cmd | Wall time | Output verified |
|---|---|---|---|---|---|
| **decon** | GraXpert `deconv-obj` | linear FITS | `run.py --op decon` | ~4 s (+~2.5 min first-run model dl) | finite, 940×1409, mean\|Δ\|=4.54 vs input ✓ |
| **denoise** | GraXpert `denoising` | linear FITS | `run.py --op denoise` | ~40 s wall (CPU, 32 cores) | finite, 940×1409, mean\|Δ\|=4.54 vs input ✓ |
| **starless** | StarNet2 2.5.1 ORT | stretched PNG/TIFF | `run.py --op starless` | **3.7 s** wall (2493% CPU) | starless + mask written ✓ |

Output-stat validation: `m51pipeline/ai/validate.py` (run in-container, astropy) — confirms each
op is finite, same-shape, and genuinely changed vs the input.

### Two behaviours the wiring must respect

1. **GraXpert rescales to [0,1].** Input super-L is raw ADU [−17, 1422]; both decon and denoise
   outputs come back normalized to [0,1]. `phase_b`'s consumption of `lin_superL_ai.fits` must
   handle (or re-scale) this — the AI super-L is NOT in the same units as the owned one.
2. **GraXpert `-output` is a stem** — it appends `.fits`. `run.py` renames to the exact `--out`.

### Star-removal QC (mandatory, per wiki "eats HII knots")

StarNet2 on the hero: **spiral arms and the red HII knots survive**, point-source stars cleanly
removed. BUT the star-mask also grabbed **diffuse galaxy-core / bright-structure** from both
NGC 5194 and 5195 (visible as blobs in `output/half2/ai/m51_starmask.png`) — the documented
"pulls galaxy signal into the star layer" failure. Also, removing stars **exposes background
noise** that the star field had visually masked. → **Keep star-removal default-off, A/B-only,
NEVER in the stretch path** (matches `narrowband.md`).

## The env (reproducible)

- `m51pipeline/ai/Dockerfile` — `python:3.11-slim` + GraXpert (pip) + vendored StarNet2 (SHA-pinned).
- `m51pipeline/ai/run.py` — single dispatch: `--op {decon,denoise,starless} --in X --out Y [--mask M]`.
- Build (on box): `docker build -t m51-ai:cpu-2.5.1 m51pipeline/ai`

### Pinned versions (captured from the working build)

| Component | Version / digest |
|---|---|
| Image tag | `m51-ai:cpu-2.5.1` (id `30a9cae867cc`, 1.75 GB) |
| Base | `python:3.11-slim` |
| graxpert | `3.2.0a2` (PyPI only ships 3.2.0a* — there is no stable 3.x) |
| onnxruntime | `1.26.0` (CPU) |
| astropy | `7.2.0` · numpy `2.2.6` · scipy `1.17.1` |
| StarNet2 | `starnet2_linux_2.5.1-0205_ORT_x64_cli` · SHA-256 `9330a1b1…e7ccd` (released 2026-05-30) |

### Run pattern (note: box shell is zsh — don't word-split a `$CMD` var)

```bash
cd ~/projects/USAC/m51-ai
docker run --rm -v $PWD/io:/work \
  -v $PWD/cache/GraXpert:/root/.local/share/GraXpert \
  m51-ai:cpu-2.5.1 --op decon --in lin_superL.fits --out img_decon.fits
```

Mount `cache/GraXpert` so the ~first-run model download (deconv ~2.5 min, denoise model too) is
paid **once**, not per run. StarNet2 needs no cache (weights are vendored in the image).

## Verdict → proceed to wiring

All three ops proven. Safe floor = GraXpert denoise; high-value = GraXpert decon on linear
super-L (wiki-correct seam); star-removal = QC-gated A/B candidate only. CPU-only is acceptable
at our frame size. Next: `stages/ai_tail.py` (owned rsync+ssh+docker orchestration, graceful
skip), then wire decon→denoise into `render.py` behind `[half2.ai] enabled`.

---

# Spike 2 — Cosmic Clarity denoise on the GPU (2026-06-08)

Follow-up spike: GraXpert denoise is the CPU-onnxruntime floor; we wanted a **stronger** denoiser
that **actually uses the RTX 5080**. Cosmic Clarity (SetiAstro) is **pure PyTorch** — device pick
is plain `torch.cuda.is_available()`, no onnxruntime CUDA-EP — so a torch build with sm_120 kernels
engages the card. **Result: it works, on GPU, in ~1 s.** This is the only tool in Phase D that
runs on the 5080 rather than CPU-fallback.

## Headline: backend=cuda, sm_120, 1 second

```
Loaded mono model → backend=cuda
Using PyTorch models.
Identified 32bit floating point FITS image.
Saved 32-bit floating point denoised image to: /src/output/lin_superL_denoised.fits
wall_seconds=1
```

| | |
|---|---|
| Base image | `nvcr.io/nvidia/pytorch:26.01-py3` (NGC, ~30 GB; already on box) |
| torch | `2.10.0a0+a36e1d39eb.nv26.01` · `cuda_avail=True` · `get_device_capability=(12,0)` = **sm_120** |
| Tool | Cosmic Clarity **Denoise V6.6 / AI3.6** (`setiastrocosmicclarity_denoise.py`, model `deep_denoise_cnn_AI3_6.pth` 35 MB) |
| Cmd | `--denoise_strength 0.8 --denoise_mode luminance` (GPU on by default) |
| Wall | **~1 s** for the 940×1409 super-L (48 chunks, all on CUDA) |
| Output | finite ✓, same shape 940×1409 ✓, not identical ✓ |
| HF noise (3×3 high-pass std, bg corner) | **3.20 → 0.64 (5× drop)** — real, strong denoise |

## ⚠️ Caveat the wiring must respect — Cosmic Clarity is NOT unit-preserving

Like GraXpert's [0,1] rescale, CC applies an **internal nonlinear normalization** (autostretch in,
unstretch out) and does **not** return the input's linear ADU scale:

```
in   min/med/max = -17.33 / 1.236 / 1422.2
out  min/med/max =  -3.31 / 1.044 /  285.2     # peaks compressed ~5×, floor lifted
mean_abs_change  =  3.53
```

Star cores get crushed (max 1422→285). On **linear** super-L this is aggressive — CC is really
built to run on **stretched** data. Two options for wiring, to settle at the A/B stage:
  (a) feed CC the linear super-L and accept/repair the highlight compression, or
  (b) move the CC denoise seam to **post-stretch luminance** (CC's native domain) — but that
      violates the wiki "denoise on linear before stretch" ordering, so it'd be a deliberate,
      logged aesthetic exception, A/B'd against the GraXpert-on-linear path.
Decision deferred to wiring + A/B; **spike's job (prove GPU execution + valid output) is done.**

## Reproduce (spike dir: `bppc:~/projects/USAC/m51-cc/src`)

```bash
docker run --rm --gpus all --ipc=host --ulimit memlock=-1 --ulimit stack=67108864 \
  -e PYTHONPATH=/src -v ~/projects/USAC/m51-cc/src:/src \
  nvcr.io/nvidia/pytorch:26.01-py3 bash /src/run.sh
```

Three gotchas hit & fixed in the spike (all in `src/`):
1. **Weights 504 on the `Linux` release tag** (GitHub CDN). The `.pth` is byte-identical across
   tags → pulled `deep_denoise_cnn_AI3_6.pth` (35,415,566 B) from the **`Windows`** release tag.
2. **Top-level imports of `xisf`/`onnxruntime`/`tkinter`/`lz4`/`zstandard`** crash headless but are
   never CALLED on the FITS+CUDA path (ort only in the dead Windows-DML elif; xisf/lz4/zstd only
   for .xisf; tkinter only in the GUI dialog). `src/sitecustomize.py` registers harmless stubs;
   **`cv2`/`astropy`/`tifffile` are real** (cv2 IS used for guided/chroma filtering).
   The stub's `__getattr__` must raise `AttributeError` on dunders or torch's `inspect`-walk of
   `sys.modules` dies on a stub `__file__`.
3. **`actual_bit_depth` UnboundLocalError** on mono 32-bit-float FITS save (their bug — the var is
   only set in the RGB/tiff branches). One-line patch in `src/...denoise.py`: default
   `actual_bit_depth = bit_depth` right after the output path is built. (The FITS is written by
   `hdu.writeto` *before* the buggy print, so even pre-patch the output was valid.)

## Verdict

Cosmic Clarity denoise **runs on the 5080 (GPU, sm_120, ~1 s)** and cuts HF noise ~5× — a genuinely
stronger, GPU-accelerated denoiser vs the GraXpert CPU floor. **Not yet wired** (spike-first). Open
question for wiring: the highlight compression / unit change — resolve via A/B (CC-on-linear vs
GraXpert-on-linear vs CC-on-stretched) before adding a `denoise="cosmic_clarity"` engine option.
