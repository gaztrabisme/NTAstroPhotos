"""Synthetic-fixture invariants — the executable contract for stage signatures.

Each test builds its own fixture (no real data) and is binary pass/fail. Imports are
lazy *inside* each test so the two build tracks can run their own subset before the
other track's modules exist. These are the spec: write the stage to make its test green.

Run all:        .venv/bin/python -m pytest m51pipeline/verify/invariants.py -v
Run one track:  ... -k "a or b or c"   (calibration)   |   "b or d or e or f" (integration)

Frozen signatures (what each track must implement):
  calibrate.build_master_dark(dark_arrays: list[ndarray]) -> ndarray
  calibrate.build_master_flat(groups: dict[float, list[ndarray]], pedestal: float) -> ndarray
  calibrate.calibrate_light(light, master_flat, pedestal, master_dark=None) -> ndarray
  cosmetic.frame_mask(img, sigma: float, size: int) -> bool ndarray
  cosmetic.repair(img, mask, size: int) -> (img, nfixed:int)
  integrate.integrate(stack:(N,H,W), weights:(N,), algo:str, params:dict) -> (H,W)
  resample.bin2x(img, factor:int) -> ndarray
  register.phase_corr(ref, img) -> (dy, dx)         # shift to apply to img to align to ref
  register.subpixel_shift(img, (dy, dx)) -> ndarray
  superlum.super_luminance(masters: dict[str, ndarray]) -> ndarray
"""
import numpy as np


# (a) Pedestal subtraction + flat division removes a known multiplicative gradient.
def test_a_flat_pedestal_removes_gradient():
    from m51pipeline.stages.calibrate import build_master_flat, calibrate_light

    rng = np.random.default_rng(0)
    H, W = 64, 96
    _, xx = np.mgrid[0:H, 0:W]
    vign = 1.0 - 0.2 * (xx / W)          # 20% multiplicative vignette across the field
    ped, sky = 504.0, 1000.0
    flats = [vign * 30000 + ped + rng.normal(0, 5, (H, W)) for _ in range(10)]
    mflat = build_master_flat({2.0: flats}, ped)        # one EXPTIME group, normalized ~1.0
    light = vign * sky + ped + rng.normal(0, 3, (H, W))
    cal = calibrate_light(light, mflat, ped)            # LRGB path: no dark
    inner = cal[4:-4, 4:-4]
    assert inner.std() / inner.mean() < 0.005, "flat-fielding left >0.5% gradient"


# (b) Both rejection algorithms remove injected cosmic-ray spikes.
def test_b_rejection_removes_spikes():
    from m51pipeline.stages.integrate import integrate

    rng = np.random.default_rng(1)
    N, H, W, sigma = 12, 32, 32, 10.0
    stack = np.stack([1000.0 + rng.normal(0, sigma, (H, W)) for _ in range(N)])
    truth = stack.mean(0).copy()
    for fi in (2, 5, 9):                                 # spike 5 random px in 3 frames
        stack[fi, rng.integers(0, H, 5), rng.integers(0, W, 5)] += 20000
    w = np.ones(N)
    for algo, params in (("winsor", {"kl": 4.0, "kh": 3.0}),
                         ("percentile", {"plow": 10, "phigh": 90})):
        m = integrate(stack, w, algo, params)
        assert np.abs(m - truth).max() < 5 * sigma, f"{algo} let a spike through"


# (c) RELEASE-BLOCKING: cosmetic correction clears the 5 known hot-pixel coords.
def test_c_cosmetic_clears_hot_coords():
    from m51pipeline.stages.cosmetic import frame_mask, repair

    rng = np.random.default_rng(2)
    H, W = 2088, 3124
    img = (1000 + rng.normal(0, 8, (H, W))).astype(np.float32)
    coords = [(583, 2597), (856, 2789), (70, 2016), (895, 1796), (1915, 867)]
    for y, x in coords:
        img[y, x] = 16760.0                              # measured hot-pixel level
    mask = frame_mask(img, sigma=3.5, size=3)
    fixed, nfix = repair(img, mask, size=3)
    assert nfix >= 5, "repaired fewer than the 5 injected hot pixels"
    for y, x in coords:
        nb = fixed[max(0, y - 3):y + 4, max(0, x - 3):x + 4]
        assert abs(fixed[y, x] - np.median(nb)) < 3 * nb.std(), f"hot px ({y},{x}) survived"


# (d) 2x integer bin halves each axis with exact block means.
def test_d_bin2x_shape_and_mean():
    from m51pipeline.stages.resample import bin2x

    a = np.arange(8 * 8, dtype=np.float32).reshape(8, 8)
    b = bin2x(a, 2)
    assert b.shape == (4, 4)
    assert np.allclose(b[0, 0], a[0:2, 0:2].mean())
    assert np.allclose(b[2, 3], a[4:6, 6:8].mean())


# (e) Registration recovers an artificial shift; round-trip residual is sub-0.05 RMS.
def test_e_register_self_shift():
    from m51pipeline.stages.register import phase_corr, subpixel_shift

    rng = np.random.default_rng(3)
    H, W = 256, 256
    img = rng.normal(0, 1, (H, W))
    for (y, x, v) in ((64, 64, 100), (180, 200, 80), (120, 40, 60)):
        img[y, x] = v                                    # star-like anchors
    shifted = np.roll(np.roll(img, 7, 0), 11, 1)
    dy, dx = phase_corr(img, shifted)
    assert abs(abs(dy) - 7) < 0.1 and abs(abs(dx) - 11) < 0.1, f"bad shift ({dy},{dx})"
    aligned = subpixel_shift(shifted, (dy, dx))
    s = slice(20, -20)
    res = aligned[s, s] - img[s, s]
    assert np.sqrt((res ** 2).mean()) < 0.05, "alignment residual too large"


# (f) Inverse-variance super-luminance SNR beats the best single channel.
def test_f_superlum_snr():
    from m51pipeline.stages.superlum import super_luminance

    rng = np.random.default_rng(4)
    H, W, signal = 64, 64, 500.0
    noises = {"Lum": 10.0, "Red": 12.0, "Green": 15.0, "Blue": 20.0}
    masters = {ch: (signal + rng.normal(0, s, (H, W))).astype(np.float32)
               for ch, s in noises.items()}
    sl = super_luminance(masters)
    snr_sl = signal / sl.std()
    best = signal / min(m.std() for m in masters.values())
    assert snr_sl >= best, "super-L SNR did not beat the best single channel"
