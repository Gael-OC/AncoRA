"""Pure georeferencing helpers: GPS -> local ENU and a robust rigid fit (fixed scale) between model camera centres and GPS.

Nothing here touches files or COLMAP, so it is easy to test.  Conventions:
  * ENU: x = east, y = north, z = up, in metres, origin at (lat0, lon0, alt0).
  * The fit estimates  d_i ~= s * R @ m_i + t  (+ a vertical offset per group when asked), with the scale `s` FIXED (default 1:
    the model scale comes from the ArUco marks) or free (only used as a cross-check / fallback).
  * Horizontal GPS error is sigma_h and vertical error sigma_z = 2 * sigma_h by default (consumer GNSS is much worse in height).
"""
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

WGS84_A = 6378137.0
WGS84_F = 1.0 / 298.257223563
_E2 = WGS84_F * (2.0 - WGS84_F)


def geodetic_to_ecef(lat, lon, alt):
    """Geodetic degrees/metres (arrays allowed) -> ECEF (..., 3) on the WGS84 ellipsoid."""
    lat = np.radians(np.asarray(lat, float))
    lon = np.radians(np.asarray(lon, float))
    alt = np.asarray(alt, float)
    n = WGS84_A / np.sqrt(1.0 - _E2 * np.sin(lat) ** 2)
    x = (n + alt) * np.cos(lat) * np.cos(lon)
    y = (n + alt) * np.cos(lat) * np.sin(lon)
    z = (n * (1.0 - _E2) + alt) * np.sin(lat)
    return np.stack([x, y, z], axis=-1)


def gps_to_enu(lat, lon, alt, lat0, lon0, alt0=0.0):
    """Geodetic coordinates -> local East-North-Up (N, 3) metres around (lat0, lon0, alt0)."""
    lat = np.atleast_1d(np.asarray(lat, float))
    lon = np.atleast_1d(np.asarray(lon, float))
    alt = np.atleast_1d(np.asarray(alt, float)) * np.ones_like(lat)
    d = geodetic_to_ecef(lat, lon, alt) - geodetic_to_ecef(lat0, lon0, alt0)
    la, lo = np.radians(lat0), np.radians(lon0)
    r = np.array([
        [-np.sin(lo), np.cos(lo), 0.0],
        [-np.sin(la) * np.cos(lo), -np.sin(la) * np.sin(lo), np.cos(la)],
        [np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)]])
    return d @ r.T


def umeyama(src, dst, weights=None, with_scale=False):
    """Weighted least-squares similarity dst ~= s R src + t (Umeyama 1991). Returns (s, R, t); s = 1 unless with_scale."""
    src = np.asarray(src, float)
    dst = np.asarray(dst, float)
    w = np.ones(len(src)) if weights is None else np.asarray(weights, float)
    w = w / w.sum()
    mu_s, mu_d = w @ src, w @ dst
    xs, xd = src - mu_s, dst - mu_d
    cov = (xd * w[:, None]).T @ xs
    u, sv, vt = np.linalg.svd(cov)
    s_mat = np.eye(3)
    if np.linalg.det(u) * np.linalg.det(vt) < 0:
        s_mat[2, 2] = -1.0
    rot = u @ s_mat @ vt
    scale = 1.0
    if with_scale:
        var = (w * (xs ** 2).sum(axis=1)).sum()
        scale = float(np.trace(np.diag(sv) @ s_mat) / var) if var > 0 else 1.0
    t = mu_d - scale * rot @ mu_s
    return scale, rot, t


def _is_degenerate(p):
    """True if the sample points are (nearly) collinear, so the rotation about their line is undetermined."""
    q = p - p.mean(axis=0)
    sv = np.linalg.svd(q, compute_uv=False)
    return sv[1] < 1e-3 * max(sv[0], 1e-12) or sv[0] < 1e-9


