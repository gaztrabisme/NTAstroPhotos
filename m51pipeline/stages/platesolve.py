"""Plate-solve — numpy star detect → cached Gaia cone-search → prior-anchored WCS.

We are NOT blind-solving: the FITS headers give the field centre to arcminutes and the
optics fix the scale (0.388"/px native, 0.78" at 2x bin), so the only unknowns are
rotation, parity, and a few-pixel offset (research spike a999b574). That makes a blind
quad-matcher (twirl/astrometry.net) overkill. Instead we:

  1. detect bright peaks in numpy (local maxima + centroid refine),
  2. cone-search Gaia DR3 around the header centre and CACHE it to FITS (online-only
     astroquery → the cache pins exact rows so reruns are offline-reproducible),
  3. build an approximate WCS from the prior, sweep rotation x parity to maximise
     cross-matches, then fit the precise WCS with astropy.wcs.utils.fit_wcs_from_points.

The cached Gaia table also carries standardised JKC magnitudes for colorcal — one query
serves both stages.
"""
from __future__ import annotations

import os

import numpy as np


def find_peaks(img, n=200, min_sep=8, thresh_sigma=5.0, box=3):
    """Brightest `n` local maxima as centroided (x, y) pixel coords + their flux.

    maximum_filter marks local maxima; we keep those above median + k*MAD, enforce a
    minimum separation greedily from brightest down, and refine each with a center-of-mass
    in a small box. Returns (xy: (M,2) float, flux: (M,)).
    """
    from scipy.ndimage import maximum_filter

    a = np.asarray(img, np.float64)
    med = np.median(a)
    sd = 1.4826 * np.median(np.abs(a - med)) + 1e-9
    peaks = (a == maximum_filter(a, size=2 * min_sep + 1)) & (a > med + thresh_sigma * sd)
    ys, xs = np.where(peaks)
    if ys.size == 0:
        return np.empty((0, 2)), np.empty((0,))
    flux = a[ys, xs]
    order = np.argsort(flux)[::-1]
    ys, xs, flux = ys[order], xs[order], flux[order]
    keep, taken = [], np.zeros((0, 2))
    for i in range(len(xs)):
        if taken.size and np.min(np.hypot(taken[:, 0] - xs[i], taken[:, 1] - ys[i])) < min_sep:
            continue
        keep.append(i)
        taken = np.vstack([taken, [xs[i], ys[i]]])
        if len(keep) >= n:
            break
    out = []
    H, W = a.shape
    for i in keep:
        y, x = ys[i], xs[i]
        y0, y1, x0, x1 = max(0, y - box), min(H, y + box + 1), max(0, x - box), min(W, x + box + 1)
        sub = a[y0:y1, x0:x1] - med
        sub = np.clip(sub, 0, None)
        gy, gx = np.mgrid[y0:y1, x0:x1]
        tot = sub.sum() + 1e-9
        out.append((float((gx * sub).sum() / tot), float((gy * sub).sum() / tot)))
    return np.asarray(out), flux[keep]


def gaia_cone(center_radec, radius_deg, cache_path, mag_range, synthetic=False):
    """Cone-search Gaia DR3, cached to FITS (online-only astroquery → offline reruns).

    Two modes, because one catalog cannot serve both jobs in a star-poor field:
      - synthetic=False (SOLVE): plain gaia_source, dense down to mag_range[1] — hundreds
        of stars give the geometric solve a strong consensus.
      - synthetic=True (COLOUR): synthetic_photometry_gspc joined for standardised JKC
        mags — sparse (bright-star-limited) but all we need for three per-channel scalars.
    """
    from astropy.table import Table

    if os.path.exists(cache_path):
        return Table.read(cache_path)
    from astroquery.gaia import Gaia

    ra, dec = center_radec
    mlo, mhi = mag_range
    if synthetic:
        adql = f"""
        SELECT g.ra, g.dec, g.phot_g_mean_mag, s.b_jkc_mag, s.v_jkc_mag, s.r_jkc_mag
        FROM gaiadr3.synthetic_photometry_gspc AS s
        JOIN gaiadr3.gaia_source AS g ON s.source_id = g.source_id
        WHERE 1=CONTAINS(POINT('ICRS', g.ra, g.dec), CIRCLE('ICRS', {ra}, {dec}, {radius_deg}))
          AND s.v_jkc_mag BETWEEN {mlo} AND {mhi}
          AND s.b_jkc_mag IS NOT NULL AND s.r_jkc_mag IS NOT NULL"""
    else:
        adql = f"""
        SELECT ra, dec, phot_g_mean_mag FROM gaiadr3.gaia_source
        WHERE 1=CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra}, {dec}, {radius_deg}))
          AND phot_g_mean_mag BETWEEN {mlo} AND {mhi}"""
    tbl = Gaia.launch_job_async(adql).get_results()
    os.makedirs(os.path.dirname(os.path.abspath(cache_path)), exist_ok=True)
    tbl.write(cache_path, overwrite=True)
    return tbl


