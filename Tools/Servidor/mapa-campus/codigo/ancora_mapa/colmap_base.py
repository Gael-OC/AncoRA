"""Build a COLMAP 4.2.1 database from learned features + LightGlue matches (CLI only: no pycolmap).

  colmap_base importar --run ID --features F.h5 --matches M.h5 --catalogo C --fotos DIR --db trabajo/<run>/database.db
                       [--config campus.json] [--bloque-pares 25000] [--hilos N]

Steps (each one resumable; a `<db>.estado.json` records what is done):
 1. `colmap feature_importer` with one text file per image ("N 128" then "x y 1 0 <128 zeros>"): COLMAP only needs the keypoints, so the
    descriptors are zeros (it insists on SIFT-sized descriptors). Cameras: one per folder (OPENCV); EXIF GPS (drone) becomes a pose prior
    automatically (table pose_priors).  Keypoint coordinates are already in COLMAP convention (see extraer.py).
 2. `colmap matches_importer --match_type raw` in shards of pairs: every shard is verified geometrically (RANSAC, TwoViewGeometry options
    from config section colmap_base) and written to `matches` / `two_view_geometries`.
Result: database.db ready for `colmap global_mapper` / `colmap mapper`. Prints how many pairs ended verified.
"""
import argparse
import json
import os
import shutil
import sqlite3
import sys
import time

import numpy as np

from .aprendidos_comun import cargar_config, escribir_json_atomico, es_dron, leer_catalogo, log as _log
from .colmap_io import run_colmap

MODULO = "colmap_base"
DEFECTOS = {"camera_model": "OPENCV", "max_error": 4.0, "min_num_inliers": 15, "confidence": 0.999, "min_inlier_ratio": 0.0,
            "bloque_pares": 25000}
ZEROS128 = " ".join(["0"] * 128)


def log(msg):
    _log(MODULO, msg)


def pair_id(a, b):
    """COLMAP pair id of two image ids (a != b)."""
    if a > b:
        a, b = b, a
    return a * 2147483647 + b


def escribir_txt_features(h5, nombres, carpeta):
    """One text file per image under `carpeta` (<name>.txt, nested by camera folder)."""
    from .extraer import leer_imagen
    n_kp = {}
    for n in nombres:
        kp, _, _, _ = leer_imagen(h5, n)
        ruta = os.path.join(carpeta, *n.split("/")) + ".txt"
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "w") as f:
            f.write("%d 128\n" % len(kp))
            if len(kp):
                f.write("\n".join("%.4f %.4f 1 0 %s" % (x, y, ZEROS128) for x, y in kp.astype(np.float64)) + "\n")
        n_kp[n] = len(kp)
    return n_kp


def ids_por_nombre(db):
    con = sqlite3.connect(db)
    try:
        return {n: i for i, n in con.execute("select image_id, name from images")}
    finally:
        con.close()


def contar_verificados(db):
    con = sqlite3.connect(db)
    try:
        tot = con.execute("select count(*) from two_view_geometries").fetchone()[0]
        ver = con.execute("select count(*) from two_view_geometries where rows > 0").fetchone()[0]
        raw = con.execute("select count(*) from matches").fetchone()[0]
        return {"pares_con_matches": raw, "pares_en_geometria": tot, "pares_verificados": ver}
    finally:
        con.close()


def opciones_verificacion(cfg):
    return ["--TwoViewGeometry.max_error", cfg["max_error"], "--TwoViewGeometry.min_num_inliers", cfg["min_num_inliers"],
            "--TwoViewGeometry.confidence", cfg["confidence"], "--TwoViewGeometry.min_inlier_ratio", cfg["min_inlier_ratio"]]


def importar_pares_raw(db, ruta_lista, cfg, log_path, hilos=None):
    """One `matches_importer --match_type raw` call (does the geometric verification)."""
    args = ["matches_importer", "--database_path", db, "--match_list_path", ruta_lista, "--match_type", "raw",
            "--FeatureMatching.use_gpu", 0] + opciones_verificacion(cfg)
    if hilos:
        args += ["--FeatureMatching.num_threads", hilos]
    run_colmap(args, log_path=log_path)


def escribir_lista_raw(ruta, bloque):
    """bloque = iterable of (name_a, name_b, indices Mx2). Format: 'a b' line, M lines 'i j', blank line."""
    with open(ruta, "w") as f:
        for a, b, m in bloque:
            if len(m) == 0:
                continue
            f.write("%s %s\n" % (a, b))
            f.write("\n".join("%d %d" % (i, j) for i, j in m.tolist()) + "\n\n")


