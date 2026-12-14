"""Final report of a campus-map run: `informe.md` + global `metricas.json` (and a short version for partial zips).

`informe correr  --salida $OUT [--config J] [--catalogo C]`   -> $OUT/informe.md, $OUT/metricas.json
`informe parcial --salida $OUT [--config J] [--catalogo C]`   -> $OUT/informe-parcial.md (short; used by the partial zips)

Everything is read from whatever exists under $OUT (corridas/*/metricas.json, pseudo.json, ranking.json, tiempos.tsv, versiones.txt,
nvidia-smi.txt, marcas/detecciones.json, errores*.txt, and catalogo.csv in $OUT/.. or --catalogo). A missing or broken file never makes
the command fail: the section says "no corrió" / "sin datos". Only the standard library and numpy-free helpers of the other modules
are used.
"""
import argparse
import csv
import glob
import json
import os
import sys
import time

from . import elegir as el
from .pseudo import load_section, write_json

OK_STATES = {"ok", "listo", "saltado", "retomado", "omitido", "hecho"}


# ----------------------------------------------------------------------------- formatting helpers

def f(v, nd=2, suf=""):
    """Number -> text, 'n/d' when missing."""
    if v is None or isinstance(v, bool):
        return "n/d"
    if isinstance(v, (int,)) and not isinstance(v, bool):
        return "{:,}".format(v).replace(",", " ") + suf
    try:
        return "%.*f%s" % (nd, float(v), suf)
    except (TypeError, ValueError):
        return str(v)


