"""Half 2 synthetic-fixture invariants — the executable contract for the aesthetic stages.

Same discipline as invariants.py: each test builds its own fixture (no real data),
is binary pass/fail, and imports its module lazily so a stage can be verified the
moment it exists. These tests ARE the spec — write the stage to make its test green.
They guard the *math* (monotonic, invertible, flux-preserving, scale-recovering); the
*taste* (which D/SP/w looks best) is out of scope here — that is the pairwise logger.

Run all:   .venv/bin/python -m pytest m51pipeline/verify/invariants2.py -v
Run one:   ... -k g     (just the GHS invariant)

Frozen signatures (what each Half-2 stage must implement):
  gradient.subtract_gradient(img, mask=None, degree=2, n_samples=256, smoothness=0.7) -> ndarray
  hacontinuum.continuum_subtract(ha, r, k: float) -> ndarray            # pureHa = ha - k*r, floored
  hacontinuum.auto_k(ha, r, bounds=(0.05, 1.5)) -> float                # skewness-minimizing scalar
  lrgb.to_lab(rgb: (H,W,3) in [0,1]) -> lab : (H,W,3)                    # L* in [0,100], a*/b* signed
  lrgb.from_lab(lab) -> rgb : (H,W,3) in [0,1]
  colorcal.fit_scalars(meas: dict[str,ndarray], cat: dict[str,ndarray]) -> dict[str,float]
  stretch.ghs(x, D, b, SP, LP, HP, inverse=False) -> ndarray            # monotonic [0,1]->[0,1]
"""
import numpy as np


# (g) GHS is a strictly-monotonic, invertible map of [0,1] onto itself.
# The "wow" is in choosing D/b/SP; the contract is only that the curve never folds
# (which would destroy ordering of brightness) and round-trips through its inverse.
def test_g_ghs_monotonic_invertible():
    from m51pipeline.stages.stretch import ghs

    x = np.linspace(0.0, 1.0, 2000)
    p = dict(D=1.2, b=-1.5, SP=0.08, LP=0.0, HP=1.0)
    y = ghs(x, **p)
    assert np.all(np.diff(y) > 0), "GHS not strictly increasing (curve folds)"
    assert y.min() >= -1e-6 and y.max() <= 1.0 + 1e-6, "GHS left the unit interval"
    x_back = ghs(y, **p, inverse=True)
    assert np.max(np.abs(x_back - x)) < 1e-3, "GHS inverse did not round-trip"


# (h) Continuum subtraction removes a star (present in both Ha and R at ratio k)
# to ~0 while leaving an Ha-only nebula intact and non-negative.
def test_h_continuum_kills_star_keeps_nebula():
    from m51pipeline.stages.hacontinuum import continuum_subtract

    H, W = 64, 64
    yy, xx = np.mgrid[0:H, 0:W]
    star = np.zeros((H, W), np.float32)
    star[16, 48] = 1000.0                          # continuum point source (in R and Ha)
    nebula = 80.0 * np.exp(-((yy - 40) ** 2 + (xx - 24) ** 2) / (2 * 7.0 ** 2))  # Ha-only
    k_true = 0.7
    r = star + 5.0                                 # R = stars + flat sky
    ha = k_true * star + nebula + 5.0 * k_true     # Ha = k*continuum + line emission
    pure = continuum_subtract(ha, r, k_true)
    assert abs(pure[16, 48]) < 0.02 * 1000.0, "star not removed by continuum subtraction"
    assert pure.min() >= -1e-3, "continuum subtraction drove the frame negative"
    assert pure[40, 24] > 0.8 * 80.0, "nebula line emission was eaten"


# (i) Lab transform round-trips and L* tracks brightness monotonically.
def test_i_lab_roundtrip_and_luminance():
    from m51pipeline.stages.lrgb import to_lab, from_lab

    rng = np.random.default_rng(7)
    rgb = rng.uniform(0.0, 1.0, (40, 50, 3)).astype(np.float32)
    back = from_lab(to_lab(rgb))
    assert np.max(np.abs(back - rgb)) < 1e-3, "Lab round-trip lost color"
    ramp = np.repeat(np.linspace(0.0, 1.0, 64)[:, None, None], 3, axis=2).reshape(64, 1, 3)
    L = to_lab(ramp.astype(np.float32))[..., 0].ravel()
    assert np.all(np.diff(L) > 0), "L* not monotonic in brightness"