def importar(args):
    import h5py
    from .emparejar import MatchesH5
    cfg = cargar_config(args.config, "colmap_base", DEFECTOS)
    if args.bloque_pares:
        cfg["bloque_pares"] = args.bloque_pares
    db = os.path.abspath(args.db)
    carpeta = os.path.dirname(db)
    os.makedirs(carpeta, exist_ok=True)
    estado_ruta = db + ".estado.json"
    estado = json.load(open(estado_ruta)) if os.path.exists(estado_ruta) else {}
    logc = os.path.join(carpeta, "colmap_base.log")
    cat = {r["imagen"]: r for r in leer_catalogo(args.catalogo)}
    mt = MatchesH5(args.matches)
    t0 = time.time()

    with h5py.File(args.features, "r") as h5:
        nombres = [n for n in cat if n in h5 and h5[n].attrs.get("ok", 0)]
        faltan = [n for n in mt.imagenes if n not in nombres]
        if faltan:
            log("ERROR: %d imagenes de matches.h5 no estan en features.h5/catalogo (p.ej. %s)" % (len(faltan), faltan[0]))
            return 2
        # 1. features + cameras + pose priors
        if not estado.get("features"):
            for p in (db, db + "-wal", db + "-shm"):
                if os.path.exists(p):
                    os.remove(p)
            txt = os.path.join(carpeta, "features_txt")
            shutil.rmtree(txt, ignore_errors=True)
            log("escribiendo puntos de %d imagenes como texto para COLMAP..." % len(nombres))
            n_kp = escribir_txt_features(h5, nombres, txt)
            lista = os.path.join(carpeta, "lista_imagenes.txt")
            with open(lista, "w") as f:
                f.write("\n".join(nombres) + "\n")
            run_colmap(["feature_importer", "--database_path", db, "--image_path", args.fotos, "--import_path", txt,
                        "--image_list_path", lista, "--ImageReader.single_camera_per_folder", 1,
                        "--ImageReader.camera_model", cfg["camera_model"]], log_path=logc)
            shutil.rmtree(txt, ignore_errors=True)
            ids = ids_por_nombre(db)
            if len(ids) != len(nombres):
                log("ERROR: COLMAP importo %d imagenes de %d (ver %s)" % (len(ids), len(nombres), logc))
                return 3
            estado.update({"features": True, "n_imagenes": len(ids), "puntos_medios": float(np.mean(list(n_kp.values())))})
            escribir_json_atomico(estado_ruta, estado)
            log("base creada: %d imagenes, %.0f puntos por imagen" % (len(ids), estado["puntos_medios"]))
        else:
            log("features ya importadas")

    # 2. matches in shards
    n_par = len(mt.n)
    bloque = int(cfg["bloque_pares"])
    hechos = int(estado.get("pares_importados", 0))
    while hechos < n_par:
        fin = min(hechos + bloque, n_par)
        lista = os.path.join(carpeta, "pares_raw.txt")
        escribir_lista_raw(lista, ((*mt.par(i), mt.get(i)[0]) for i in range(hechos, fin)))
        if os.path.getsize(lista) > 0:
            importar_pares_raw(db, lista, cfg, logc, args.hilos)
        os.remove(lista)
        hechos = fin
        estado["pares_importados"] = hechos
        escribir_json_atomico(estado_ruta, estado)
        log("pares importados y verificados: %d/%d (%s)" % (hechos, n_par, time.strftime("%H:%M:%S")))
    mt.close()
    st = contar_verificados(db)
    estado.update(st)
    estado["listo"] = True
    escribir_json_atomico(estado_ruta, estado)
    con = sqlite3.connect(db)
    n_gps = con.execute("select count(*) from pose_priors where coordinate_system >= 0").fetchone()[0]
    con.close()
    log("listo en %.0f s: %d pares con correspondencias, %d verificados geometricamente, %d imagenes con GPS (pose prior)" %
        (time.time() - t0, st["pares_con_matches"], st["pares_verificados"], n_gps))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="colmap_base", description="Base COLMAP desde puntos y correspondencias aprendidos.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("importar")
    c.add_argument("--run", default="", help="id de la corrida (solo para los mensajes)")
    c.add_argument("--features", required=True)
    c.add_argument("--matches", required=True)
    c.add_argument("--catalogo", required=True)
    c.add_argument("--fotos", required=True)
    c.add_argument("--db", required=True)
    c.add_argument("--config", default=None)
    c.add_argument("--bloque-pares", type=int, default=0, dest="bloque_pares")
    c.add_argument("--hilos", type=int, default=0)
    args = ap.parse_args(argv)
    return importar(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