def hms(seconds):
    s = el.num(seconds)
    if s is None:
        return "n/d"
    s = int(round(s))
    return "%d:%02d:%02d" % (s // 3600, s % 3600 // 60, s % 60)


def cell(v):
    return str(v).replace("|", "/").replace("\n", " ")


def table(headers, rows):
    """Markdown table; `rows` are lists of cell values."""
    L = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        L.append("| " + " | ".join(cell(c) for c in r) + " |")
    return L


def read_text(path, max_lines=None, tail=False):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            lines = fh.read().splitlines()
    except OSError:
        return None
    if max_lines is not None:
        lines = lines[-max_lines:] if tail else lines[:max_lines]
    return lines


# ----------------------------------------------------------------------------- readers

def read_tiempos(out):
    """Rows of tiempos.tsv (paso, inicio, fin, segundos, estado); [] if missing."""
    rows = []
    lines = read_text(os.path.join(out, "tiempos.tsv")) or []
    for line in lines:
        p = line.split("\t")
        if len(p) >= 4 and p[0].strip() and p[0] != "paso":
            rows.append({"paso": p[0], "inicio": p[1], "fin": p[2], "segundos": el.num(p[3]),
                         "estado": p[4].strip() if len(p) > 4 else ""})
    return rows


def read_catalog_counts(path):
    """{cámara: n photos} and total from catalogo.csv (None, 0 if missing)."""
    if not path or not os.path.isfile(path):
        return None, 0
    counts = {}
    try:
        with open(path, encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                counts[r.get("camara", "?")] = counts.get(r.get("camara", "?"), 0) + 1
    except (OSError, csv.Error):
        return None, 0
    return counts, sum(counts.values())


def marker_views(data):
    """Detections per marker id from detecciones.json, tolerant to the layout.

    Any dict with an integer `id` (or `marca` / `aruco_id`) is one detection; the photo is its `imagen` key or the enclosing key.
    Ids >= 12 are false positives (counted apart). Returns {"por_id": {id: {"detecciones", "fotos"}}, "falsos_positivos": n}.
    """
    per, photos, false_pos = {}, {}, 0

    def record(mid, img):
        nonlocal false_pos
        if mid >= 12 or mid < 0:
            false_pos += 1
            return
        per[mid] = per.get(mid, 0) + 1
        photos.setdefault(mid, set()).add(img)

    def walk(node, img):
        if isinstance(node, dict):
            mid = next((node[k] for k in ("id", "marca", "aruco_id") if isinstance(node.get(k), int)
                        and not isinstance(node.get(k), bool)), None)
            if mid is not None:
                record(mid, node.get("imagen") or node.get("image") or img)
                return
            for k, v in node.items():
                if isinstance(v, (dict, list)):
                    walk(v, k if ("/" in str(k) or str(k).lower().endswith((".jpg", ".jpeg"))) else img)
        elif isinstance(node, list):
            for x in node:
                walk(x, img)

    walk(data, None)
    return {"por_id": {i: {"detecciones": per[i], "fotos": len(photos[i])} for i in sorted(per)}, "falsos_positivos": false_pos}


def load_run_data(corridas):
    """{run id: {"fila": flat row, "metricas": dict|None, "pseudo": dict|None}} for every run folder."""
    data = {}
    for rid, folder in el.list_runs(corridas).items():
        data[rid] = {"fila": el.summarise_run(rid, folder), "metricas": el.read_json(os.path.join(folder, "metricas.json")),
                     "pseudo": el.read_json(os.path.join(folder, "pseudo.json"))}
    return data


def get_ranking(out, runs, config):
    """(ranking dict, provisional flag): ranking.json if elegir already ran, else a provisional ranking from the metrics."""
    r = el.read_json(os.path.join(out, "ranking.json"))
    if r is not None:
        return r, False
    cfg = load_section(config, "elegir", el.DEFAULTS)
    cfg["pesos"] = dict(el.DEFAULTS["pesos"], **(cfg.get("pesos") or {}))
    cfg["referencias"] = dict(el.DEFAULTS["referencias"], **(cfg.get("referencias") or {}))
    rows = [dict(v["fila"]) for v in runs.values()]
    winner, warns = el.rank(rows, cfg)
    rows.sort(key=lambda x: (-(x["puntaje"] if x["tiene_modelo"] else -1), x["corrida"]))
    return {"elegida": winner, "advertencias": warns, "tabla": [{k: v for k, v in x.items() if k != "carpeta"} for x in rows]}, True


def step_problems(tiempos):
    """Steps whose estado is not a success word."""
    bad = []
    for t in tiempos:
        st = str(t["estado"]).strip().lower()
        if st and st not in OK_STATES and st != "0":
            bad.append(t)
    return bad


def gpu_info(out):
    """(lines of nvidia-smi.txt head or None, list of problems)."""
    lines = read_text(os.path.join(out, "nvidia-smi.txt"))
    problems = []
    if lines is None:
        problems.append("No hay nvidia-smi.txt: no se pudo confirmar la GPU.")
        return None, problems
    low = "\n".join(lines).lower()
    if any(k in low for k in ("failed", "no devices", "unable to determine", "not found")):
        problems.append("nvidia-smi informa un problema con la GPU (ver nvidia-smi.txt).")
    return lines, problems


def collect_problems(out, runs, tiempos, ranking):
    probs = []
    for t in step_problems(tiempos):
        probs.append("Paso `%s` terminó con estado `%s`." % (t["paso"], t["estado"]))
    for rid, d in runs.items():
        fila = d["fila"]
        if not d["fila"]["tiene_metricas"]:
            probs.append("Corrida `%s`: sin métricas.json (no corrió o falló antes de medir)." % rid)
        elif not fila["tiene_modelo"]:
            probs.append("Corrida `%s`: estado `%s`, sin modelo utilizable." % (rid, fila["estado"]))
        if d["fila"]["tiene_metricas"] and d["pseudo"] is None:
            probs.append("Corrida `%s`: no hay pseudo.json (pseudo-consultas no corrieron)." % rid)
        elif d["pseudo"] is not None and d["pseudo"].get("estado", "ok") != "ok":
            probs.append("Corrida `%s`: pseudo-consultas con problema: %s." % (rid, d["pseudo"].get("estado")))
        if fila["tiene_modelo"] and fila["n_pares_comprobacion"] < 2:
            probs.append("Corrida `%s`: menos de 2 pares de comprobación medidos (escala sin verificar)." % rid)
    for w in ranking.get("advertencias") or []:
        probs.append(w)
    _, gp = gpu_info(out)
    probs += gp
    for path in sorted(glob.glob(os.path.join(out, "errores*"))):
        tail = read_text(path, 8, tail=True)
        if tail:
            probs.append("Archivo %s (últimas líneas): %s" % (os.path.basename(path), " / ".join(l.strip() for l in tail if l.strip())))
    return probs


# ----------------------------------------------------------------------------- sections

def section_summary(runs, ranking, provisional, tiempos, n_catalog):
    rows = ranking.get("tabla") or []
    win = ranking.get("elegida")
    wrow = next((r for r in rows if r["corrida"] == win), None)
    n_model = sum(1 for r in rows if r.get("tiene_modelo"))
    L = []
    if not runs:
        L.append("1. Todavía no hay ninguna corrida en `corridas/`: no corrió ninguna reconstrucción.")
    else:
        L.append("1. Hay %d corrida(s): %s; %d con modelo utilizable." % (len(runs), ", ".join(sorted(runs)), n_model))
    if win and wrow:
        L.append("2. %s: **%s** (puntaje %s de 100; %s %% de las fotos en un solo componente)."
                 % ("Provisoria (todavía no corrió la elección final)" if provisional else "Elegida", win,
                    f(wrow.get("puntaje"), 1), f(wrow.get("pct_mayor"), 1)))
        L.append("3. Escala por marcas: factor %s, residuo del ajuste %s %%; error en las marcas de COMPROBACION: %s %% en promedio "
                 "(%s pares, peor %s mm)." % (f(wrow.get("escala_factor"), 4), f(wrow.get("residuo_escala_pct"), 2),
                                              f(wrow.get("error_comprobacion_pct"), 2), wrow.get("n_pares_comprobacion", 0),
                                              f(wrow.get("error_comprobacion_max_mm"), 1)))
        L.append("4. Pseudo-consultas (fotos de teléfono quitadas y vueltas a ubicar): %s %% ubicadas, error de posición mediano %s m, p90 %s m."
                 % (f(wrow.get("pseudo_pct_ubicadas"), 1), f(wrow.get("pseudo_error_pos_mediana_m"), 3),
                    f(wrow.get("pseudo_error_pos_p90_m"), 3)) if wrow.get("pseudo_pct_ubicadas") is not None
                 else "4. Pseudo-consultas: no corrieron o fallaron para la corrida elegida.")
    else:
        L.append("2. Ninguna corrida produjo un modelo utilizable (todavía).")
        L.append("3. Marcas: sin datos de escala.")
        L.append("4. Pseudo-consultas: sin datos.")
    total = sum(t["segundos"] or 0 for t in tiempos)
    bad = len(step_problems(tiempos))
    L.append("5. Tiempo total registrado: %s en %d pasos; %s." % (hms(total) if tiempos else "n/d", len(tiempos),
             "ningun paso fallo" if tiempos and not bad else ("%d paso(s) con problemas" % bad if bad else "sin tiempos.tsv")))
    if n_catalog:
        L[0] += " Catálogo: %s fotos." % f(n_catalog)
    return L


def section_runs(rows, runs, cam_counts):
    """Main comparison table + per-camera registration table."""
    if not rows:
        return ["No hay corridas: no corrió ninguna reconstrucción."]
    L = table(["Corrida", "Estado", "Puntaje", "Mayor componente (fotos / %)", "Registradas total", "Reproy. (px)", "Puntos 3D",
               "Track medio", "Escala", "Error comprob. (%)", "Pseudo ubicadas (%)", "Pseudo error med. (m)"],
              [[r["corrida"], r.get("estado", ""), f(r.get("puntaje"), 1),
                "%s / %s" % (f(r.get("registradas_mayor")), f(r.get("pct_mayor"), 1, " %")),
                f(r.get("registradas_total")), f(r.get("reproyeccion_px"), 2), f(r.get("puntos3d")),
                f(r.get("track_medio"), 1), f(r.get("escala_factor"), 4), f(r.get("error_comprobacion_pct"), 2),
                f(r.get("pseudo_pct_ubicadas"), 1), f(r.get("pseudo_error_pos_mediana_m"), 3)] for r in rows])
    cams = []
    for d in runs.values():
        for c in (((d["metricas"] or {}).get("registradas") or {}).get("por_camara") or {}):
            if c not in cams:
                cams.append(c)
    if cams:
        L += ["", "Fotos registradas por cámara (registradas / catálogo):", ""]
        body = []
        for rid in [r["corrida"] for r in rows]:
            pc = (((runs.get(rid) or {}).get("metricas") or {}).get("registradas") or {}).get("por_camara") or {}
            line = [rid]
            for c in cams:
                v = pc.get(c)
                if not v:
                    line.append("n/d")
                    continue
                cat = v.get("catalogo") or (cam_counts or {}).get(c)
                line.append("%s / %s (%s)" % (v.get("registradas", "n/d"), cat if cat else "n/d",
                                              f(100.0 * v["registradas"] / cat, 0, " %") if cat and v.get("registradas") is not None else "n/d"))
            body.append(line)
        L += table(["Corrida"] + cams, body)
    return L


def section_pseudo(runs):
    L = []
    have = [(rid, d["pseudo"]) for rid, d in runs.items() if d["pseudo"]]
    if not have:
        return ["Las pseudo-consultas no corrieron en ninguna corrida."]
    body = []
    for rid, p in have:
        if p.get("estado", "ok") != "ok":
            body.append([rid, p.get("estado"), "", "", "", ""])
            continue
        body.append([rid, "%s / %s (%s %%)" % (p.get("n_ubicadas"), p.get("n_reservadas"), f(p.get("pct_ubicadas"), 1)),
                     f(el.get(p, "error_pos_m", "mediana"), 3), f(el.get(p, "error_pos_m", "p90"), 3),
                     f(el.get(p, "error_pos_m", "max"), 3), f(el.get(p, "error_ang_grados", "mediana"), 2)])
    L += table(["Corrida", "Ubicadas", "Error pos. mediano (m)", "p90 (m)", "max (m)", "Error ángulo mediano (grados)"], body)
    missing = sorted(set(runs) - {rid for rid, _ in have})
    if missing:
        L += ["", "Sin pseudo-consultas (no corrieron): " + ", ".join(missing) + "."]
    for rid, p in have:
        if p.get("estado", "ok") != "ok":
            continue
        sub = []
        for etq, grupo in (("cámara", p.get("por_camara") or {}), ("tipo", p.get("por_tipo") or {})):
            for k, v in grupo.items():
                sub.append([rid, "%s %s" % (etq, k), "%s / %s" % (v.get("n_ubicadas"), v.get("n_reservadas")),
                            f(v.get("pct_ubicadas"), 1, " %"), f(el.get(v, "error_pos_m", "mediana"), 3),
                            f(el.get(v, "error_pos_m", "p90"), 3)])
        if sub:
            L += ["", "Desglose de `%s` (aleatorias = fotos sueltas; pasada = sesión entera reservada):" % rid, ""]
            L += table(["Corrida", "Grupo", "Ubicadas", "%", "Error pos. mediano (m)", "p90 (m)"], sub)
    return L


def section_marks(runs, win, det):
    L = []
    if det:
        L.append("Detecciones de marcas en las fotos (ArUco 4x4_50, ids 0-11):")
        L.append("")
        body = [[i, v["detecciones"], v["fotos"]] for i, v in det["por_id"].items()]
        L += table(["Id", "Detecciones", "Fotos"], body) if body else ["Sin detecciones validas."]
        if det.get("falsos_positivos"):
            L.append("")
            L.append("Se ignoraron %d detecciones con id >= 12 (falsos positivos)." % det["falsos_positivos"])
    else:
        L.append("No hay `marcas/detecciones.json`: la detección de marcas no corrió.")
    pair_runs = {rid: d["metricas"] for rid, d in runs.items() if d["metricas"] and d["metricas"].get("pares")}
    if not pair_runs:
        L += ["", "Ninguna corrida tiene mediciones de marcas (pares)."]
        return L
    # comparison across runs: one row per pair
    keys = {}
    for rid, m in pair_runs.items():
        for p in m["pares"]:
            keys.setdefault((p.get("a"), p.get("b")), p)
    head = ["Par", "Rol", "Nominal (m)"] + ["%s: medida (m) / error (mm, %%)" % rid for rid in pair_runs]
    body = []
    for (a, b), p0 in sorted(keys.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
        line = ["%s - %s" % (a, b), p0.get("rol", ""), f(p0.get("nominal_m"), 3)]
        for rid, m in pair_runs.items():
            p = next((x for x in m["pares"] if (x.get("a"), x.get("b")) == (a, b)), None)
            line.append("n/d" if p is None else "%s / %s mm, %s %%" % (f(p.get("medida_m"), 3), f(p.get("error_mm"), 1), f(p.get("error_pct"), 2)))
        body.append(line)
    L += ["", "Pares de marcas (rol `ajuste` fija la escala; `comprobación` nunca entra al ajuste y mide el error real; `informativo` = tramos de 9 m):", ""]
    L += table(head, body)
    shown = win if win in pair_runs else next(iter(pair_runs))
    m = pair_runs[shown]
    L += ["", "Vistas por marca en la corrida `%s`:" % shown, ""]
    mk = m.get("marcas") or {}
    L += table(["Id", "Vistas", "Reproy. (px)", "Lado (m, nominal 0,160)", "Planitud (m)"],
               [[i, v.get("vistas", "n/d"), f(v.get("reproyeccion_px"), 2), f(v.get("lado_m"), 4), f(v.get("planitud_m"), 4)]
                for i, v in sorted(mk.items(), key=lambda kv: int(kv[0]) if str(kv[0]).isdigit() else 99)]) if mk else ["Sin detalle por marca."]
    sc = m.get("escala") or {}
    if sc:
        ls = sc.get("lado_marca_m") or {}
        L += ["", "Escala de `%s`: factor %s, %s pares de ajuste, residuo %s %%; lado de marca mediana %s m (min %s, max %s)."
              % (shown, f(sc.get("factor"), 4), sc.get("n_pares_ajuste", sc.get("n", "n/d")), f(sc.get("residuo_rel_pct"), 2),
                 f(ls.get("mediana"), 4), f(ls.get("min"), 4), f(ls.get("max"), 4))]
    ln = m.get("linea27") or {}
    L += ["", "Línea de 27 m (marcas 8, 9, 10, 11): " + (
        "tramos de 9 m medidos = %s m; razón 27 m contra la suma de tramos = %s (1,000 = recta y sin curvatura)."
        % (", ".join(f(x, 3) for x in ln.get("tramos_m") or []), f(ln.get("razon_27_vs_suma"), 4)) if ln else "sin datos.")]
    return L


def section_georef(runs):
    body = []
    for rid, d in runs.items():
        g = (d["metricas"] or {}).get("georef")
        if not g:
            continue
        flights = g.get("por_vuelo") or {}
        if not flights:
            body.append([rid, "(total)", f(g.get("n_imagenes_gps")), "n/d", f(g.get("residuo_h_mediana_m"), 2)])
        for v, x in flights.items():
            sesgo = x.get("sesgo_h_m")
            body.append([rid, v, f(x.get("n")), ("%.2f, %.2f" % tuple(sesgo[:2])) if isinstance(sesgo, list) and len(sesgo) >= 2 else "n/d",
                         f(x.get("residuo_mediano_m"), 2)])
    if not body:
        return ["Ninguna corrida tiene georreferencia con el GPS del dron (no corrió o no había fotos con GPS)."]
    return ["Residuo horizontal contra el GPS del dron una vez fijada la escala (cada vuelo trae su propio sesgo, ~4 m esperados):", ""] \
        + table(["Corrida", "Vuelo / cámara", "Fotos con GPS", "Sesgo H (este, norte) (m)", "Residuo mediano (m)"], body)


def section_times(tiempos):
    if not tiempos:
        return ["No hay `tiempos.tsv`: no se registraron tiempos."]
    L = table(["Paso", "Inicio", "Fin", "Duración (h:mm:ss)", "Segundos", "Estado"],
              [[t["paso"], t["inicio"], t["fin"], hms(t["segundos"]), f(t["segundos"], 0), t["estado"]] for t in tiempos])
    L += ["", "Total: %s." % hms(sum(t["segundos"] or 0 for t in tiempos))]
    return L


def section_env(out):
    L = []
    ver = read_text(os.path.join(out, "versiones.txt"), 25)
    L += ["Versiones:", "", "```"] + (ver if ver else ["(no hay versiones.txt)"]) + ["```", ""]
    gpu, _ = gpu_info(out)
    L += ["GPU (nvidia-smi):", "", "```"] + ((gpu or [])[:14] if gpu else ["(no hay nvidia-smi.txt)"]) + ["```"]
    return L


def build(out, config=None, catalogo=None):
    """Collect everything into a dict (the global metricas.json) plus the pieces the renderers need."""
    runs = load_run_data(os.path.join(out, "corridas"))
    ranking, provisional = get_ranking(out, runs, config)
    tiempos = read_tiempos(out)
    cat_path = catalogo or os.path.join(os.path.dirname(os.path.abspath(out)), "catalogo.csv")
    cam_counts, n_catalog = read_catalog_counts(cat_path)
    det_raw = el.read_json(os.path.join(out, "marcas", "detecciones.json"))
    if det_raw is None:
        try:   # detecciones.json may be a list at top level
            with open(os.path.join(out, "marcas", "detecciones.json"), encoding="utf-8") as fh:
                det_raw = json.load(fh)
        except (OSError, ValueError):
            det_raw = None
    det = marker_views(det_raw) if det_raw is not None else None
    if not n_catalog:
        n_catalog = next((el.get(d["metricas"], "fotos_catalogo") for d in runs.values() if d["metricas"]), 0) or 0
    problems = collect_problems(out, runs, tiempos, ranking)
    return {"runs": runs, "ranking": ranking, "provisional": provisional, "tiempos": tiempos, "cam_counts": cam_counts,
            "n_catalog": n_catalog, "det": det, "problems": problems}


def global_metrics(ctx):
    ranking = ctx["ranking"]
    return {
        "generado": time.strftime("%Y-%m-%d %H:%M:%S"),
        "fotos_catalogo": ctx["n_catalog"],
        "corridas": {rid: {k: v for k, v in d["fila"].items() if k not in ("carpeta",)} for rid, d in ctx["runs"].items()},
        "elegida": ranking.get("elegida"),
        "ranking_provisional": ctx["provisional"],
        "advertencias": ranking.get("advertencias") or [],
        "tiempos": ctx["tiempos"],
        "tiempo_total_s": sum(t["segundos"] or 0 for t in ctx["tiempos"]),
        "marcas_detectadas": ctx["det"],
        "problemas": ctx["problems"],
    }


def render_full(out, ctx):
    ranking, rows = ctx["ranking"], ctx["ranking"].get("tabla") or []
    win = ranking.get("elegida")
    L = ["# Informe del mapa del campus", "", "Generado: %s. Carpeta de resultados: `%s`." % (time.strftime("%Y-%m-%d %H:%M"), out), "",
         "## Resumen", ""]
    L += section_summary(ctx["runs"], ranking, ctx["provisional"], ctx["tiempos"], ctx["n_catalog"])
    L += ["", "## Corridas", ""]
    L += mark_winner(section_runs(rows, ctx["runs"], ctx["cam_counts"]), win)
    L += ["", "Puntaje: %s" % (ranking.get("formula") or el.FORMULA), ""]
    if ctx["provisional"]:
        L.append("(Ranking provisional: todavía no corrió la elección final.)")
    L += ["", "## Pseudo-consultas", ""] + section_pseudo(ctx["runs"])
    L += ["", "## Marcas", ""] + section_marks(ctx["runs"], win, ctx["det"])
    L += ["", "## Georreferencia", ""] + section_georef(ctx["runs"])
    L += ["", "## Tiempos por paso", ""] + section_times(ctx["tiempos"])
    L += ["", "## Problemas", ""]
    L += ["- " + p for p in ctx["problems"]] if ctx["problems"] else ["Ninguno detectado."]
    L += ["", "## Entorno", ""] + section_env(out)
    return "\n".join(L) + "\n"


def mark_winner(lines, win):
    """Bold the winner's name in the first column of a table (done after the fact so section_runs stays simple)."""
    if not win:
        return lines
    return [l.replace("| %s |" % win, "| **%s (elegida)** |" % win, 1) if l.startswith("| %s |" % win) else l for l in lines]


def render_partial(out, ctx):
    ranking, rows = ctx["ranking"], ctx["ranking"].get("tabla") or []
    L = ["# Informe parcial del mapa del campus", "",
         "Generado: %s. Es una version corta: el informe completo viene en el zip final." % time.strftime("%Y-%m-%d %H:%M"), "",
         "## Resumen", ""]
    L += section_summary(ctx["runs"], ranking, ctx["provisional"], ctx["tiempos"], ctx["n_catalog"])
    L += ["", "## Corridas", ""] + mark_winner(section_runs(rows, ctx["runs"], ctx["cam_counts"]), ranking.get("elegida"))
    done = [t for t in ctx["tiempos"]]
    L += ["", "## Últimos pasos", ""]
    L += table(["Paso", "Duración", "Estado"], [[t["paso"], hms(t["segundos"]), t["estado"]] for t in done[-8:]]) if done \
        else ["Sin tiempos registrados."]
    L += ["", "## Problemas", ""]
    L += ["- " + p for p in ctx["problems"]] if ctx["problems"] else ["Ninguno detectado."]
    return "\n".join(L) + "\n"


def run(out, parcial=False, config=None, catalogo=None):
    try:
        ctx = build(out, config, catalogo)
    except Exception as e:  # last resort: a report must always come out
        ctx = {"runs": {}, "ranking": {"tabla": [], "elegida": None, "advertencias": []}, "provisional": True, "tiempos": [],
               "cam_counts": None, "n_catalog": 0, "det": None, "problems": ["Error armando el informe: %s: %s" % (type(e).__name__, e)]}
    os.makedirs(out, exist_ok=True)
    if parcial:
        path = os.path.join(out, "informe-parcial.md")
        text = render_partial(out, ctx)
    else:
        path = os.path.join(out, "informe.md")
        text = render_full(out, ctx)
        write_json(os.path.join(out, "metricas.json"), global_metrics(ctx))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(prog="informe", description="Informe del mapa del campus")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, h in (("correr", "informe.md + metricas.json globales"), ("parcial", "informe corto para los zip parciales")):
        p = sub.add_parser(name, help=h)
        p.add_argument("--salida", required=True, help="carpeta $OUT")
        p.add_argument("--config", default="")
        p.add_argument("--catalogo", default="", help="por defecto $OUT/../catalogo.csv")
    a = ap.parse_args(argv)
    path = run(a.salida, a.cmd == "parcial", a.config or None, a.catalogo or None)
    print("informe: escrito " + path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