def _approx_wcs(crval, crpix_xy, scale_deg, angle_deg, parity):
    from astropy.wcs import WCS

    w = WCS(naxis=2)
    w.wcs.crpix = [crpix_xy[0] + 1, crpix_xy[1] + 1]   # FITS 1-based
    w.wcs.crval = list(crval)
    w.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    t = np.deg2rad(angle_deg)
    ca, sa = np.cos(t), np.sin(t)
    s = scale_deg
    w.wcs.cd = np.array([[-parity * s * ca, s * sa], [parity * s * sa, s * ca]])
    return w


def solve_wcs(xy, gaia_radec, crval, image_shape, scale_arcsec,
              tol_px=5.0, max_off=300.0, binsize=5.0, scale_search=0.12, n_scale=13):
    """Prior-anchored WCS fit. Returns (wcs, rms_px, n_matched) — rms<1px is the gate.

    CRVAL is fixed by the header; the unknowns are rotation, parity, a few-arcmin *pointing
    offset* (commanded vs actual centre), and — as the data showed — a ~5% *scale* error
    (the true plate scale is ~0.74"/px, not the nominal 0.78). So we sweep scale x rotation x
    parity; for each, the consensus translation is the mode of all peak-minus-projected-star
    offset vectors (a 2D histogram = RANSAC-lite voting), robust to the offset a
    nearest-neighbour-at-centre match cannot absorb. The winning combo seeds matched pairs,
    then fit_wcs_from_points + sigma-clip refit derives the precise WCS (exact scale included).
    """
    from astropy.coordinates import SkyCoord
    from astropy.wcs.utils import fit_wcs_from_points
    from scipy.spatial import cKDTree

    H, W = image_shape
    crpix = (W / 2.0, H / 2.0)
    g = np.asarray(gaia_radec, np.float64)
    pk = np.asarray(xy, np.float64)
    tree = cKDTree(pk)
    bins = np.arange(-max_off, max_off + binsize, binsize)

    best = (0, None)   # (n_inliers, (scale_deg, parity, angle, ox, oy))
    for f in np.linspace(1 - scale_search, 1 + scale_search, n_scale):
        scale_deg = scale_arcsec * f / 3600.0
        for parity in (1, -1):
            for angle in range(0, 360, 3):
                w = _approx_wcs(crval, crpix, scale_deg, angle, parity)
                gx, gy = w.wcs_world2pix(g[:, 0], g[:, 1], 0)
                inb = (gx > -max_off) & (gx < W + max_off) & (gy > -max_off) & (gy < H + max_off)
                if inb.sum() < 8:
                    continue
                dx = (pk[:, 0][:, None] - gx[inb][None, :]).ravel()
                dy = (pk[:, 1][:, None] - gy[inb][None, :]).ravel()
                sel = (np.abs(dx) < max_off) & (np.abs(dy) < max_off)
                if sel.sum() < 8:
                    continue
                hist, _, _ = np.histogram2d(dx[sel], dy[sel], bins=[bins, bins])
                bi, bj = np.unravel_index(int(np.argmax(hist)), hist.shape)
                ox, oy = (bins[bi] + binsize / 2), (bins[bj] + binsize / 2)
                d, _ = tree.query(np.c_[gx[inb] + ox, gy[inb] + oy], distance_upper_bound=tol_px)
                n = int(np.isfinite(d).sum())
                if n > best[0]:
                    best = (n, (scale_deg, parity, angle, ox, oy))

    if best[1] is None or best[0] < 8:
        raise RuntimeError(f"plate-solve failed: best match only {best[0]} stars")

    scale_deg, parity, angle, ox, oy = best[1]
    w = _approx_wcs(crval, crpix, scale_deg, angle, parity)
    gx, gy = w.wcs_world2pix(g[:, 0], g[:, 1], 0)
    d, idx = tree.query(np.c_[gx + ox, gy + oy], distance_upper_bound=tol_px)
    ok = np.isfinite(d)
    g_idx, pk_idx = np.where(ok)[0], idx[ok]
    wcs = None
    for _ in range(3):                       # fit, then sigma-clip refit on the residuals
        sky = SkyCoord(ra=g[g_idx, 0], dec=g[g_idx, 1], unit="deg")
        wcs = fit_wcs_from_points((pk[pk_idx, 0], pk[pk_idx, 1]), sky, projection="TAN")
        fx, fy = wcs.wcs_world2pix(g[g_idx, 0], g[g_idx, 1], 0)
        res = np.hypot(fx - pk[pk_idx, 0], fy - pk[pk_idx, 1])
        keep = res < max(1.5, 3 * np.median(res))
        if keep.all() or keep.sum() < 8:
            break
        g_idx, pk_idx = g_idx[keep], pk_idx[keep]
    fx, fy = wcs.wcs_world2pix(g[g_idx, 0], g[g_idx, 1], 0)
    rms = float(np.sqrt(np.mean((fx - pk[pk_idx, 0]) ** 2 + (fy - pk[pk_idx, 1]) ** 2)))
    return wcs, rms, int(len(pk_idx))
