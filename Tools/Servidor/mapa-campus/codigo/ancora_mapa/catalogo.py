"""Photo catalogue: build the package staging folder (Mac) and validate it (server).

Subcommands (see DISENO.md):
  construir --ordenado DIR --viejas DIR --salida DIR [--forzar] [--procesos N] [--sin-hash]
  validar   --catalogo CSV --fotos DIR [--hashes] [--procesos N]

`construir` reads clasificacion.csv from the sorted 11-Nov captures plus the 28-Oct drone
photos, and writes <salida>/fotos/<camara>/<name>.jpg (flat symbolic links, nothing is
copied) and <salida>/catalogo.csv. `validar` checks that a catalogue and a photos folder
agree (files exist, ASCII names, homogeneous size per camera, optional SHA-256).
"""
import argparse
import collections
import csv
import datetime as dt
import hashlib
import os
import re
import shutil
import sys
import unicodedata
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

from PIL import Image

COLUMNAS = ["imagen", "camara", "edificio", "clase", "sesion", "orden", "t", "lat", "lon",
            "alt", "ancho", "alto", "sha256", "origen", "revisar"]
CAMARAS = ["15t", "s25", "johan", "dron1111", "dron1028"]
FUENTE_A_CAMARA = {"15t": "15t", "s25": "s25", "johan-xiaomi": "johan"}
CAMARAS_DRON = ("dron1111", "dron1028")
EPOCA = dt.datetime(2026, 11, 11)  # t = seconds since this instant, camera local time
NOMBRE_VALIDO = re.compile(r"^[A-Za-z0-9._-]+$")
MIN_FOTOS = 3

# EXIF tags
_T_MAKE, _T_MODEL, _T_ORIENT = 0x010F, 0x0110, 0x0112
_IFD_EXIF, _IFD_GPS = 0x8769, 0x8825
_T_DTO, _T_SUBSEC = 0x9003, 0x9291


def _ascii(texto):
    """Plain-ASCII file name part: accents removed, anything else becomes '-'."""
    s = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    s = re.sub(r"[^A-Za-z0-9._-]", "-", s)
    return re.sub(r"-{2,}", "-", s).strip("-") or "x"


def _txt(v):
    return str(v).replace("\x00", "").strip() if v is not None else ""


def _grados(tupla, ref):
    d, m, s = (float(x) for x in tupla)
    v = d + m / 60.0 + s / 3600.0
    return -v if _txt(ref) in ("S", "W") else v


def leer_foto(args):
    """Read EXIF + size (+ SHA-256) of one photo. Runs in a worker process; never raises."""
    ruta, con_hash = args
    r = {"ruta": ruta, "error": ""}
    try:
        with Image.open(ruta) as im:
            r["ancho"], r["alto"] = im.size
            ex = im.getexif()
            sub = ex.get_ifd(_IFD_EXIF)
            gps = ex.get_ifd(_IFD_GPS)
        r["make"], r["model"] = _txt(ex.get(_T_MAKE)), _txt(ex.get(_T_MODEL))
        r["orient"] = int(ex.get(_T_ORIENT) or 1)
        r["dto"] = _txt(sub.get(_T_DTO))
        r["subsec"] = _txt(sub.get(_T_SUBSEC))
        r["lat"] = r["lon"] = r["alt"] = None
        if gps and gps.get(2) and gps.get(4):
            r["lat"] = _grados(gps[2], gps.get(1))
            r["lon"] = _grados(gps[4], gps.get(3))
            if gps.get(6) is not None:
                alt = float(gps[6])
                ref = gps.get(5)
                if ref in (b"\x01", 1):
                    alt = -alt
                r["alt"] = alt
    except Exception as e:  # noqa: BLE001 - report per photo, keep going
        r["error"] = f"{type(e).__name__}: {e}"
        return r
    if con_hash:
        h = hashlib.sha256()
        try:
            with open(ruta, "rb") as f:
                for bloque in iter(lambda: f.read(1 << 20), b""):
                    h.update(bloque)
            r["sha256"] = h.hexdigest()
        except OSError as e:
            r["error"] = f"{type(e).__name__}: {e}"
    return r


