"""Pseudo-queries: hold out phone photos, re-localise them against the rest of the model and measure the pose error.

`pseudo evaluar --modelo DIR --db DB --catalogo C --salida corridas/<id> [--escala F] [--fotos DIR] [--config J]`

No remapping is done. With the COLMAP CLI only:
  1. pick the held-out photos (random ~`pseudo.fraccion` of the registered phone photos + `pseudo.pasadas_enteras` whole sessions);
  2. `image_deleter`      removes them from the model;
  3. `point_triangulator` re-triangulates the points with the remaining images (poses stay fixed) from the database matches;
  4. `image_registrator`  registers the held-out photos again from the same database matches;
  5. original pose (from the full model) vs. registered pose: position error and angle error.

The registrator may refine the poses of the images that were already registered; to keep that gauge drift out of the numbers the
registered model is aligned (similarity) onto the original one with the images that were NOT held out, and the drift is reported.

Writes `<salida>/pseudo.json` (schema in DISENO.md plus extra keys). It always writes it: if a COLMAP command fails the file carries
`estado` with the reason and the command returns 0, so a failure here never stops the pipeline.
"""
import argparse
import csv
import json
import os
import random
import shutil
import sys
import time

import numpy as np

from . import colmap_io

DEFAULTS = {
    "fraccion": 0.05,              # fraction of registered phone photos held out at random
    "pasadas_enteras": 2,          # whole sessions held out
    "semilla": 13,
    "camaras_telefono": ["15t", "s25", "johan"],
    "min_pasada": 10,              # a session needs at least this many registered photos to count as a "pasada"
    "umbral_pos": 0.5,             # a localisation counts as "good" below this position error (output units) ...
    "umbral_ang": 5.0,             # ... and this angle error (degrees)
}


def load_section(config_path, name, defaults):
    """Section `name` of a JSON config merged over `defaults` (missing file or section -> defaults)."""
    cfg = dict(defaults)
    if config_path and os.path.isfile(config_path):
        try:
            with open(config_path, encoding="utf-8") as f:
                cfg.update(json.load(f).get(name, {}) or {})
        except (OSError, ValueError):
            pass
    return cfg


