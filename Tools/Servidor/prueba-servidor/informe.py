#!/usr/bin/env python3
"""Build informe.md and metricas.json from COLMAP TXT models (standard library only).

Usage: informe.py <carpeta_salida>
Expected layout under <carpeta_salida>:
  entrada-sha256.txt            one line per photo ("<sha>  <path>")
  tiempos.tsv                   paso, inicio, fin, segundos, estado
  modelos/<corrida>/<n>/{cameras,images,points3D}.txt
  modelos/<corrida>/alineado/   same files (optional)
  modelos/<corrida>/alineado.log (optional)
"""
import json
import os
import re
import sys

CORRIDAS = ["global", "incremental"]


def data_lines(path):
    """Yield non-comment, non-empty lines of a COLMAP text file."""
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                yield line


def read_cameras(path):
    cams = []
    if not os.path.isfile(path):
        return cams
    for line in data_lines(path):
        p = line.split()
        if len(p) < 4:
            continue
        cams.append({"id": p[0], "modelo": p[1], "ancho": int(p[2]), "alto": int(p[3]),
                     "params": [float(x) for x in p[4:]]})
    return cams


def read_images(path):
    """Return (registered image count, total 2D observations with a 3D point)."""
    n, obs = 0, 0
    if not os.path.isfile(path):
        return n, obs
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = [l.strip() for l in f if not l.startswith("#")]
    # Pairs of lines: header, then POINTS2D (X Y POINT3D_ID triplets; may be empty).
    for i in range(0, len(lines), 2):
        if len(lines[i].split()) < 10:
            continue
        n += 1
        p = lines[i + 1].split() if i + 1 < len(lines) else []
        obs += sum(1 for j in range(2, len(p), 3) if p[j] != "-1")
    return n, obs


def read_points(path):
    """Return (count, mean error, mean track length)."""
    n, err, tr = 0, 0.0, 0
    if not os.path.isfile(path):
        return 0, None, None
    for line in data_lines(path):
        p = line.split()
        if len(p) < 8:
            continue
        n += 1
        err += float(p[7])
        tr += (len(p) - 8) // 2
    if n == 0:
        return 0, None, None
    return n, err / n, tr / n


def analyze_model(folder):
    cams = read_cameras(os.path.join(folder, "cameras.txt"))
    reg, obs = read_images(os.path.join(folder, "images.txt"))
    npts, err, track = read_points(os.path.join(folder, "points3D.txt"))
    return {
        "imagenes_registradas": reg,
        "puntos3d": npts,
        "error_reproyeccion_px": err,
        "largo_track_medio": track,
        "observaciones_por_imagen": (obs / reg) if reg else None,
        "camaras": cams,
    }


def count_photos(out):
    path = os.path.join(out, "entrada-sha256.txt")
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8", errors="replace") as f:
        return sum(1 for l in f if l.strip())


def count_gps(out):
    """Photos with EXIF GPS, from the feature_extractor log (None if the log is missing)."""
    path = os.path.join(out, "trabajo", "extraccion.log")
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8", errors="replace") as f:
        return sum(1 for l in f if re.search(r"GPS:\s+LAT=", l))


def read_tiempos(out):
    rows = []
    path = os.path.join(out, "tiempos.tsv")
    if not os.path.isfile(path):
        return rows
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) >= 5 and p[0] != "paso":
                rows.append({"paso": p[0], "inicio": p[1], "fin": p[2], "segundos": p[3], "estado": p[4]})
    return rows


def parse_align_log(path):
    """Extract the residual from model_aligner's log, e.g.
    '=> Alignment error: 0.187 (mean), 0.191 (median)' and '=> Using 15 reference images'."""
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    info = {}
    m = re.search(r"Alignment error:\s*([0-9.eE+\-]+)\s*\(mean\),\s*([0-9.eE+\-]+)\s*\(median\)", text)
    if m:
        info["error_medio_m"] = float(m.group(1))
        info["error_mediano_m"] = float(m.group(2))
    m = re.search(r"Using (\d+) reference images", text)
    if m:
        info["imagenes_de_referencia"] = int(m.group(1))
    return info


