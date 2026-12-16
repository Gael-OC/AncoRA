import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ancora_mapa import georef  # noqa: E402

LAT0, LON0 = -29.963974, -71.349228


def test_gps_to_enu_known_distances():
    e = georef.gps_to_enu([LAT0, LAT0, LAT0], [LON0, LON0 + 0.001, LON0], [0, 0, 0], LAT0, LON0)
    assert np.allclose(e[0], 0, atol=1e-6)
    # 0.001 deg of longitude at 30 deg S ~ 96.4 m east, 0.001 deg of latitude ~ 110.7 m north
    e = georef.gps_to_enu([LAT0, LAT0 + 0.001], [LON0 + 0.001, LON0], [10, 0], LAT0, LON0)
    assert abs(e[0, 0] - 96.4) < 0.3 and abs(e[0, 1]) < 0.1 and abs(e[0, 2] - 10) < 0.01
    assert abs(e[1, 1] - 110.7) < 0.3 and abs(e[1, 0]) < 0.1


def test_umeyama_exact():
    rng = np.random.default_rng(1)
    src = rng.normal(size=(30, 3)) * 20
    rot = georef.Rotation.from_euler("zyx", [40, 3, -2], degrees=True).as_matrix()
    dst = 2.5 * src @ rot.T + np.array([5, -3, 1.0])
    s, r, t = georef.umeyama(src, dst, with_scale=True)
    assert abs(s - 2.5) < 1e-9 and np.allclose(r, rot) and np.allclose(t, [5, -3, 1])
    s, r, t = georef.umeyama(src, dst / 2.5 * 1.0, with_scale=False)
    assert s == 1.0 and np.allclose(r, rot)


def _scene(rng, n_per_flight=(250, 100), biases=((3.0, -2.0), (-1.5, 2.5)), z_offsets=(0.0, 0.0), sigma=1.0, outlier_frac=0.2):
    """Synthetic drone flights: model-frame camera centres + noisy GPS (per-flight bias, vertical offset, 20 % gross outliers)."""
    rot = georef.Rotation.from_euler("zyx", [123, 1.5, -0.8], degrees=True).as_matrix()
    t = np.array([40.0, -25.0, 3.0])
    src, dst, grp = [], [], []
    for k, n in enumerate(n_per_flight):
        enu = np.column_stack([rng.uniform(-40, 40, n), rng.uniform(-40, 40, n), rng.uniform(15, 40, n)])
        model = (enu - t) @ rot            # inverse of dst = R src + t
        noise = rng.normal(size=(n, 3)) * np.array([sigma, sigma, 2 * sigma])
        gps = enu + noise + np.array([biases[k][0], biases[k][1], z_offsets[k]])
        bad = rng.random(n) < outlier_frac
        gps[bad] += rng.normal(size=(bad.sum(), 3)) * 3 + 15.0 * rng.choice([-1, 1], size=(bad.sum(), 3))
        src.append(model); dst.append(gps); grp += ["dron%d" % k] * n
    return np.vstack(src), np.vstack(dst), np.array(grp), rot, t


def test_robust_fit_flight_bias_and_outliers():
    rng = np.random.default_rng(3)
    src, dst, grp, rot, t = _scene(rng)
    fit = georef.robust_fit(src, dst, sigma_h=1.5)
    assert fit["ok"]
    ang = np.degrees(np.arccos(np.clip((np.trace(fit["R"].T @ rot) - 1) / 2, -1, 1)))
    assert ang < 2.0  # ~0.8 m over the 80 m extent, with 4-5 m flight biases and 20 % outliers
    # a constant GPS bias is unobservable: the cloud centre ends up at the truth plus the point-weighted mean flight bias
    mean_bias = (250 * np.array([3.0, -2.0]) + 100 * np.array([-1.5, 2.5])) / 350
    c = src.mean(0)
    err = fit["R"] @ c + fit["t"] - (rot @ c + t)
    assert np.linalg.norm(err[:2] - mean_bias) < 0.7 and abs(err[2]) < 1.0
    # most of the clean points are inliers and most of the 20 % outliers are not
    assert 0.5 * len(src) < fit["n_inliers"] < 0.9 * len(src)
    st = georef.residual_stats(fit["residuos"], grp, fit["inliers"])
    assert set(st) == {"dron0", "dron1"}
    # biases (3,-2) and (-1.5,2.5) have opposite signs; weighted by n the fit sits near the larger flight, so dron1 shows a big one
    b1 = np.array(st["dron1"]["sesgo_h_m"]) - np.array(st["dron0"]["sesgo_h_m"])
    assert np.linalg.norm(b1 - np.array([-4.5, 4.5])) < 1.5
    assert st["dron0"]["residuo_sin_sesgo_mediano_m"] < 2.0


def test_robust_fit_free_scale_and_group_z():
    rng = np.random.default_rng(4)
    src, dst, grp, rot, t = _scene(rng, biases=((0, 0), (0, 0)), z_offsets=(0.0, 20.0), sigma=0.5, outlier_frac=0.1)
    fit = georef.robust_fit(src * 0.5, dst, sigma_h=1.0, fit_scale=True, groups=grp, free_group_z=True)
    assert fit["ok"] and abs(fit["escala"] - 2.0) < 0.01
    assert abs(fit["dz_grupo"]["dron1"] - 20.0) < 1.0  # dron0 is the reference group (more points)


def test_robust_fit_collinear_and_tiny_do_not_crash():
    line = np.column_stack([np.arange(30.0), np.zeros(30), np.zeros(30)])
    fit = georef.robust_fit(line, line + 1.0)
    assert fit["R"].shape == (3, 3)
    assert georef.robust_fit(line[:2], line[:2])["ok"] is False


def test_sim3_matrix():
    m = georef.sim3_matrix(2.0, np.eye(3), [1, 2, 3])
    assert m.shape == (3, 4) and np.allclose(m[:, :3], 2 * np.eye(3)) and np.allclose(m[:, 3], [1, 2, 3])
