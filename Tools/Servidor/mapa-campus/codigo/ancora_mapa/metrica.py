"""Quality metrics of one reconstruction (`metrica evaluar`): see DISENO.md for the contract and the metricas.json schema.

Flow: read the COLMAP model + catalogue -> model statistics -> triangulate the 4 vertices of every ArUco mark from all
registered photos that see it (view-RANSAC + non-linear refinement) -> metric scale from the 'ajuste' pairs of control/marcas.json
-> error of every pair (adjustment, check and informative) and of the 27 m line -> robust rigid fit (scale fixed) to the drone
GPS -> write metricas.json, marcas3d.json and modelo-metrico/ (scaled + georeferenced model).  Missing marks or views never make
the command fail: the state becomes "sin marcas suficientes" and everything else is still written.
"""
import argparse
import csv
import json
import os
import sys
import time

import numpy as np
from scipy.optimize import least_squares

from . import colmap_io, georef

DEFAULTS = {
    "min_vistas": 3,                 # views needed to accept a mark
    "min_lado_px": 25,               # views where the mark side is smaller are ignored
    "umbral_reproyeccion_px": 3.0,   # inlier threshold of a view (mean error of the 4 corners)
    "paralaje_min_grados": 1.5,      # minimum angle between the extreme rays of the inlier views
    "ransac_pares": 300,             # random view pairs tried per mark (all pairs if there are few views)
    "semilla": 13,
    "georef_min_fotos": 10,
    "georef_sigma_h_m": 2.0,         # sigma_z = 2 * sigma_h
    "z_offset_por_camara": True,     # free vertical offset per camera (relative vs absolute altitude of different flights)
    "origen_enu": {"lat0": -29.963974294324775, "lon0": -71.34922789829494},
}
NOMINAL_SIDE_M = 0.160


def _log(msg):
    print("[metrica] " + msg, flush=True)


def _num(x, nd=4):
    return None if x is None else round(float(x), nd)


# ----------------------------------------------------------------------------- inputs

def load_config(path, section="metrica"):
    cfg = dict(DEFAULTS)
    if path and os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            full = json.load(f)
        cfg.update(full.get(section, {}) or {})
        if "origen_enu" in full and "origen_enu" not in (full.get(section) or {}):
            cfg["origen_enu"] = full["origen_enu"]
    return cfg


def load_control(path):
    """control/marcas.json -> dict with ids, lado_mm, pares (a, b, distancia_m, tolerancia_m, rol) and linea (marcas)."""
    with open(path, encoding="utf-8") as f:
        c = json.load(f)
    c.setdefault("lado_mm", 160)
    c.setdefault("pares", [])
    c.setdefault("linea27", {"marcas": [8, 9, 10, 11]})
    ids = set(c.get("ids", []))
    for p in c["pares"]:
        ids.update((int(p["a"]), int(p["b"])))
    ids.update(int(i) for i in c["linea27"].get("marcas", []))
    c["ids"] = sorted(ids)
    return c


def load_catalog(path):
    """{imagen: row} (empty dict if there is no catalogue)."""
    if not path or not os.path.isfile(path):
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        return {r["imagen"]: r for r in csv.DictReader(f) if r.get("imagen")}


def _float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


# ----------------------------------------------------------------------------- model statistics

