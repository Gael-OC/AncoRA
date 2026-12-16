"""Synthetic COLMAP scene for the tests: 0.16 m ArUco-like squares on a wall, cameras with OPENCV distortion, projected corners with
pixel noise, a COLMAP text model scaled by a known factor, and an optional drone flight with biased GPS."""
import csv
import json
import os

import cv2
import numpy as np

from ancora_mapa import colmap_io, georef

W, H, F = 4000, 3000, 3000.0
CAM_PARAMS = [F, F, 2000.0, 1500.0, -0.08, 0.02, 0.0005, -0.0004]     # fx fy cx cy k1 k2 p1 p2 (COLMAP OPENCV)
LAT0, LON0 = -29.963974294324775, -71.34922789829494
SIDE = 0.16

# true frame = ENU (x east, z up); the wall is the plane y = 0 and the cameras look towards -y.  Centres of the marks:
CENTERS = {4: (0.0, 2.0), 5: (3.0, 2.0), 6: (20.0, 2.0), 7: (23.0, 2.0), 0: (40.0, 2.0), 1: (43.0, 2.0), 2: (60.0, 2.0), 3: (63.0, 2.0),
           8: (80.0, 1.5), 9: (89.0, 1.5), 10: (98.0, 1.5), 11: (107.0, 1.5)}


def mark_vertices(mid):
    """4 vertices (corner 0 = top-left as seen from the cameras at y > 0, then clockwise) in the true frame."""
    x, z = CENTERS[mid]
    h = SIDE / 2
    return np.array([[x + h, 0, z + h], [x - h, 0, z + h], [x - h, 0, z - h], [x + h, 0, z - h]], float)


def look_at(c, target):
    fwd = (target - c) / np.linalg.norm(target - c)
    right = np.cross(fwd, [0, 0, 1.0]); right /= np.linalg.norm(right)
    down = np.cross(fwd, right)
    return np.stack([right, down, fwd])            # world -> camera rotation


def project(rot, c, pts):
    k = np.array([[F, 0, CAM_PARAMS[2]], [0, F, CAM_PARAMS[3]], [0, 0, 1.0]])
    rvec, _ = cv2.Rodrigues(rot)
    p, _ = cv2.projectPoints(np.asarray(pts, float).reshape(-1, 1, 3), rvec, (-rot @ c).reshape(3, 1), k, np.array(CAM_PARAMS[4:8]))
    return p.reshape(-1, 2)


def enu_to_geodetic(e, n, u):
    lat = LAT0 + np.degrees(n / 6358000.0)
    lon = LON0 + np.degrees(e / (6378000.0 * np.cos(np.radians(LAT0))))
    return lat, lon, u