# (j) Gradient removal flattens a synthetic gradient without eating a masked faint feature.
def test_j_gradient_flattens_preserves_feature():
    from m51pipeline.stages.gradient import subtract_gradient

    rng = np.random.default_rng(8)
    H, W = 200, 260
    yy, xx = np.mgrid[0:H, 0:W]
    grad = 0.004 * xx + 0.003 * yy                 # smooth linear sky gradient
    feat = 40.0 * np.exp(-((yy - 100) ** 2 + (xx - 130) ** 2) / (2 * 18.0 ** 2))  # faint galaxy
    img = (10.0 + grad + feat + rng.normal(0, 0.3, (H, W))).astype(np.float32)
    mask = (((yy - 100) ** 2 + (xx - 130) ** 2) < 55 ** 2)   # protect the feature from sampling
    out = subtract_gradient(img, mask=mask, degree=2, smoothness=0.7)
    # background slope is gone: corner-to-corner background trend collapses
    bg = out[~mask]
    bx, by = xx[~mask], yy[~mask]
    A = np.c_[bx, by, np.ones_like(bx)]
    coef, *_ = np.linalg.lstsq(A, bg, rcond=None)
    assert abs(coef[0]) < 5e-4 and abs(coef[1]) < 5e-4, f"residual slope too large {coef[:2]}"
    # feature flux survives (>95%): integrated excess over local background
    fmask = (((yy - 100) ** 2 + (xx - 130) ** 2) < 40 ** 2)
    flux_in = float((feat[fmask]).sum())
    flux_out = float((out[fmask] - np.median(out[~mask])).sum())
    assert flux_out > 0.95 * flux_in, f"feature eaten: {flux_out:.0f}/{flux_in:.0f}"


# (k) Colour white balance recovers an injected per-channel scale to within 3%.
def test_k_colorcal_recovers_scale():
    from m51pipeline.stages.colorcal import fit_scalars

    rng = np.random.default_rng(9)
    n = 200
    # catalog (reference) linear fluxes per channel — real stars span a range of colors
    cat = {c: rng.uniform(50.0, 5000.0, n).astype(np.float64) for c in ("Red", "Green", "Blue")}
    gain = {"Red": 2.0, "Green": 1.0, "Blue": 0.5}     # instrument's per-channel response
    meas = {c: gain[c] * cat[c] * (1.0 + rng.normal(0, 0.01, n)) for c in cat}
    s = fit_scalars(meas, cat)
    # a correct fit yields scalar_c ~ K / gain_c, so scalar_c * gain_c is constant across channels
    prod = np.array([s[c] * gain[c] for c in cat])
    assert prod.std() / prod.mean() < 0.03, f"per-channel scale not recovered: {prod}"


# (l) Phase D gate — the AI tail is opt-in. With [half2.ai] enabled=false the luminance source
# MUST resolve to the owned `lin_superL.fits` EVEN IF a stale `lin_superL_ai.fits` is sitting on
# disk; only enabled=true AND the file present may switch to the AI super-L. This is the
# byte-identical guarantee (verification #2) made hermetic — no box, no real data.
def test_l_ai_off_uses_owned_superL(tmp_path):
    from m51pipeline.tune.render import superL_name

    a_dir = str(tmp_path)
    open(f"{a_dir}/lin_superL.fits", "wb").close()
    open(f"{a_dir}/lin_superL_ai.fits", "wb").close()      # stale AI product present on disk
    assert superL_name({"ai": {"enabled": False}}, a_dir) == "lin_superL.fits", \
        "ai-off must read the owned super-L (byte-identical gate broken)"
    assert superL_name({}, a_dir) == "lin_superL.fits", "missing [ai] block must read owned super-L"
    assert superL_name({"ai": {"enabled": True}}, a_dir) == "lin_superL_ai.fits", \
        "ai-on with the file present must read the AI super-L"
    # enabled but the file absent -> still owned (graceful, never a missing-file crash)
    import os as _os
    _os.remove(f"{a_dir}/lin_superL_ai.fits")
    assert superL_name({"ai": {"enabled": True}}, a_dir) == "lin_superL.fits", \
        "ai-on but no AI file must fall back to owned super-L"


# (m) Phase D graceful skip — when no GPU host is reachable, run_remote returns the INPUT path
# unchanged (verification #3): the optional tail can never crash the render. We force the
# box "down" by stubbing pick_host -> None, so the test is hermetic (no SSH, no network).
def test_m_ai_remote_down_returns_input():
    from m51pipeline.stages import ai_tail

    cfg = {"half2": {"ai": {"hosts": ["bppc@192.0.2.1"]}}}   # TEST-NET-1, unroutable (unused: stubbed)
    orig = ai_tail.pick_host
    ai_tail.pick_host = lambda _cfg: None                    # simulate every host unreachable
    try:
        out = ai_tail.run_remote("/owned/lin_superL.fits", "/owned/lin_superL_decon.fits", "decon", cfg)
    finally:
        ai_tail.pick_host = orig
    assert out == "/owned/lin_superL.fits", "remote-down must return the owned input path (no crash)"