def model_stats(model, catalog, parent_counts=None):
    imgs = model.images
    n_mayor = len(imgs)
    cam_of = {}
    for im in imgs.values():
        row = catalog.get(im.name)
        cam_of[im.name] = row["camara"] if row and row.get("camara") else im.name.split("/")[0]
    cat_count = {}
    for r in catalog.values():
        cat_count[r.get("camara", "?")] = cat_count.get(r.get("camara", "?"), 0) + 1
    reg_count = {}
    for n in cam_of.values():
        reg_count[n] = reg_count.get(n, 0) + 1
    por_camara = {}
    for c in sorted(set(cat_count) | set(reg_count)):
        por_camara[c] = {"catalogo": cat_count.get(c, 0), "registradas": reg_count.get(c, 0)}
    sub = dict(parent_counts) if parent_counts else {"0": n_mayor}
    total = sum(sub.values())
    n_cat = len(catalog) if catalog else None
    pts = model.points3D
    track_lens = np.array([len(p.image_ids) for p in pts.values()], float)
    errs = np.array([p.error for p in pts.values()], float)
    obs_by_image = {}
    for p in pts.values():
        for i in p.image_ids:
            obs_by_image[int(i)] = obs_by_image.get(int(i), 0) + 1
    return {
        "fotos_catalogo": n_cat,
        "registradas": {"mayor": n_mayor, "total": total,
                        "pct_mayor": _num(100.0 * n_mayor / n_cat, 2) if n_cat else None,
                        "submodelos": sub, "por_camara": por_camara},
        "reproyeccion_px": _num((errs * track_lens).sum() / track_lens.sum()) if len(pts) else None,
        "puntos3d": len(pts),
        "track_medio": _num(track_lens.mean(), 3) if len(pts) else None,
        "obs_por_imagen": _num(sum(obs_by_image.values()) / max(n_mayor, 1), 1),
    }


def sibling_counts(model_dir):
    """If `model_dir` is one numbered sub-model (.../models/0) return {name: registered images} of all its numbered siblings."""
    d = os.path.abspath(model_dir)
    parent = os.path.dirname(d)
    if not os.path.basename(d).isdigit():
        return None
    out = {}
    try:
        for n in sorted(os.listdir(parent)):
            p = os.path.join(parent, n)
            if n.isdigit() and os.path.isdir(p):
                out[n] = colmap_io._count_registered(p)
    except Exception as e:  # noqa: BLE001 - statistics only
        _log("AVISO: no se pudieron contar los sub-modelos: %s" % e)
        return None
    return out or None


# ----------------------------------------------------------------------------- mark triangulation

def _undistort_normalized(cam, pts):
    """Pixel points (N,2) in COLMAP convention -> normalized camera coordinates (N,2) using the camera distortion."""
    import cv2
    k, d = cam.k_dist()
    crit = (cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 40, 1e-12)
    u = cv2.undistortPoints(np.asarray(pts, np.float64).reshape(-1, 1, 2), k, d, criteria=crit)
    return u.reshape(-1, 2), 0.5 * (k[0, 0] + k[1, 1])


def collect_views(mark_dets, name_to_image, cameras, min_side):
    """From the detections of ONE mark id ({image: [det,...]}-style list of (name, det)) build the observation arrays.
    Images where the id shows up twice are ambiguous and skipped. Returns (list of view dicts, dict of skip counters)."""
    skip = {"no_registrada": 0, "lado_pequeno": 0, "duplicada": 0, "camara": 0}
    by_name = {}
    for name, det in mark_dets:
        by_name.setdefault(name, []).append(det)
    views = []
    for name, dets in by_name.items():
        im = name_to_image.get(name)
        if im is None:
            skip["no_registrada"] += 1
            continue
        if len(dets) > 1:
            skip["duplicada"] += 1
            continue
        det = dets[0]
        if det["lado_px"] < min_side:
            skip["lado_pequeno"] += 1
            continue
        try:
            xn, f = _undistort_normalized(cameras[im.camera_id], det["esquinas"])
        except Exception:  # noqa: BLE001 - unsupported camera model
            skip["camara"] += 1
            continue
        rot = im.R()
        d_cam = np.hstack([xn, np.ones((4, 1))])
        d_cam /= np.linalg.norm(d_cam, axis=1, keepdims=True)
        views.append({"name": name, "R": rot, "t": im.tvec.copy(), "C": im.center(), "f": f, "xn": xn,
                      "ray": d_cam @ rot, "lado_px": det["lado_px"]})
    return views, skip


def _midpoint(C, D):
    """Least-squares point closest to rays (centres C (n,3), unit directions D (n,3))."""
    p = np.eye(3)[None] - D[:, :, None] * D[:, None, :]
    a = p.sum(0)
    b = np.einsum("nij,nj->i", p, C)
    return np.linalg.lstsq(a, b, rcond=None)[0]