def read_catalog(path):
    """image -> row dict from catalogo.csv (empty dict if the file is missing)."""
    rows = {}
    if path and os.path.isfile(path):
        with open(path, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                rows[r.get("imagen", "")] = r
    return rows


def camera_of(name, catalog):
    r = catalog.get(name)
    if r and r.get("camara"):
        return r["camara"]
    return name.split("/")[0] if "/" in name else ""


def choose_holdout(names, catalog, cfg):
    """Return {image name: ("aleatoria"|"pasada", session or "")} out of `names` (registered image names).

    Only photos of phone cameras are eligible. Whole sessions are chosen first (random, seed from config), then the random photos
    out of what is left, as a fraction of the eligible photos.
    """
    rng = random.Random(cfg["semilla"])
    phones = set(cfg["camaras_telefono"])
    eligible = sorted(n for n in names if camera_of(n, catalog) in phones)
    held = {}
    sessions = {}
    for n in eligible:
        s = (catalog.get(n) or {}).get("sesion") or ""
        if s:
            sessions.setdefault(s, []).append(n)
    candidates = sorted(s for s, v in sessions.items() if len(v) >= cfg["min_pasada"])
    rng.shuffle(candidates)
    for s in candidates[:int(cfg["pasadas_enteras"])]:
        for n in sessions[s]:
            held[n] = ("pasada", s)
    rest = [n for n in eligible if n not in held]
    k = int(round(cfg["fraccion"] * len(eligible)))
    k = min(max(k, 0), len(rest))
    for n in rng.sample(rest, k):
        held[n] = ("aleatoria", (catalog.get(n) or {}).get("sesion") or "")
    return held


def umeyama(src, dst):
    """Similarity (s, R, t) minimising |dst - (s R src + t)|; src, dst are (n, 3). Returns None if degenerate."""
    n = len(src)
    if n < 3:
        return None
    mu_s, mu_d = src.mean(0), dst.mean(0)
    xs, xd = src - mu_s, dst - mu_d
    var = (xs ** 2).sum() / n
    if var < 1e-18:
        return None
    u, d, vt = np.linalg.svd(xd.T @ xs / n)
    s_mat = np.eye(3)
    if np.linalg.det(u) * np.linalg.det(vt) < 0:
        s_mat[2, 2] = -1
    rot = u @ s_mat @ vt
    scale = float(np.trace(np.diag(d) @ s_mat) / var)
    return scale, rot, mu_d - scale * rot @ mu_s


def rotation_angle_deg(r):
    c = (np.trace(r) - 1.0) / 2.0
    return float(np.degrees(np.arccos(np.clip(c, -1.0, 1.0))))


def stats(values):
    """{mediana, p90, max} of a list (None values everywhere if empty)."""
    if not len(values):
        return {"mediana": None, "p90": None, "max": None}
    v = np.asarray(values, float)
    return {"mediana": round(float(np.median(v)), 4), "p90": round(float(np.percentile(v, 90)), 4),
            "max": round(float(v.max()), 4)}


def summarise(rows):
    """Counts and error statistics of a list of per-image rows."""
    loc = [r for r in rows if r["ubicada"]]
    return {"n_reservadas": len(rows), "n_ubicadas": len(loc),
            "pct_ubicadas": round(100.0 * len(loc) / len(rows), 2) if rows else None,
            "pct_bien": round(100.0 * sum(1 for r in loc if r["bien"]) / len(rows), 2) if rows else None,
            "error_pos_m": stats([r["error_pos_m"] for r in loc]),
            "error_ang_grados": stats([r["error_ang_grados"] for r in loc])}


def compare(original, registered, held, scale=1.0, cfg=None):
    """Compare registered vs original poses of the held-out images.

    original / registered: colmap_io.Model; held: {name: (tipo, sesion)}; scale: output units per model unit (metres per unit).
    Returns (rows, info) with one row per held-out image and the gauge-drift info of the alignment.
    """
    cfg = dict(DEFAULTS, **(cfg or {}))
    by_name = {im.name: im for im in registered.images.values()}
    orig_by_name = {im.name: im for im in original.images.values()}
    common = [im.name for im in original.images.values() if im.name in by_name and im.name not in held]
    info = {"n_comunes": len(common), "alineacion": "ninguna", "deriva_antes_m": None, "deriva_despues_m": None}
    sim = None
    if common:
        o = np.array([orig_by_name[n].center() for n in common])
        r = np.array([by_name[n].center() for n in common])
        info["deriva_antes_m"] = round(float(np.median(np.linalg.norm(o - r, axis=1))) * scale, 6)
        sim = umeyama(r, o)
        if sim is not None:
            s, rot, t = sim
            res = np.linalg.norm(o - (s * (rot @ r.T).T + t), axis=1)
            info.update(alineacion="similitud", escala_alineacion=round(s, 8),
                        deriva_despues_m=round(float(np.median(res)) * scale, 6))
    rows = []
    for name in sorted(held):
        tipo, ses = held[name]
        row = {"imagen": name, "tipo": tipo, "sesion": ses, "ubicada": False, "error_pos_m": None, "error_ang_grados": None,
               "bien": False}
        o_im, r_im = orig_by_name.get(name), by_name.get(name)
        if o_im is not None and r_im is not None:
            c_new, r_new = r_im.center(), r_im.R()
            if sim is not None:
                s, rot, t = sim
                c_new = s * rot @ c_new + t
                r_new = r_new @ rot.T          # world->camera rotation expressed in the original world frame
            row["ubicada"] = True
            row["error_pos_m"] = round(float(np.linalg.norm(c_new - o_im.center())) * scale, 5)
            row["error_ang_grados"] = round(rotation_angle_deg(o_im.R() @ r_new.T), 4)
            row["bien"] = bool(row["error_pos_m"] <= cfg["umbral_pos"] and row["error_ang_grados"] <= cfg["umbral_ang"])
        rows.append(row)
    return rows, info


def build_result(rows, info, catalog, scale, extra=None):
    """Assemble the pseudo.json dict (without `estado`)."""
    for r in rows:
        r["camara"] = camera_of(r["imagen"], catalog)
    out = summarise(rows)
    out["por_camara"] = {c: summarise([r for r in rows if r["camara"] == c]) for c in sorted({r["camara"] for r in rows})}
    out["por_tipo"] = {t: summarise([r for r in rows if r["tipo"] == t]) for t in ("aleatoria", "pasada")
                       if any(r["tipo"] == t for r in rows)}
    out["unidad_error"] = "m" if scale != 1.0 else "unidades del modelo (m si el modelo es metrico)"
    out["escala_aplicada"] = scale
    out["alineacion"] = info
    out["detalle"] = rows
    if extra:
        out.update(extra)
    return out


def write_json(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def evaluate(modelo, db, catalogo, salida, config=None, escala=1.0, fotos=None, conservar=False, forzar=False):
    """Run the whole pseudo-query evaluation; returns the pseudo.json dict (also written to disk)."""
    cfg = load_section(config, "pseudo", DEFAULTS)
    out_json = os.path.join(salida, "pseudo.json")
    if not forzar and os.path.isfile(out_json):
        try:
            with open(out_json, encoding="utf-8") as f:
                prev = json.load(f)
            if prev.get("estado") == "ok":
                print("pseudo: ya estaba hecho (%s), nada que hacer (use --forzar para repetir)" % out_json)
                return prev
        except (OSError, ValueError):
            pass
    os.makedirs(salida, exist_ok=True)
    work = os.path.join(salida, "pseudo-trabajo")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    log = os.path.join(salida, "pseudo.log")
    t0 = time.time()
    result = {"estado": "ok", "n_reservadas": 0, "n_ubicadas": 0, "pct_ubicadas": None}

    def fail(msg):
        print("pseudo: " + msg)
        result["estado"] = msg
        result["segundos"] = round(time.time() - t0, 1)
        write_json(out_json, result)
        return result

    try:
        catalog = read_catalog(catalogo)
        original = colmap_io.read_model(modelo, with_points2d=False)
        names = [im.name for im in original.images.values()]
        held = choose_holdout(names, catalog, cfg)
        if not held:
            return fail("sin_reservadas: el modelo no tiene fotos de telefono registradas (camaras %s)"
                        % ",".join(cfg["camaras_telefono"]))
        print("pseudo: %d fotos reservadas de %d registradas" % (len(held), len(names)))
        names_file = os.path.join(work, "reservadas.txt")
        with open(names_file, "w", encoding="utf-8") as f:
            f.write("\n".join(sorted(held)) + "\n")
        d_del, d_tri, d_reg = (os.path.join(work, x) for x in ("sin-reservadas", "triangulado", "registrado"))
        for d in (d_del, d_tri, d_reg):
            os.makedirs(d)
        image_path = fotos or os.path.join(work, "sin-fotos")
        os.makedirs(image_path, exist_ok=True)
        steps = [
            ("image_deleter", d_del, ["image_deleter", "--input_path", modelo, "--output_path", d_del,
                               "--image_names_path", names_file]),
            # image_path is mandatory in 4.2.1 even without colours; without real photos disable colour extraction
            ("point_triangulator", d_tri, ["point_triangulator", "--database_path", db, "--image_path", image_path,
                                    "--input_path", d_del, "--output_path", d_tri]
             + ([] if fotos else ["--Mapper.extract_colors", "0"])),
            ("image_registrator", d_reg, ["image_registrator", "--database_path", db, "--input_path", d_tri,
                                   "--output_path", d_reg]),
        ]
        for label, out_dir, args in steps:
            p = colmap_io.run_colmap(args, log_path=log, check=False)
            if p.returncode != 0 or not os.path.isfile(os.path.join(out_dir, "images.bin")):
                return fail("fallo_%s: codigo %d (ver pseudo.log)" % (label, p.returncode))
        registered = colmap_io.read_model(d_reg, with_points2d=False)
        rows, info = compare(original, registered, held, scale=escala, cfg=cfg)
        result = build_result(rows, info, catalog, escala,
                              {"estado": "ok", "semilla": cfg["semilla"], "n_registradas_modelo": len(names),
                               "segundos": round(time.time() - t0, 1)})
    except Exception as e:  # never break the pipeline for an evaluation problem
        return fail("error: %s: %s" % (type(e).__name__, e))
    write_json(out_json, result)
    if not conservar:
        shutil.rmtree(work, ignore_errors=True)
    print("pseudo: %d/%d ubicadas (%.1f %%), error de posicion mediano %s, p90 %s"
          % (result["n_ubicadas"], result["n_reservadas"], result["pct_ubicadas"],
             result["error_pos_m"]["mediana"], result["error_pos_m"]["p90"]))
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pseudo", description="Pseudo-consultas sin remapear")
    sub = ap.add_subparsers(dest="cmd", required=True)
    ev = sub.add_parser("evaluar", help="reserva fotos de telefono, las vuelve a ubicar y mide el error")
    ev.add_argument("--modelo", required=True, help="carpeta del modelo COLMAP (BIN o TXT; mejor el modelo-metrico)")
    ev.add_argument("--db", required=True, help="base de datos COLMAP con las correspondencias")
    ev.add_argument("--catalogo", default="", help="catalogo.csv (camara y sesion de cada foto)")
    ev.add_argument("--salida", required=True, help="carpeta de la corrida (aqui se escribe pseudo.json)")
    ev.add_argument("--config", default="", help="config/campus.json (seccion pseudo)")
    ev.add_argument("--escala", type=float, default=1.0, help="metros por unidad del modelo (1 si ya es metrico)")
    ev.add_argument("--fotos", default="", help="carpeta fotos/ (solo para colorear puntos; opcional)")
    ev.add_argument("--conservar", action="store_true", help="no borrar la carpeta de trabajo pseudo-trabajo")
    ev.add_argument("--forzar", action="store_true", help="repetir aunque pseudo.json ya este en estado ok")
    a = ap.parse_args(argv)
    evaluate(a.modelo, a.db, a.catalogo, a.salida, a.config or None, a.escala, a.fotos or None, a.conservar, a.forzar)
    return 0


if __name__ == "__main__":
    sys.exit(main())
