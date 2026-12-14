"""Helpers shared by the learned-feature modules (retrieval, extraer, emparejar, colmap_base, roma).

COORDINATE CONVENTION (the one thing that must never be wrong): COLMAP puts the origin at the top-left CORNER of the top-left pixel,
so the centre of pixel (i, j) is (j + 0.5, i + 0.5). Detectors that report pixel centres at integers (kornia ALIKED/DISK) need +0.5.
Resizing an image of width W to width w maps a COLMAP coordinate x_small to x_small * (W / w) (corners map to corners).
"""
import csv
import json
import os
import sys
import time

import numpy as np

COLUMNAS_OBLIGATORIAS = ("imagen", "camara")


def log(modulo, msg):
    print("[%s] %s: %s" % (time.strftime("%H:%M:%S"), modulo, msg), flush=True)


def es_dron(camara):
    return str(camara).startswith("dron")


def cargar_config(ruta, seccion, defaults):
    """defaults updated with config[seccion] (config may be None / missing file / missing section)."""
    cfg = dict(defaults)
    if ruta:
        if not os.path.isfile(ruta):
            raise FileNotFoundError("no existe el archivo de configuracion: %s" % ruta)
        with open(ruta, encoding="utf-8") as f:
            todo = json.load(f)
        cfg.update(todo.get(seccion, {}) or {})
    return cfg


def leer_json_seccion(ruta, seccion):
    if not ruta or not os.path.isfile(ruta):
        return {}
    with open(ruta, encoding="utf-8") as f:
        return json.load(f).get(seccion, {}) or {}


def leer_catalogo(ruta):
    """catalogo.csv -> list of dict (strings), in file order. Validates the columns the learned modules need."""
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        filas = list(csv.DictReader(f))
    if not filas:
        raise ValueError("el catalogo esta vacio: %s" % ruta)
    for c in COLUMNAS_OBLIGATORIAS:
        if c not in filas[0]:
            raise ValueError("al catalogo le falta la columna '%s'" % c)
    nombres = [r["imagen"] for r in filas]
    if len(set(nombres)) != len(nombres):
        raise ValueError("el catalogo tiene nombres de imagen repetidos")
    return filas


def flotante(v, defecto=None):
    try:
        if v is None or str(v).strip() == "":
            return defecto
        x = float(v)
        return x if np.isfinite(x) else defecto
    except ValueError:
        return defecto


def ruta_foto(fotos, imagen):
    return os.path.join(fotos, *imagen.split("/"))


def abrir_rgb(ruta, avisar=None):
    """Open a photo as an RGB uint8 array (H, W, 3) ignoring EXIF orientation; `avisar(msg)` is called if the orientation is not 1."""
    from PIL import Image
    with Image.open(ruta) as im:
        if avisar is not None:
            try:
                o = int(im.getexif().get(0x0112) or 1)
            except Exception:
                o = 1
            if o != 1:
                avisar("la foto %s trae orientacion EXIF %d (se ignora: se procesa tal como esta guardada)" % (ruta, o))
        im.load()
        return np.asarray(im.convert("RGB"))


def elegir_dispositivo(nombre):
    """'cuda' | 'cpu' | 'mps' | 'auto' -> torch.device (cuda requested but unavailable raises: better to stop than run 20 h on CPU)."""
    import torch
    if nombre in (None, "", "auto"):
        nombre = "cuda" if torch.cuda.is_available() else "cpu"
    if nombre.startswith("cuda") and not torch.cuda.is_available():
        raise RuntimeError("se pidio --dispositivo cuda pero torch no ve ninguna GPU (usa --dispositivo cpu para probar)")
    return torch.device(nombre)


def escribir_json_atomico(ruta, datos):
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=1, sort_keys=True)
    os.replace(tmp, ruta)


def hash_texto_archivo(ruta, bloque=8 << 20):
    import hashlib
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        while True:
            b = f.read(bloque)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def leer_pares(ruta):
    """pares.txt -> list of (a, b) in file order (blank lines and '#' comments skipped; a == b and exact duplicates dropped)."""
    out, vistos = [], set()
    with open(ruta, encoding="utf-8") as f:
        for n, linea in enumerate(f, 1):
            t = linea.split()
            if not t or t[0].startswith("#"):
                continue
            if len(t) != 2:
                raise ValueError("%s:%d: se esperaban dos nombres por linea" % (ruta, n))
            a, b = t
            if a == b or (a, b) in vistos:
                continue
            vistos.add((a, b))
            out.append((a, b))
    return out


def eta_texto(seg):
    seg = int(max(seg, 0))
    return "%dh%02dm" % (seg // 3600, (seg % 3600) // 60)


def stderr(msg):
    sys.stderr.write(msg + "\n")