def _view_errors(x, rs, ts, fs, xns):
    """Reprojection error (px) of vertices x (4,3) in all views: (V,4) array; +inf if behind the camera."""
    xc = np.einsum("vij,kj->vki", rs, x) + ts[:, None, :]
    z = xc[..., 2]
    with np.errstate(divide="ignore", invalid="ignore"):
        proj = xc[..., :2] / z[..., None]
    err = fs[:, None] * np.linalg.norm(proj - xns, axis=-1)
    err = np.where(z > 1e-9, err, np.inf)
    return err


def _refine_vertex(x0, rs, ts, fs, xns_k):
    def fun(x):
        xc = rs @ x + ts
        z = np.where(np.abs(xc[:, 2]) < 1e-9, 1e-9, xc[:, 2])
        return (fs[:, None] * (xc[:, :2] / z[:, None] - xns_k)).ravel()
    return least_squares(fun, x0, loss="huber", f_scale=1.0, max_nfev=60).x


def _max_angle_deg(rays_k, x, cs):
    """Largest angle between the rays from the camera centres cs to point x."""
    d = x[None] - cs
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    cos = np.clip(d @ d.T, -1, 1)
    return float(np.degrees(np.arccos(cos.min())))


def triangulate_mark(views, cfg, rng):
    """View-RANSAC + non-linear refinement of the 4 vertices. Returns (result dict | None, reason | None).
    result: X (4,3) model coordinates, inliers (list of view indices), err_vistas (px per inlier view), reproyeccion_px, paralaje_grados."""
    thr = cfg["umbral_reproyeccion_px"]
    v = len(views)
    if v < cfg["min_vistas"]:
        return None, "menos de %d vistas utiles (%d)" % (cfg["min_vistas"], v)
    rs = np.stack([w["R"] for w in views])
    ts = np.stack([w["t"] for w in views])
    cs = np.stack([w["C"] for w in views])
    fs = np.array([w["f"] for w in views])
    xns = np.stack([w["xn"] for w in views])         # (V,4,2)
    rays = np.stack([w["ray"] for w in views])       # (V,4,3) unit, world frame

    pairs = [(i, j) for i in range(v) for j in range(i + 1, v)]
    if len(pairs) > cfg["ransac_pares"]:
        sel = rng.choice(len(pairs), size=cfg["ransac_pares"], replace=False)
        pairs = [pairs[s] for s in sel]
    best, best_key = None, None
    for i, j in pairs:
        if np.degrees(np.arccos(np.clip(rays[i, 0] @ rays[j, 0], -1, 1))) < 0.3:
            continue
        x = np.stack([_midpoint(cs[[i, j]], rays[[i, j], k]) for k in range(4)])
        err = _view_errors(x, rs, ts, fs, xns).mean(axis=1)
        inl = err < thr
        key = (int(inl.sum()), -float(err[inl].sum()))
        if best_key is None or key > best_key:
            best, best_key = inl, key
    if best is None or best.sum() < cfg["min_vistas"]:
        return None, "sin paralaje suficiente entre las vistas"
    inl = best
    x = None
    for it in range(3):                               # refine on the inliers, then re-select the inliers
        idx = np.nonzero(inl)[0]
        x0 = np.stack([_midpoint(cs[idx], rays[idx, k]) for k in range(4)])
        x = np.stack([_refine_vertex(x0[k], rs[idx], ts[idx], fs[idx], xns[idx, k]) for k in range(4)])
        err = _view_errors(x, rs, ts, fs, xns).mean(axis=1)
        lim = thr if it == 0 else max(1.5, min(thr, 3.0 * float(np.median(err[inl]))))
        new = err < lim
        if new.sum() < cfg["min_vistas"]:
            break
        if (new == inl).all():
            break
        inl = new
    idx = np.nonzero(inl)[0]
    if len(idx) < cfg["min_vistas"]:
        return None, "menos de %d vistas consistentes (%d)" % (cfg["min_vistas"], len(idx))
    err = _view_errors(x, rs, ts, fs, xns).mean(axis=1)
    para = _max_angle_deg(rays[idx, 0], x[0], cs[idx])
    if para < cfg["paralaje_min_grados"]:
        return None, "paralaje insuficiente (%.2f grados)" % para
    return {"X": x, "inliers": [int(i) for i in idx], "err_vistas": [float(err[i]) for i in idx],
            "reproyeccion_px": float(err[idx].mean()), "paralaje_grados": para}, None


