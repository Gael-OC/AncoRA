"""Rank the runs of `corridas/` and export the best one to `final/`.

`elegir correr --corridas $OUT/corridas --salida $OUT/final [--config J]`

Reads `corridas/<id>/metricas.json` (written by `metrica`) and `corridas/<id>/pseudo.json` (written by `pseudo`); both may be missing
or partial, and a run folder may be empty (the run did not finish): it is listed as "sin resultados" and cannot win.

Ranking formula (all terms are "goodness" values in [0, 1], missing data counts as 0, weights come from config `elegir.pesos`):

    puntaje = 100 * sum(peso_i * bondad_i) / sum(peso_i)

    registradas_mayor   bondad = pct_mayor / 100                      (photos in the single largest component, % of the catalogue)
    pseudo_ubicadas     bondad = pct_ubicadas / 100                   (held-out phone photos that were re-localised)
    error_comprobacion  bondad = max(0, 1 - e / ref)                  e = mean error in % of the CHECK marker pairs (never fitted), ref = 2 %
    residuo_escala      bondad = max(0, 1 - r / ref)                  r = relative residual of the scale fit in %, ref = 1 %
    reproyeccion        bondad = max(0, 1 - px / ref)                 mean reprojection error in px, ref = 2 px
    pseudo_error_pos    bondad = max(0, 1 - m / ref)                  median position error of the pseudo-queries, ref = 1 m

Eligibility: a run can win only if it has a model (`estado` ok and a registered component) AND enough check pairs
(`elegir.min_pares_comprobacion`, default 2, each with a measured length). A run without enough markers wins only if it is the only
run with a model; if no run has enough markers the best-scored run with a model is taken and the warning goes to `ranking.json`.
Ties are broken by % in the largest component, then by name.
"""
import argparse
import csv
import json
import os
import shutil
import sys

import numpy as np

from . import colmap_io
from .pseudo import load_section, write_json

DEFAULTS = {
    "pesos": {"registradas_mayor": 3.0, "pseudo_ubicadas": 3.0, "error_comprobacion": 3.0,
              "residuo_escala": 1.0, "reproyeccion": 1.0, "pseudo_error_pos": 1.0},
    "referencias": {"error_comprobacion_pct": 2.0, "residuo_escala_pct": 1.0, "reproyeccion_px": 2.0, "pseudo_error_pos_m": 1.0},
    "min_pares_comprobacion": 2,
}