def _mapear(fn, items, procesos):
    """Map over items, in a process pool when worth it."""
    items = list(items)
    if procesos <= 1 or len(items) < 40:
        return [fn(x) for x in items]
    with ProcessPoolExecutor(max_workers=procesos) as ex:
        return list(ex.map(fn, items, chunksize=8))


def _procesos(arg):
    return arg if arg else max(1, min(8, os.cpu_count() or 1))


def _segundos(dto, subsec, hora_csv=None, nombre=""):
    """Seconds since EPOCA from EXIF DateTimeOriginal (fallbacks: csv hora, DJI file name)."""
    d = None
    for fmt, txt in (("%Y:%m:%d %H:%M:%S", dto),):
        try:
            d = dt.datetime.strptime(txt, fmt)
        except ValueError:
            pass
    if d is None:
        m = re.search(r"(\d{8})_(\d{6})", nombre)
        if m:
            d = dt.datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S")
    if d is None and hora_csv:
        h = dt.datetime.strptime(hora_csv, "%H:%M:%S")
        d = EPOCA.replace(hour=h.hour, minute=h.minute, second=h.second)
    if d is None:
        return None
    t = (d - EPOCA).total_seconds()
    if subsec.isdigit():
        t += int(subsec) / 10 ** len(subsec)
    return t


def _fmt_num(v, dec):
    if v is None:
        return ""
    s = f"{v:.{dec}f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


# ---------------------------------------------------------------- construir

def _candidatos(ordenado, viejas):
    """List of (info dict, excluded reason or None) from both sources, before reading EXIF."""
    out = []
    ruta_csv = os.path.join(ordenado, "clasificacion.csv")
    if not os.path.isfile(ruta_csv):
        raise SystemExit(f"ERROR: no existe {ruta_csv}")
    with open(ruta_csv, encoding="utf-8", newline="") as f:
        filas = list(csv.DictReader(f))
    for fila in filas:
        fuente = fila["fuente"]
        if fuente == "dron":
            camara = "dron1111"
        elif fuente in FUENTE_A_CAMARA:
            camara = FUENTE_A_CAMARA[fuente]
        else:
            raise SystemExit(f"ERROR: fuente desconocida en clasificacion.csv: {fuente!r}")
        ruta = os.path.join(ordenado, fila["destino"], fila["archivo"])
        motivo = None
        revisar = fila.get("revisar", "") or ""
        if fila["destino"].endswith("/notas") or fila["clase"] == "notas":
            motivo = "notas (no es de mapeo)"
        elif "cara" in revisar:
            motivo = "revisar: cara"
        elif "oscura" in revisar:
            motivo = "revisar: oscura"
        elif not os.path.isfile(ruta):
            raise SystemExit(f"ERROR: falta la foto {ruta}")
        inicio = (fila.get("pasada") or "").split("-")[0].replace(":", "")
        out.append({
            "camara": camara, "edificio": fila["edificio"], "clase": fila["clase"],
            "ruta": ruta, "archivo": fila["archivo"], "revisar": revisar.strip(),
            "inicio": inicio or fila["hora"].replace(":", ""), "hora_csv": fila["hora"],
            "motivo": motivo, "vuelo": None,
        })
    # 28-Oct drone: <viejas>/Vuelo-N-.../*.jpg
    if not os.path.isdir(viejas):
        raise SystemExit(f"ERROR: no existe la carpeta {viejas}")
    for sub in sorted(os.listdir(viejas)):
        carpeta = os.path.join(viejas, sub)
        m = re.match(r"(?i)vuelo-(\d+)", sub)
        if not (os.path.isdir(carpeta) and m):
            continue
        vuelo = f"vuelo{m.group(1)}"
        clase = "aereo-oblicuo" if "oblicuo" in sub.lower() else "aereo-grilla-orbita"
        for nombre in sorted(os.listdir(carpeta)):
            if nombre.lower().endswith((".jpg", ".jpeg")):
                out.append({"camara": "dron1028", "edificio": "NA", "clase": clase,
                            "ruta": os.path.join(carpeta, nombre), "archivo": nombre,
                            "revisar": "", "inicio": vuelo, "hora_csv": None,
                            "motivo": None, "vuelo": vuelo})
    return out