def mark_geometry(x):
    """Centre, mean side, planarity (max vertex distance to the best-fit plane) of 4 vertices."""
    centro = x.mean(axis=0)
    lados = [np.linalg.norm(x[k] - x[(k + 1) % 4]) for k in range(4)]
    _, _, vt = np.linalg.svd(x - centro)
    plan = float(np.abs((x - centro) @ vt[2]).max())
    return centro, float(np.mean(lados)), plan


# ----------------------------------------------------------------------------- scale and pairs

def _pair_distance(marks, a, b):
    if a in marks and b in marks:
        return float(np.linalg.norm(marks[a]["centro"] - marks[b]["centro"]))
    return None


def fit_scale(marks, pares):
    """Weighted least squares (weight 1/sigma^2, sigma = tolerance / distance) of the ratios nominal/measured over the pairs
    whose role is 'ajuste'. Returns dict(factor, n, residuo_rel_pct, por_par)."""
    rows = []
    for p in pares:
        d = _pair_distance(marks, int(p["a"]), int(p["b"]))
        if d is None or d <= 0:
            continue
        sig = float(p.get("tolerancia_m", 0.005)) / float(p["distancia_m"])
        rows.append((p, float(p["distancia_m"]) / d, 1.0 / sig ** 2))
    adj = [r for r in rows if r[0].get("rol") == "ajuste"]
    out = {"factor": None, "n": len(adj), "residuo_rel_pct": None,
           "razones_por_par": {"%d-%d" % (int(p["a"]), int(p["b"])): _num(r, 5) for p, r, _ in rows}}
    if not adj:
        return out
    w = np.array([r[2] for r in adj])
    r = np.array([r[1] for r in adj])
    f = float((w * r).sum() / w.sum())
    out["factor"] = f
    out["residuo_rel_pct"] = float(100.0 * np.sqrt((w * (r / f - 1.0) ** 2).sum() / w.sum()))
    return out


def pair_report(marks, pares, factor):
    out = []
    for p in pares:
        a, b = int(p["a"]), int(p["b"])
        d = _pair_distance(marks, a, b)
        e = {"a": a, "b": b, "nominal_m": float(p["distancia_m"]), "tolerancia_m": p.get("tolerancia_m"), "rol": p.get("rol", "informativo"),
             "medida_m": None, "error_mm": None, "error_pct": None}
        if d is not None:
            m = d * factor
            e["medida_m"] = _num(m, 5)
            e["error_mm"] = _num((m - e["nominal_m"]) * 1000.0, 2)
            e["error_pct"] = _num((m - e["nominal_m"]) / e["nominal_m"] * 100.0, 4)
            if e["tolerancia_m"] is not None:
                e["dentro_tolerancia"] = bool(abs(m - e["nominal_m"]) <= float(e["tolerancia_m"]))
        else:
            e["motivo"] = "falta la marca " + ("%d" % a if a not in marks else "%d" % b)
        out.append(e)
    return out


def line_report(marks, linea, factor):
    ids = [int(i) for i in linea.get("marcas", [])]
    if len(ids) < 3 or any(i not in marks for i in ids):
        return None
    tramos = [factor * float(np.linalg.norm(marks[ids[k]]["centro"] - marks[ids[k + 1]]["centro"])) for k in range(len(ids) - 1)]
    total = factor * float(np.linalg.norm(marks[ids[0]]["centro"] - marks[ids[-1]]["centro"]))
    out = {"marcas": ids, "tramos_m": [_num(t, 4) for t in tramos], "total_m": _num(total, 4),
           "razon_27_vs_suma": _num(total / sum(tramos), 5)}
    if linea.get("tramo_m"):
        out["tramos_error_mm"] = [_num((t - float(linea["tramo_m"])) * 1000.0, 2) for t in tramos]
    return out