FORMULA = ("puntaje = 100 * sum(peso_i * bondad_i) / sum(peso_i); bondad en [0,1], dato faltante = 0. "
           "registradas_mayor = pct_mayor/100; pseudo_ubicadas = pct_ubicadas/100; "
           "error_comprobacion = max(0, 1 - error_medio_pct / ref); residuo_escala = max(0, 1 - residuo_pct / ref); "
           "reproyeccion = max(0, 1 - px / ref); pseudo_error_pos = max(0, 1 - mediana_m / ref). "
           "Solo puede ganar una corrida con modelo y con pares de comprobacion suficientes (salvo que sea la unica con modelo).")


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def num(v):
    """float(v) or None for anything that is not a finite number."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if np.isfinite(f) else None


def get(d, *path):
    for k in path:
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


def check_pairs(metricas):
    """Pairs of role comprobacion (accents / case tolerant) that have a measured error."""
    out = []
    for p in (metricas or {}).get("pares") or []:
        rol = str(p.get("rol", "")).lower().replace("ó", "o")
        if rol.startswith("comprob") and num(p.get("error_pct")) is not None:
            out.append(p)
    return out


def summarise_run(run_id, folder):
    """One flat row of the table for a run folder."""
    m = read_json(os.path.join(folder, "metricas.json"))
    ps = read_json(os.path.join(folder, "pseudo.json"))
    row = {"corrida": run_id, "carpeta": folder, "tiene_metricas": m is not None, "tiene_pseudo": ps is not None,
           "tiene_modelo_metrico": os.path.isdir(os.path.join(folder, "modelo-metrico")),
           "estado": (m or {}).get("estado", "sin resultados" if m is None else "ok")}
    reg = (m or {}).get("registradas") or {}
    row["pct_mayor"] = num(reg.get("pct_mayor"))
    row["registradas_mayor"] = reg.get("mayor")
    row["registradas_total"] = reg.get("total")
    row["reproyeccion_px"] = num((m or {}).get("reproyeccion_px"))
    row["puntos3d"] = (m or {}).get("puntos3d")
    row["track_medio"] = num((m or {}).get("track_medio"))
    row["escala_factor"] = num(get(m, "escala", "factor"))
    row["residuo_escala_pct"] = num(get(m, "escala", "residuo_rel_pct"))
    row["residuo_georef_m"] = num(get(m, "georef", "residuo_h_mediana_m"))
    pairs = check_pairs(m)
    row["n_pares_comprobacion"] = len(pairs)
    row["error_comprobacion_pct"] = float(np.mean([abs(num(p["error_pct"])) for p in pairs])) if pairs else None
    row["error_comprobacion_max_mm"] = max([abs(num(p.get("error_mm")) or 0.0) for p in pairs]) if pairs else None
    row["pseudo_estado"] = (ps or {}).get("estado") if ps else None
    ok = ps is not None and ps.get("estado", "ok") == "ok"
    row["pseudo_pct_ubicadas"] = num(ps.get("pct_ubicadas")) if ok else None
    row["pseudo_error_pos_mediana_m"] = num(get(ps, "error_pos_m", "mediana")) if ok else None
    row["pseudo_error_pos_p90_m"] = num(get(ps, "error_pos_m", "p90")) if ok else None
    # `metrica` writes estado "sin marcas suficientes" when the model is fine but the scale could not be fitted
    state = str(row["estado"]).lower()
    row["tiene_modelo"] = bool(m is not None and (state in ("ok", "listo") or state.startswith("sin marcas"))
                               and (num(row["registradas_mayor"]) or 0) > 0)
    return row


def goodness(row, cfg):
    """Per-term goodness in [0, 1] of one row (missing data -> 0)."""
    ref = cfg["referencias"]

    def lin(value, r):
        return 0.0 if value is None else float(max(0.0, 1.0 - value / r))

    return {
        "registradas_mayor": 0.0 if row["pct_mayor"] is None else float(np.clip(row["pct_mayor"] / 100.0, 0, 1)),
        "pseudo_ubicadas": 0.0 if row["pseudo_pct_ubicadas"] is None else float(np.clip(row["pseudo_pct_ubicadas"] / 100.0, 0, 1)),
        "error_comprobacion": lin(row["error_comprobacion_pct"], ref["error_comprobacion_pct"]),
        "residuo_escala": lin(row["residuo_escala_pct"], ref["residuo_escala_pct"]),
        "reproyeccion": lin(row["reproyeccion_px"], ref["reproyeccion_px"]),
        "pseudo_error_pos": lin(row["pseudo_error_pos_mediana_m"], ref["pseudo_error_pos_m"]),
    }


def rank(rows, cfg):
    """Fill `bondad`, `puntaje`, `elegible` in every row and return (winner id or None, warnings)."""
    pesos = cfg["pesos"]
    total_w = sum(float(w) for w in pesos.values()) or 1.0
    for r in rows:
        r["bondad"] = {k: round(v, 4) for k, v in goodness(r, cfg).items()}
        r["puntaje"] = round(100.0 * sum(float(pesos.get(k, 0)) * v for k, v in r["bondad"].items()) / total_w, 3)
        r["marcas_suficientes"] = (r["n_pares_comprobacion"] >= int(cfg["min_pares_comprobacion"])
                                   and not str(r["estado"]).lower().startswith("sin marcas"))
        r["elegible"] = bool(r["tiene_modelo"] and r["marcas_suficientes"])
    warnings = []

    def best(cands):
        return sorted(cands, key=lambda r: (-r["puntaje"], -(r["pct_mayor"] or 0), r["corrida"]))[0]["corrida"]

    with_model = [r for r in rows if r["tiene_modelo"]]
    eligible = [r for r in rows if r["elegible"]]
    if eligible:
        winner = best(eligible)
    elif with_model:
        winner = best(with_model)
        if len(with_model) > 1:
            warnings.append("Ninguna corrida tiene pares de comprobacion suficientes: se eligio la de mayor puntaje "
                            "sin poder verificar su escala con las marcas.")
        else:
            warnings.append("La unica corrida con modelo no tiene pares de comprobacion suficientes: escala sin verificar.")
    else:
        winner = None
        warnings.append("Ninguna corrida produjo un modelo utilizable.")
    if winner and len(eligible) < len(with_model):
        skipped = [r["corrida"] for r in with_model if not r["elegible"]]
        if eligible:
            warnings.append("No pueden ganar por falta de marcas suficientes: " + ", ".join(skipped))
    return winner, warnings


def list_runs(corridas):
    """{run id: folder} of every sub-folder of `corridas`."""
    if not os.path.isdir(corridas):
        return {}
    return {d: os.path.join(corridas, d) for d in sorted(os.listdir(corridas)) if os.path.isdir(os.path.join(corridas, d))}


def has_model_files(folder):
    return os.path.isdir(folder) and any(os.path.isfile(os.path.join(folder, n)) for n in ("images.bin", "images.txt"))


def export_final(row, salida, cfg_enu):
    """Copy the winner's artefacts to `salida`; returns the list of notes about what could not be done."""
    notes = []
    src_run = row["carpeta"]
    os.makedirs(salida, exist_ok=True)
    metric = os.path.join(src_run, "modelo-metrico")
    is_metric = has_model_files(metric)
    src_model = metric if is_metric else os.path.join(src_run, "modelo")
    if not is_metric:
        notes.append("La corrida no tiene modelo-metrico: se exporta el modelo sin escalar (coordenadas arbitrarias, NO en metros).")
    dst_bin = os.path.join(salida, "modelo-metrico")
    if has_model_files(src_model):
        shutil.rmtree(dst_bin, ignore_errors=True)
        shutil.copytree(src_model, dst_bin)
        txt_ready = os.path.isfile(os.path.join(dst_bin, "images.txt"))
        bin_ready = os.path.isfile(os.path.join(dst_bin, "images.bin"))
        try:
            if bin_ready and not txt_ready:
                colmap_io.convert_model(dst_bin, os.path.join(salida, "modelo-metrico-txt"), "TXT")
            elif txt_ready and not bin_ready:
                colmap_io.convert_model(dst_bin, dst_bin, "BIN")
        except Exception as e:
            notes.append("No se pudo convertir el modelo BIN<->TXT: %s" % e)
        try:
            colmap_io.convert_model(dst_bin, os.path.join(salida, "puntos.ply"), "PLY")
        except Exception as e:
            notes.append("No se pudo escribir puntos.ply: %s" % e)
        try:
            write_cameras_csv(colmap_io.read_model(dst_bin, with_points2d=False), os.path.join(salida, "camaras.csv"))
        except Exception as e:
            notes.append("No se pudo escribir camaras.csv: %s" % e)
    else:
        notes.append("La corrida elegida no trae archivos de modelo (%s)." % src_model)
    for name in ("marcas3d.json", "metricas.json", "pseudo.json"):
        p = os.path.join(src_run, name)
        if os.path.isfile(p):
            shutil.copy2(p, os.path.join(salida, name))
        else:
            notes.append("Falta %s en la corrida elegida." % name)
    return notes, is_metric