def construir(args):
    ordenado = os.path.abspath(args.ordenado)
    viejas = os.path.abspath(args.viejas)
    salida = os.path.abspath(args.salida)
    fotos_dir = os.path.join(salida, "fotos")
    cat_ruta = os.path.join(salida, "catalogo.csv")
    if os.path.exists(fotos_dir) or os.path.exists(cat_ruta):
        if not args.forzar:
            print(f"ERROR: {salida} ya tiene fotos/ o catalogo.csv; use --forzar para rehacerlo.",
                  file=sys.stderr)
            return 1
        shutil.rmtree(fotos_dir, ignore_errors=True)
        if os.path.exists(cat_ruta):
            os.remove(cat_ruta)

    cands = _candidatos(ordenado, viejas)
    print(f"Leyendo EXIF de {len(cands)} fotos candidatas...")
    datos = _mapear(leer_foto, [(c["ruta"], not args.sin_hash) for c in cands],
                    _procesos(args.procesos))

    excluidas = collections.defaultdict(collections.Counter)  # camara -> motivo -> n
    registros = []
    for c, d in zip(cands, datos):
        if c["motivo"]:
            excluidas[c["camara"]][c["motivo"]] += 1
            continue
        if d["error"]:
            print(f"ERROR leyendo {c['ruta']}: {d['error']}", file=sys.stderr)
            return 1
        if not d["make"] and not d["model"] and c["camara"] != "dron1028":
            excluidas[c["camara"]]["sin EXIF de camara (Make/Model vacios)"] += 1
            continue
        c.update(d)
        registros.append(c)

    # Names, times, sessions
    for c in registros:
        stem, _ = os.path.splitext(c["archivo"])
        if c["camara"] == "dron1028":
            c["nombre"] = f"{c['vuelo']}__{_ascii(stem)}.jpg"
            c["sesion"] = f"dron1028-{c['vuelo']}"
        else:
            c["nombre"] = f"{_ascii(c['edificio'])}__{_ascii(c['clase'])}__{_ascii(stem)}.jpg"
            c["sesion"] = f"{c['camara']}-{_ascii(c['edificio'])}-{c['inicio']}"
        c["t"] = _segundos(c["dto"], c["subsec"], c["hora_csv"], c["archivo"])
        if c["t"] is None:
            print(f"ERROR: sin hora para {c['ruta']}", file=sys.stderr)
            return 1
    vistos = {}
    for c in registros:
        clave = (c["camara"], c["nombre"])
        if clave in vistos:
            print(f"ERROR: nombre duplicado en {c['camara']}: {c['nombre']}\n  {vistos[clave]}\n  {c['ruta']}",
                  file=sys.stderr)
            return 1
        vistos[clave] = c["ruta"]

    # Same size and orientation within each camera (otherwise COLMAP's one-camera-per-folder is wrong)
    por_cam = collections.defaultdict(list)
    for c in registros:
        por_cam[c["camara"]].append(c)
    for cam, lista in por_cam.items():
        cuenta = collections.Counter((c["ancho"], c["alto"], c["orient"]) for c in lista)
        if len(cuenta) > 1:
            print(f"ERROR: la camara {cam} tiene tamanos/orientaciones distintos "
                  f"(ancho, alto, orientacion EXIF -> fotos): {dict(cuenta)}", file=sys.stderr)
            return 1

    # order within session by time
    por_ses = collections.defaultdict(list)
    for c in registros:
        por_ses[c["sesion"]].append(c)
    for lista in por_ses.values():
        lista.sort(key=lambda c: (c["t"], c["nombre"]))
        for i, c in enumerate(lista):
            c["orden"] = i

    registros.sort(key=lambda c: (CAMARAS.index(c["camara"]), c["sesion"], c["orden"]))
    os.makedirs(fotos_dir, exist_ok=True)
    for c in registros:
        carpeta = os.path.join(fotos_dir, c["camara"])
        os.makedirs(carpeta, exist_ok=True)
        os.symlink(c["ruta"], os.path.join(carpeta, c["nombre"]))
    with open(cat_ruta, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(COLUMNAS)
        for c in registros:
            dron = c["camara"] in CAMARAS_DRON
            w.writerow([
                f"{c['camara']}/{c['nombre']}", c["camara"], c["edificio"], c["clase"],
                c["sesion"], c["orden"], _fmt_num(c["t"], 3),
                _fmt_num(c["lat"], 8) if dron else "", _fmt_num(c["lon"], 8) if dron else "",
                _fmt_num(c["alt"], 3) if dron else "", c["ancho"], c["alto"],
                c.get("sha256", ""), c["ruta"], c["revisar"],
            ])

    print(f"\nCatalogo: {cat_ruta}")
    for cam in CAMARAS:
        lista = por_cam.get(cam, [])
        if not lista and cam not in excluidas:
            continue
        tam = lista and f"{lista[0]['ancho']}x{lista[0]['alto']}" or "-"
        nses = len({c["sesion"] for c in lista})
        marcadas = sum(1 for c in lista if c["revisar"])
        ex = excluidas.get(cam, {})
        ex_txt = "; ".join(f"{n} {m}" for m, n in ex.items()) or "ninguna"
        print(f"  {cam:9s} {len(lista):5d} fotos  {tam:10s} {nses:3d} sesiones  "
              f"{marcadas} marcadas en 'revisar'  excluidas: {ex_txt}")
    print(f"  total {len(registros)} fotos")
    # final sanity check of what we just wrote (no hashes, fast)
    return validar(argparse.Namespace(catalogo=cat_ruta, fotos=fotos_dir, hashes=False, procesos=1,
                                      silencioso=True))


# ------------------------------------------------------------------ validar

def _leer_tamano(ruta):
    try:
        with Image.open(ruta) as im:
            return im.size, int(im.getexif().get(_T_ORIENT) or 1), ""
    except Exception as e:  # noqa: BLE001
        return None, None, f"{type(e).__name__}: {e}"


def validar(args):
    errores = []
    avisos = []

    def err(m):
        errores.append(m)

    try:
        with open(args.catalogo, encoding="utf-8", newline="") as f:
            lector = csv.DictReader(f)
            faltan = [c for c in COLUMNAS if c not in (lector.fieldnames or [])]
            filas = list(lector)
    except OSError as e:
        print(f"ERROR: no se pudo leer el catalogo: {e}", file=sys.stderr)
        return 1
    if faltan:
        err(f"al catalogo le faltan columnas: {faltan}")
    fotos = os.path.abspath(args.fotos)
    if len(filas) < MIN_FOTOS:
        err(f"hay solo {len(filas)} fotos en el catalogo (minimo {MIN_FOTOS})")

    # Catalogue rows vs. disk
    esperadas = set()
    existentes = []  # (fila, ruta)
    for fila in filas:
        rel = fila.get("imagen", "")
        if rel in esperadas:
            err(f"imagen repetida en el catalogo: {rel}")
        esperadas.add(rel)
        partes = rel.split("/")
        if len(partes) != 2 or not all(NOMBRE_VALIDO.match(p) for p in partes):
            err(f"nombre no valido (solo ASCII A-Z a-z 0-9 . _ -, sin subcarpetas): {rel!r}")
            continue
        if partes[0] != fila.get("camara"):
            err(f"{rel}: la carpeta no coincide con la camara {fila.get('camara')!r}")
        ruta = os.path.join(fotos, partes[0], partes[1])
        try:
            tam = os.path.getsize(ruta)  # follows links
        except OSError:
            err(f"falta la foto (o su enlace esta roto): {rel}")
            continue
        if tam == 0:
            err(f"foto vacia: {rel}")
            continue
        existentes.append((fila, ruta))

    # Photos on disk that the catalogue does not know (COLMAP would read them)
    if os.path.isdir(fotos):
        for cam in sorted(os.listdir(fotos)):
            cdir = os.path.join(fotos, cam)
            if cam.startswith("."):
                continue
            if not os.path.isdir(cdir):
                err(f"fotos/ tiene un archivo suelto: {cam}")
                continue
            for nom in sorted(os.listdir(cdir)):
                if nom.startswith("."):
                    continue
                if os.path.isdir(os.path.join(cdir, nom)):
                    err(f"subcarpeta anidada dentro de fotos/{cam}: {nom}")
                elif f"{cam}/{nom}" not in esperadas:
                    err(f"foto que no esta en el catalogo: {cam}/{nom}")
    else:
        err(f"no existe la carpeta de fotos {fotos}")

    # Size / orientation per camera (image headers; threads, mostly I/O)
    tam_por_cam = collections.defaultdict(collections.Counter)
    if existentes:
        with ThreadPoolExecutor(max_workers=8) as ex:
            res = list(ex.map(_leer_tamano, [r for _, r in existentes]))
        for (fila, ruta), (tam, ori, e) in zip(existentes, res):
            if e:
                err(f"no se puede leer {fila['imagen']}: {e}")
                continue
            tam_por_cam[fila["camara"]][(tam[0], tam[1], ori)] += 1
            if str(tam[0]) != fila.get("ancho") or str(tam[1]) != fila.get("alto"):
                err(f"{fila['imagen']}: tamano real {tam[0]}x{tam[1]} distinto del catalogo "
                    f"{fila.get('ancho')}x{fila.get('alto')}")
    for cam, cuenta in sorted(tam_por_cam.items()):
        if len(cuenta) > 1:
            err(f"la camara {cam} no es homogenea (ancho, alto, orientacion EXIF -> fotos): {dict(cuenta)}")

    if args.hashes and existentes:
        n = _procesos(args.procesos)
        res = _mapear_hash([r for _, r in existentes], n)
        malos = 0
        for (fila, _), h in zip(existentes, res):
            if h != fila.get("sha256"):
                malos += 1
                if malos <= 20:
                    err(f"sha256 distinto en {fila['imagen']}")
        if malos > 20:
            err(f"... y {malos - 20} fotos mas con sha256 distinto")
    elif not args.hashes:
        avisos.append("no se comprobaron los sha256 (use --hashes)")

    if not getattr(args, "silencioso", False) or errores:
        cuenta = collections.Counter(f["camara"] for f in filas)
        print("Validacion del catalogo:")
        for cam in CAMARAS + sorted(set(cuenta) - set(CAMARAS)):
            if cam in cuenta:
                tams = ", ".join(f"{a}x{b}" for a, b, _ in tam_por_cam.get(cam, {}))
                print(f"  {cam:9s} {cuenta[cam]:5d} fotos  {tams}")
        print(f"  total {len(filas)} fotos")
    for a in avisos:
        if not getattr(args, "silencioso", False):
            print(f"  aviso: {a}")
    if errores:
        print(f"\nFALLO: {len(errores)} problema(s):", file=sys.stderr)
        for e in errores[:50]:
            print(f"  - {e}", file=sys.stderr)
        if len(errores) > 50:
            print(f"  ... y {len(errores) - 50} mas", file=sys.stderr)
        return 1
    print("Catalogo valido.")
    return 0


def _sha(ruta):
    h = hashlib.sha256()
    try:
        with open(ruta, "rb") as f:
            for bloque in iter(lambda: f.read(1 << 20), b""):
                h.update(bloque)
    except OSError:
        return ""
    return h.hexdigest()


def _mapear_hash(rutas, procesos):
    if procesos <= 1 or len(rutas) < 40:
        return [_sha(r) for r in rutas]
    with ProcessPoolExecutor(max_workers=procesos) as ex:
        return list(ex.map(_sha, rutas, chunksize=8))


# --------------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(prog="catalogo", description="Catalogo de fotos del mapa del campus")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("construir", help="(Mac) arma fotos/ con enlaces y catalogo.csv")
    c.add_argument("--ordenado", required=True, help="carpeta 'ordenado' con clasificacion.csv")
    c.add_argument("--viejas", required=True, help="carpeta con las fotos del dron del 28-oct")
    c.add_argument("--salida", required=True, help="carpeta del paquete (staging)")
    c.add_argument("--forzar", action="store_true", help="rehacer si la salida ya existe")
    c.add_argument("--procesos", type=int, default=0)
    c.add_argument("--sin-hash", action="store_true", help="no calcular sha256 (solo pruebas)")
    c.add_argument("--config", default=None, help="(sin uso; por compatibilidad)")
    v = sub.add_parser("validar", help="(servidor) comprueba catalogo y fotos")
    v.add_argument("--catalogo", required=True)
    v.add_argument("--fotos", required=True)
    v.add_argument("--hashes", action="store_true")
    v.add_argument("--procesos", type=int, default=0)
    v.add_argument("--config", default=None, help="(sin uso; por compatibilidad)")
    a = ap.parse_args(argv)
    return construir(a) if a.cmd == "construir" else validar(a)


if __name__ == "__main__":
    sys.exit(main())