# ----------------------------------------------------------------------------- georeference

def georeference(model, catalog, factor, cfg, fit_scale_free=False):
    """Robust rigid fit (scale already applied through `factor`) of the model camera centres to the drone GPS.
    Returns (info dict for metricas.json, R (3x3), t (3), s_extra) or (info, None, None, 1.0) when there is not enough GPS."""
    names, cen, enu_in = [], [], []
    lat0, lon0 = cfg["origen_enu"]["lat0"], cfg["origen_enu"]["lon0"]
    rows = []
    for im in model.images.values():
        r = catalog.get(im.name)
        if not r:
            continue
        lat, lon, alt = _float(r.get("lat")), _float(r.get("lon")), _float(r.get("alt"))
        if lat is None or lon is None:
            continue
        rows.append((im, r, lat, lon, alt if alt is not None else 0.0))
    if len(rows) < cfg["georef_min_fotos"]:
        return {"n_imagenes_gps": len(rows), "usado": False, "motivo": "menos de %d fotos con GPS" % cfg["georef_min_fotos"]}, None, None, 1.0
    alt0 = float(np.median([r[4] for r in rows]))
    lat = np.array([r[2] for r in rows]); lon = np.array([r[3] for r in rows]); alt = np.array([r[4] for r in rows])
    enu = georef.gps_to_enu(lat, lon, alt, lat0, lon0, alt0)
    src = np.stack([r[0].center() for r in rows]) * factor
    cam = np.array([r[1].get("camara", "?") for r in rows])
    ses = np.array([r[1].get("sesion") or "?" for r in rows])
    kw = dict(sigma_h=cfg["georef_sigma_h_m"], groups=cam, free_group_z=bool(cfg["z_offset_por_camara"]) and len(set(cam)) > 1)
    fit = georef.robust_fit(src, enu, fit_scale=fit_scale_free, **kw)
    if not fit["ok"]:
        return {"n_imagenes_gps": len(rows), "usado": False, "motivo": "el ajuste no convergio"}, None, None, 1.0
    free = fit if fit_scale_free else georef.robust_fit(src, enu, fit_scale=True, **kw)
    h = np.linalg.norm(fit["residuos"][:, :2], axis=1)
    inl = fit["inliers"]
    info = {
        "n_imagenes_gps": len(rows), "usado": True, "n_inliers": fit["n_inliers"],
        "residuo_h_mediana_m": _num(np.median(h), 3), "residuo_h_mediana_inliers_m": _num(np.median(h[inl]) if inl.any() else None, 3),
        "origen_enu": {"lat0": lat0, "lon0": lon0, "alt0_m": _num(alt0, 2)},
        "por_vuelo": georef.residual_stats(fit["residuos"], cam, inl),
        "por_sesion": georef.residual_stats(fit["residuos"], ses, inl),
        "dz_por_camara_m": {k: _num(v, 3) for k, v in fit["dz_grupo"].items()},
        "escala_libre_vs_fijada": _num(free["escala"], 5) if free["ok"] else None,
        "similitud": {"escala": _num(fit["escala"], 6), "R": np.round(fit["R"], 9).tolist(), "t": np.round(fit["t"], 4).tolist()},
    }
    return info, fit["R"], fit["t"], float(fit["escala"])


# ----------------------------------------------------------------------------- main evaluation