def write_cameras_csv(model, path):
    """imagen, camara, x y z (camera centre in the model frame) and qw qx qy qz (COLMAP world->camera rotation)."""
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["imagen", "camara", "x", "y", "z", "qw", "qx", "qy", "qz"])
        for im in sorted(model.images.values(), key=lambda i: i.name):
            c = im.center()
            q = im.qvec / np.linalg.norm(im.qvec)
            w.writerow([im.name, im.name.split("/")[0], "%.5f" % c[0], "%.5f" % c[1], "%.5f" % c[2]]
                       + ["%.8f" % v for v in q])


def fmt(v, nd=2, suf=""):
    return "n/d" if v is None else "%.*f%s" % (nd, v, suf)


def write_readme(path, row, winner, table, warnings, notes, is_metric, cfg_enu, georef):
    L = ["MAPA DEL CAMPUS - RESULTADO FINAL", "=" * 34, ""]
    if winner is None:
        L += ["No hay corrida elegida: ninguna produjo un modelo utilizable.", ""]
        for w in warnings:
            L.append("- " + w)
    else:
        L += ["Corrida elegida: %s (puntaje %.1f de 100)." % (winner, row["puntaje"]), "", "Por qué:"]
        L.append("- Fotos registradas en el mayor componente: %s %%." % fmt(row["pct_mayor"], 1))
        L.append("- Pseudo-consultas ubicadas: %s %% (error de posición mediano %s m)."
                 % (fmt(row["pseudo_pct_ubicadas"], 1), fmt(row["pseudo_error_pos_mediana_m"], 3)))
        L.append("- Error medio de las marcas de comprobación: %s %% (%d pares; nunca entraron al ajuste de escala)."
                 % (fmt(row["error_comprobacion_pct"], 2), row["n_pares_comprobacion"]))
        L.append("- Residuo del ajuste de escala: %s %%; error de reproyección: %s px." % (
            fmt(row["residuo_escala_pct"], 2), fmt(row["reproyeccion_px"], 2)))
        others = [r for r in table if r["corrida"] != winner]
        if others:
            L.append("- Las otras corridas (puntaje): " + ", ".join(
                "%s %.1f%s" % (r["corrida"], r["puntaje"], "" if r["tiene_modelo"] else " (sin modelo)") for r in others) + ".")
        L += ["", "Marco de coordenadas:"]
        if is_metric:
            lat0, lon0 = cfg_enu.get("lat0"), cfg_enu.get("lon0")
            origen = ("lat0 = %s, lon0 = %s" % (lat0, lon0)) if lat0 is not None else "el indicado en `origen_enu` de config/campus.json"
            L.append("- ENU local en METROS (x = este, y = norte, z = arriba) con origen en %s (altura 0 = elipsoide del GPS)." % origen)
            if georef is None:
                L.append("- OJO: esta corrida no informo georreferencia con el GPS del dron; la escala es métrica (marcas) "
                         "pero la orientación puede no ser ENU.")
        else:
            L.append("- OJO: modelo SIN escalar ni georreferenciar (coordenadas arbitrarias).")
        L += ["- camaras.csv: imagen, cámara, x y z = centro de la cámara en ese marco (m), qw qx qy qz = rotación COLMAP mundo→cámara.",
              "- modelo-metrico/ = modelo COLMAP binario; modelo-metrico-txt/ = el mismo en texto; puntos.ply = nube de puntos dispersa.",
              "- marcas3d.json = las 12 marcas ArUco trianguladas (esquinas en el mismo marco).",
              "- metricas.json y pseudo.json = las métricas de la corrida elegida; ranking.json (en la carpeta anterior) = todas."]
        if warnings:
            L += ["", "Advertencias:"] + ["- " + w for w in warnings]
    if notes:
        L += ["", "Notas de la exportación:"] + ["- " + n for n in notes]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def elegir(corridas, salida, config=None):
    cfg = load_section(config, "elegir", DEFAULTS)
    cfg["pesos"] = dict(DEFAULTS["pesos"], **(cfg.get("pesos") or {}))
    cfg["referencias"] = dict(DEFAULTS["referencias"], **(cfg.get("referencias") or {}))
    enu = load_section(config, "origen_enu", {})
    rows = [summarise_run(i, f) for i, f in list_runs(corridas).items()]
    winner, warnings = rank(rows, cfg)
    rows.sort(key=lambda r: (-(r["puntaje"] if r["tiene_modelo"] else -1), r["corrida"]))
    notes, is_metric, row = [], False, None
    os.makedirs(salida, exist_ok=True)
    if winner:
        row = next(r for r in rows if r["corrida"] == winner)
        notes, is_metric = export_final(row, salida, enu)
        georef = get(read_json(os.path.join(row["carpeta"], "metricas.json")), "georef", "similitud")
    else:
        georef = None
    write_readme(os.path.join(salida, "LEEME-final.txt"), row, winner, rows, warnings, notes, is_metric, enu, georef)
    ranking = {"formula": FORMULA, "pesos": cfg["pesos"], "referencias": cfg["referencias"],
               "min_pares_comprobacion": cfg["min_pares_comprobacion"], "elegida": winner,
               "advertencias": warnings, "notas_exportacion": notes,
               "tabla": [{k: v for k, v in r.items() if k != "carpeta"} for r in rows]}
    write_json(os.path.join(os.path.dirname(os.path.abspath(salida)), "ranking.json"), ranking)
    write_json(os.path.join(salida, "ranking.json"), ranking)
    return ranking


def main(argv=None):
    ap = argparse.ArgumentParser(prog="elegir", description="Elegir la mejor corrida y exportar final/")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("correr", help="tabla, ranking y exportacion de la elegida")
    c.add_argument("--corridas", required=True, help="carpeta $OUT/corridas")
    c.add_argument("--salida", required=True, help="carpeta $OUT/final")
    c.add_argument("--config", default="", help="config/campus.json (secciones elegir y origen_enu)")
    a = ap.parse_args(argv)
    r = elegir(a.corridas, a.salida, a.config or None)
    print("elegir: %d corridas, elegida: %s" % (len(r["tabla"]), r["elegida"] or "ninguna"))
    for w in r["advertencias"]:
        print("elegir: aviso: " + w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