def build(tmp_path, model_scale=0.37, noise_px=0.3, seed=5, views_per_mark=5, with_drone=False, drop_marks=(), few_views=None,
          outlier_view=None, gps_bias=(3.0, -2.0), name="modelo"):
    """Writes <tmp>/<name>/{cameras,images,points3D}.txt, <tmp>/detecciones.json, <tmp>/catalogo.csv.
    few_views: {mark_id: n} limits the number of views seeing that mark; outlier_view: mark id that gets one grossly wrong detection.
    Returns a dict with paths and the ground truth."""
    rng = np.random.default_rng(seed)
    r0 = georef.Rotation.from_euler("zyx", [37, 12, -8], degrees=True).as_matrix()   # true -> model orientation
    t0 = np.array([5.0, -2.0, 1.0])
    cams = []                                      # (name, R_true, C_true, group)
    k = 0
    for mid, (x, z) in CENTERS.items():
        for _ in range(views_per_mark):
            c = np.array([x + rng.uniform(-4, 4), rng.uniform(6, 9), z + rng.uniform(-0.8, 0.8)])
            cams.append(("tel/img_%04d.jpg" % k, look_at(c, np.array([x, 0, z])), c, "tel"))
            k += 1
    if with_drone:
        for _ in range(60):
            c = np.array([rng.uniform(-10, 120), rng.uniform(5, 60), rng.uniform(15, 40)])
            cams.append(("dron/img_%04d.jpg" % k, look_at(c, np.array([c[0], 0, 0.0])), c, "dron"))
            k += 1
    # detections
    dets, seen_count = {}, {}
    for nm, r, c, g in cams:
        lst = []
        for mid in CENTERS:
            if mid in drop_marks:
                continue
            v = mark_vertices(mid)
            xc = (r @ (v - c).T).T
            if (xc[:, 2] < 1).any():
                continue
            p = project(r, c, v)
            if (p[:, 0] < 5).any() or (p[:, 0] > W - 5).any() or (p[:, 1] < 5).any() or (p[:, 1] > H - 5).any():
                continue
            if few_views and mid in few_views and seen_count.get(mid, 0) >= few_views[mid]:
                continue
            seen_count[mid] = seen_count.get(mid, 0) + 1
            pn = p + rng.normal(size=p.shape) * noise_px
            if outlier_view == mid and seen_count[mid] == 2:
                pn = pn + np.array([150.0, -90.0])
            side = float(np.mean([np.linalg.norm(pn[i] - pn[(i + 1) % 4]) for i in range(4)]))
            lst.append({"id": mid, "lado_px": side, "esquinas": pn.tolist()})
        dets[nm] = lst
    # model files (model frame = s * R0 * true + t0)
    root = os.path.join(str(tmp_path), name)
    os.makedirs(root, exist_ok=True)
    with open(os.path.join(root, "cameras.txt"), "w") as f:
        f.write("1 OPENCV %d %d %s\n" % (W, H, " ".join(repr(v) for v in CAM_PARAMS)))
    cm, rows = {}, []
    with open(os.path.join(root, "images.txt"), "w") as f:
        for i, (nm, r, c, g) in enumerate(cams, start=1):
            rm = r @ r0.T
            cmod = model_scale * (r0 @ c) + t0
            tm = -rm @ cmod
            q = colmap_io.rotmat_to_qvec(rm)
            p2d = " ".join("%f %f %d" % (100 + 10 * j, 200 + 5 * j, j + 1) for j in range(50)) if i <= 3 else ""
            f.write("%d %s %s 1 %s\n%s\n" % (i, " ".join(repr(float(v)) for v in q), " ".join(repr(float(v)) for v in tm), nm, p2d))
            cm[nm] = cmod
            row = {"imagen": nm, "camara": g, "sesion": g + "-1", "lat": "", "lon": "", "alt": ""}
            if g == "dron":
                e = c + np.array([gps_bias[0], gps_bias[1], 0.0]) + rng.normal(size=3) * np.array([1.0, 1.0, 2.0])
                if rng.random() < 0.2:
                    e = e + rng.choice([-1, 1], size=3) * 15.0
                lat, lon, alt = enu_to_geodetic(*e)
                row.update(lat=repr(float(lat)), lon=repr(float(lon)), alt=repr(float(alt + 100.0)))   # absolute altitude offset
            rows.append(row)
    with open(os.path.join(root, "points3D.txt"), "w") as f:
        for j in range(50):
            f.write("%d %f %f %f 10 20 30 0.5 1 %d 2 %d 3 %d\n" % (j + 1, *(rng.normal(size=3)), j, j, j))
    with open(os.path.join(str(tmp_path), "detecciones.json"), "w") as f:
        json.dump(dets, f)
    with open(os.path.join(str(tmp_path), "catalogo.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return {"modelo": root, "detecciones": os.path.join(str(tmp_path), "detecciones.json"),
            "catalogo": os.path.join(str(tmp_path), "catalogo.csv"), "r0": r0, "t0": t0, "scale": model_scale, "cams_model": cm,
            "n_images": len(cams)}