def evaluate(modelo, detecciones, control, catalogo, salida, cfg=None, corrida=None, sin_modelo_metrico=False, submodelos=None):
    """Run the whole evaluation; returns the metricas dict (also written to <salida>/metricas.json)."""
    t0 = time.time()
    cfg = dict(DEFAULTS, **(cfg or {}))
    os.makedirs(salida, exist_ok=True)
    corrida = corrida or os.path.basename(os.path.abspath(salida))
    catalog = load_catalog(catalogo)
    ctrl = load_control(control)
    avisos = []
    metricas = {"corrida": corrida, "estado": "ok"}

    try:
        model = colmap_io.read_model(modelo, with_points2d=False)
    except Exception as e:  # noqa: BLE001
        metricas.update(estado="modelo ilegible: %s" % e, fotos_catalogo=len(catalog) or None)
        _write_json(os.path.join(salida, "metricas.json"), metricas)
        _log("ERROR leyendo el modelo: %s" % e)
        return metricas
    parent = submodelos if isinstance(submodelos, dict) else sibling_counts(modelo)
    if parent is not None and os.path.basename(os.path.abspath(modelo)) in parent:
        parent[os.path.basename(os.path.abspath(modelo))] = len(model.images)
    metricas.update(model_stats(model, catalog, parent))
    _log("modelo: %d fotos registradas, %d puntos 3D" % (len(model.images), len(model.points3D)))

    # ---- detections -> views -> triangulation
    dets = {}
    if detecciones and os.path.isfile(detecciones):
        with open(detecciones, encoding="utf-8") as f:
            dets = json.load(f)
    else:
        avisos.append("no hay archivo de detecciones")
    name_to_image = {im.name: im for im in model.images.values()}
    if dets and not any(n in name_to_image for n in dets):
        avisos.append("ninguna imagen de las detecciones coincide con el modelo (nombres distintos?)")
    per_id = {}
    for name, lst in dets.items():
        for d in lst:
            per_id.setdefault(int(d["id"]), []).append((name, d))
    rng = np.random.default_rng(cfg["semilla"])
    marks, marks_info = {}, {}
    for mid in ctrl["ids"]:
        md = per_id.get(mid, [])
        views, skip = collect_views(md, name_to_image, model.cameras, cfg["min_lado_px"])
        info = {"detecciones": len(md), "vistas_utiles": len(views), "descartadas": {k: v for k, v in skip.items() if v}}
        res, why = triangulate_mark(views, cfg, rng) if views else (None, "sin vistas utiles")
        if res is None:
            info["estado"] = why
            marks_info[mid] = info
            continue
        centro, lado, plan = mark_geometry(res["X"])
        marks[mid] = {"centro": centro, "X": res["X"], "lado_modelo": lado, "planitud_modelo": plan,
                      "vistas": [views[i]["name"] for i in res["inliers"]], "err_vistas": res["err_vistas"]}
        info.update(estado="ok", vistas=len(res["inliers"]), reproyeccion_px=res["reproyeccion_px"], paralaje_grados=res["paralaje_grados"])
        marks_info[mid] = info
    _log("marcas triangulables: %s de %s" % (sorted(marks), ctrl["ids"]))

    # ---- scale
    sc = fit_scale(marks, ctrl["pares"])
    estado_marcas_ok = sc["factor"] is not None
    factor = sc["factor"] if estado_marcas_ok else 1.0
    escala = {"factor": _num(factor, 6) if estado_marcas_ok else None, "fuente": "marcas" if estado_marcas_ok else None,
              "n_pares_ajuste": sc["n"], "residuo_rel_pct": _num(sc["residuo_rel_pct"], 4), "razones_por_par": sc["razones_por_par"]}
    if not estado_marcas_ok:
        metricas["estado"] = "sin marcas suficientes"
        avisos.append("ningun par de ajuste con las dos marcas triangulables: la escala no sale de las marcas")

    # ---- georeference (needs the metric scale; if there are no marks, the scale is taken from the GPS as a fallback)
    geo_info, rot, tr, s_extra = {"n_imagenes_gps": 0, "usado": False, "motivo": "sin catalogo"}, None, None, 1.0
    if catalog:
        try:
            geo_info, rot, tr, s_extra = georeference(model, catalog, factor, cfg, fit_scale_free=not estado_marcas_ok)
        except Exception as e:  # noqa: BLE001
            geo_info = {"usado": False, "motivo": "error: %s" % e}
            avisos.append("georreferencia fallo: %s" % e)
    if not estado_marcas_ok and rot is not None:
        factor *= s_extra
        escala.update(factor=_num(factor, 6), fuente="gps (aproximada, sin marcas)")
        s_extra = 1.0
    if rot is not None:
        a_mat = s_extra * factor * rot                      # model -> ENU: x' = R (factor x) + t
        b_vec = tr
        marco = "enu"
    else:
        a_mat = factor * np.eye(3)
        b_vec = np.zeros(3)
        marco = "modelo escalado (sin georreferencia)"
    mat = np.hstack([a_mat, b_vec.reshape(3, 1)])

    # ---- reports with the final scale (distances are rotation invariant)
    pares = pair_report(marks, ctrl["pares"], factor)
    linea = line_report(marks, ctrl["linea27"], factor)
    lados = [factor * m["lado_modelo"] for m in marks.values()]
    if lados:
        escala["lado_marca_m"] = {"mediana": _num(np.median(lados), 5), "min": _num(min(lados), 5), "max": _num(max(lados), 5), "n": len(lados),
                                  "nominal": ctrl["lado_mm"] / 1000.0}
    marcas_out, marcas3d = {}, {}
    for mid, info in marks_info.items():
        m = marks.get(mid)
        if m is None:
            marcas_out[str(mid)] = info
            continue
        x_fin = m["X"] @ a_mat.T + b_vec
        marcas_out[str(mid)] = {
            "vistas": info["vistas"], "reproyeccion_px": _num(info["reproyeccion_px"], 3), "lado_m": _num(factor * m["lado_modelo"], 5),
            "planitud_m": _num(factor * m["planitud_modelo"], 5), "paralaje_grados": _num(info["paralaje_grados"], 2),
            "detecciones": info["detecciones"], "descartadas": info["descartadas"]}
        marcas3d[str(mid)] = {"centro": np.round(x_fin.mean(axis=0), 5).tolist(), "vertices": np.round(x_fin, 5).tolist(),
                              "lado_m": _num(factor * m["lado_modelo"], 5), "vistas": m["vistas"],
                              "error_vistas_px": [_num(e, 3) for e in m["err_vistas"]]}
    metricas.update(escala=escala, marcas=marcas_out, pares=pares, linea27=linea, georef=geo_info, marco=marco,
                    transformacion_3x4=np.round(mat, 9).tolist(), avisos=avisos)
    _write_json(os.path.join(salida, "marcas3d.json"), {"marco": marco, "factor_escala": _num(factor, 6), "marcas": marcas3d})

    # ---- metric model on disk
    if not sin_modelo_metrico:
        try:
            dst = os.path.join(salida, "modelo-metrico")
            colmap_io.transform_model(modelo, dst, mat)
            colmap_io.run_colmap(["model_converter", "--input_path", dst, "--output_path", dst, "--output_type", "TXT"])
            colmap_io.convert_model(dst, os.path.join(dst, "puntos.ply"), "PLY")
        except Exception as e:  # noqa: BLE001
            avisos.append("no se pudo escribir modelo-metrico: %s" % e)
            _log("AVISO: " + avisos[-1])
    metricas["segundos"] = round(time.time() - t0, 1)
    _write_json(os.path.join(salida, "metricas.json"), metricas)
    _log("estado=%s escala=%s lado mediano=%s" % (metricas["estado"], escala["factor"], escala.get("lado_marca_m", {}).get("mediana")))
    return metricas


def _write_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="metrica", description="Metrica de una reconstruccion")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("evaluar", help="escala por marcas, georreferencia y estadisticas de un modelo COLMAP")
    e.add_argument("--modelo", required=True, help="carpeta del sub-modelo mayor (bin o txt)")
    e.add_argument("--detecciones", required=True)
    e.add_argument("--control", required=True)
    e.add_argument("--catalogo", default=None)
    e.add_argument("--salida", required=True, help="corridas/<id>")
    e.add_argument("--corrida", default=None)
    e.add_argument("--config", default=None)
    e.add_argument("--sin-modelo-metrico", action="store_true", help="no escribir modelo-metrico/ (pruebas)")
    a = ap.parse_args(argv)
    cfg = load_config(a.config)
    m = evaluate(a.modelo, a.detecciones, a.control, a.catalogo, a.salida, cfg, a.corrida, a.sin_modelo_metrico)
    return 1 if str(m.get("estado", "")).startswith("modelo ilegible") else 0


if __name__ == "__main__":
    sys.exit(main())