def analyze_run(out, nombre, total_fotos, tiempos, con_gps=None):
    base = os.path.join(out, "modelos", nombre)
    res = {"corrida": nombre, "fotos_entrada": total_fotos, "estado": "sin resultados",
           "submodelos": 0, "pasos": [t for t in tiempos if t["paso"].startswith(nombre)]}
    subs = {}
    if os.path.isdir(base):
        for d in sorted(os.listdir(base)):
            if d.isdigit() and os.path.isdir(os.path.join(base, d)):
                subs[d] = analyze_model(os.path.join(base, d))
    res["submodelos"] = len(subs)
    if subs:
        mayor = max(subs, key=lambda k: subs[k]["imagenes_registradas"])
        m = subs[mayor]
        total_reg = sum(s["imagenes_registradas"] for s in subs.values())
        res.update({
            "estado": "ok" if m["imagenes_registradas"] > 0 else "modelo vacio",
            "submodelo_mayor": mayor,
            "registradas_mayor": m["imagenes_registradas"],
            "registradas_total": total_reg,
            "porcentaje_registradas_mayor": (100.0 * m["imagenes_registradas"] / total_fotos) if total_fotos else None,
            "puntos3d": m["puntos3d"],
            "error_reproyeccion_px": m["error_reproyeccion_px"],
            "largo_track_medio": m["largo_track_medio"],
            "observaciones_por_imagen": m["observaciones_por_imagen"],
            "camaras": m["camaras"],
            "submodelos_detalle": {k: v["imagenes_registradas"] for k, v in subs.items()},
        })
    al = os.path.join(base, "alineado")
    if os.path.isfile(os.path.join(al, "images.txt")):
        a = analyze_model(al)
        res["alineacion"] = {"estado": "alineado", "imagenes": a["imagenes_registradas"],
                             "residuo": parse_align_log(os.path.join(base, "alineado.log"))}
    else:
        if con_gps == 0:
            res["alineacion"] = {"estado": "sin GPS: no se alinea"}
        elif res["submodelos"] == 0:
            res["alineacion"] = {"estado": "no alineado (no hay modelo)"}
        else:
            res["alineacion"] = {"estado": "no alineado (la alineación falló o no corrió; ver registro.log)"}
    return res


def fmt(v, nd=2, suf=""):
    if v is None:
        return "n/d"
    return ("%.*f" % (nd, v) if isinstance(v, float) else str(v)) + suf


def render(m):
    L = ["# Informe de validación COLMAP", ""]
    L.append("Fotos de entrada: %s (con GPS en el EXIF: %s)" % (fmt(m["fotos_entrada"]), fmt(m["fotos_con_gps"])))
    L += ["", "## Resumen", "",
          "| Corrida | Estado | Sub-modelos | Registradas (mayor / total) | % mayor | Puntos 3D | Error reproy. (px) | Track medio | Obs./imagen |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in m["corridas"]:
        L.append("| %s | %s | %d | %s / %s | %s | %s | %s | %s | %s |" % (
            r["corrida"], r["estado"], r["submodelos"],
            fmt(r.get("registradas_mayor")), fmt(r.get("registradas_total")),
            fmt(r.get("porcentaje_registradas_mayor"), 1, " %"), fmt(r.get("puntos3d")),
            fmt(r.get("error_reproyeccion_px"), 3), fmt(r.get("largo_track_medio"), 2),
            fmt(r.get("observaciones_por_imagen"), 1)))
    for r in m["corridas"]:
        L += ["", "## %s" % r["corrida"], ""]
        if r["estado"] == "sin resultados":
            L.append("No produjo ningún modelo (ver registro.log).")
        for c in r.get("camaras", []):
            L.append("- Cámara %s: %s %dx%d params=%s" % (
                c["id"], c["modelo"], c["ancho"], c["alto"], ", ".join("%.6g" % p for p in c["params"])))
        if r.get("submodelos_detalle"):
            L.append("- Imágenes por sub-modelo: " + ", ".join(
                "%s=%d" % kv for kv in r["submodelos_detalle"].items()))
        al = r["alineacion"]
        res = al.get("residuo") or {}
        extra = "; ".join("%s=%.3g" % kv for kv in res.items())
        L.append("- Alineación GPS: %s%s" % (al["estado"], (" (" + extra + ")") if extra else ""))
    L += ["", "## Tiempos", "", "| Paso | Segundos | Estado |", "|---|---|---|"]
    for t in m["tiempos"]:
        L.append("| %s | %s | %s |" % (t["paso"], t["segundos"], t["estado"]))
    if not m["tiempos"]:
        L.append("| (sin tiempos.tsv) | | |")
    return "\n".join(L) + "\n"


def build(out):
    total = count_photos(out)
    tiempos = read_tiempos(out)
    gps = count_gps(out)
    corridas = [analyze_run(out, n, total, tiempos, gps) for n in CORRIDAS]
    return {"fotos_entrada": total, "fotos_con_gps": gps, "corridas": corridas, "tiempos": tiempos}


def main(argv):
    if len(argv) != 2:
        print("uso: informe.py <carpeta_salida>", file=sys.stderr)
        return 2
    out = argv[1]
    m = build(out)
    with open(os.path.join(out, "metricas.json"), "w", encoding="utf-8") as f:
        json.dump(m, f, indent=2, ensure_ascii=False)
    with open(os.path.join(out, "informe.md"), "w", encoding="utf-8") as f:
        f.write(render(m))
    print("informe.md y metricas.json escritos en", out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