def robust_fit(src, dst, sigma_h=2.0, sigma_z=None, fit_scale=False, scale=1.0, groups=None, free_group_z=False,
               inlier_sigmas=3.0, ransac_iters=400, seed=7):
    """Robust rigid (or similarity) fit of model points `src` (N,3) onto ENU points `dst` (N,3).

    sigma_h / sigma_z: GPS standard deviations (sigma_z defaults to 2 * sigma_h); residuals are divided by them, so the vertical
    axis weighs 4x less. With fit_scale False the scale is fixed to `scale` (1.0 when `src` is already in metres).
    groups: optional per-point labels; with free_group_z each group (except the largest) gets its own vertical offset (relative
    vs absolute altitude of different flights).  Initialisation: RANSAC over minimal samples; refinement: Huber-loss
    least squares over rotation vector, translation, (log scale) and group offsets.
    Returns dict: R (3x3), t (3), escala, dz_grupo {label: offset}, inliers (bool N), residuos (N,3; dst - fitted, ENU),
    n_inliers, ok (False if the fit could not be done).
    """
    src = np.asarray(src, float)
    dst = np.asarray(dst, float)
    n = len(src)
    sigma_z = 2.0 * sigma_h if sigma_z is None else sigma_z
    sig = np.array([sigma_h, sigma_h, sigma_z])
    labels = np.zeros(n, int) if groups is None else np.unique(np.asarray(groups).astype(str), return_inverse=True)[1]
    names = [None] if groups is None else list(np.unique(np.asarray(groups).astype(str)))
    out = {"ok": False, "R": np.eye(3), "t": np.zeros(3), "escala": float(scale), "dz_grupo": {}, "inliers": np.zeros(n, bool),
           "residuos": np.zeros((n, 3)), "n_inliers": 0}
    if n < 4:
        return out
    rng = np.random.default_rng(seed)

    def candidate(idx):
        s, r, t = umeyama(src[idx], dst[idx], None, with_scale=fit_scale)
        return (s if fit_scale else scale), r, t

    def score(s, r, t):
        res = (dst - (s * src @ r.T + t)) / sig
        return np.linalg.norm(res, axis=1) < inlier_sigmas

    best, best_n = None, -1
    for _ in range(ransac_iters):
        idx = rng.choice(n, size=3, replace=False)
        if _is_degenerate(src[idx]):
            continue
        s, r, t = candidate(idx)
        k = int(score(s, r, t).sum())
        if k > best_n:
            best, best_n = (s, r, t), k
    if best is None:                      # every sample degenerate (e.g. all collinear): fall back to all points
        s, r, t = candidate(np.arange(n))
    else:
        s, r, t = best
        inl = score(s, r, t)
        if inl.sum() >= 3 and not _is_degenerate(src[inl]):
            s, r, t = candidate(np.nonzero(inl)[0])

    ref_group = int(np.bincount(labels).argmax())
    other = [g for g in range(len(names)) if g != ref_group] if free_group_z else []
    x0 = list(Rotation.from_matrix(r).as_rotvec()) + list(t) + ([np.log(s)] if fit_scale else []) + [0.0] * len(other)
    # initial vertical offsets from the median vertical residual of each group
    if other:
        res0 = dst - (s * src @ r.T + t)
        for j, g in enumerate(other):
            m = labels == g
            if m.any():
                x0[-len(other) + j] = float(np.median(res0[m, 2]))

    def unpack(x):
        rr = Rotation.from_rotvec(x[:3]).as_matrix()
        tt = x[3:6]
        k = 6
        ss = float(scale)
        if fit_scale:
            ss = float(np.exp(x[k])); k += 1
        dz = np.zeros(len(names))
        for j, g in enumerate(other):
            dz[g] = x[k + j]
        return ss, rr, tt, dz

    def fun(x):
        ss, rr, tt, dz = unpack(x)
        pred = ss * src @ rr.T + tt
        pred[:, 2] += dz[labels]
        return ((pred - dst) / sig).ravel()

    try:
        sol = least_squares(fun, np.array(x0, float), loss="huber", f_scale=1.5, max_nfev=200)
    except Exception:
        return out
    ss, rr, tt, dz = unpack(sol.x)
    pred = ss * src @ rr.T + tt
    pred[:, 2] += dz[labels]
    resid = dst - pred
    inl = np.linalg.norm(resid / sig, axis=1) < inlier_sigmas
    out.update(ok=True, R=rr, t=tt, escala=ss, inliers=inl, residuos=resid, n_inliers=int(inl.sum()),
               dz_grupo={str(names[g]): float(dz[g]) for g in range(len(names)) if names[g] is not None})
    return out


def residual_stats(residuos, labels, inliers=None):
    """Per-group statistics of ENU residuals (dst - fitted): {label: {n, sesgo_h_m [e, n], sesgo_z_m, residuo_mediano_m,
    residuo_sin_sesgo_mediano_m, n_inliers}}.  The bias is the mean over inliers, residuo_mediano_m the median horizontal norm."""
    residuos = np.asarray(residuos, float)
    labels = np.asarray(labels).astype(str)
    inl = np.ones(len(residuos), bool) if inliers is None else np.asarray(inliers, bool)
    out = {}
    for g in sorted(set(labels)):
        m = labels == g
        mi = m & inl
        base = residuos[mi] if mi.any() else residuos[m]
        bias = base.mean(axis=0)
        h = np.linalg.norm(residuos[m][:, :2], axis=1)
        hc = np.linalg.norm(residuos[m][:, :2] - bias[:2], axis=1)
        out[g] = {"n": int(m.sum()), "n_inliers": int(mi.sum()), "sesgo_h_m": [round(float(bias[0]), 3), round(float(bias[1]), 3)],
                  "sesgo_z_m": round(float(bias[2]), 3), "residuo_mediano_m": round(float(np.median(h)), 3),
                  "residuo_sin_sesgo_mediano_m": round(float(np.median(hc)), 3)}
    return out


def sim3_matrix(scale, rot, t):
    """3x4 matrix [scale*R | t] (what `colmap model_transformer` takes)."""
    return np.hstack([scale * np.asarray(rot, float), np.asarray(t, float).reshape(3, 1)])
