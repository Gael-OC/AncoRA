"""RoMa v1 dense matching added on top of a learned-feature COLMAP database (MIT code + official weights, DINOv2 ViT-L/14 encoder).

  roma anadir --base-run ID --catalogo C --fotos F --salida DIR [--trabajo $TRAB] [--pares pares.txt] [--config campus.json]
              [--pesos DIR] [--dispositivo cuda|cpu] [--max-pares N] [--k 5000] [--celda 3.0]

What it does:
 1. picks pairs from the retrieval list that need help in <trabajo>/<ID>/database.db: drone<->phone pairs and weak pairs (few verified
    inliers although the raw matcher found something). Criterion: verified inliers < roma.inliers_debil (60) and (drone<->phone, or raw
    matches >= roma.matches_min (8)). Drone<->phone first, then by raw matches; at most roma.max_pares (20000).
 2. runs RoMa on every selected pair (resumable, results in <salida>/roma_pares.h5) and keeps the K most certain correspondences.
 3. quantises the correspondences of every image to unique keypoints (cell of roma.celda px, mean position; one-to-one per pair; at most roma.max_nuevos per image),
    appends them as NEW keypoints (after the original ones, so the old matches stay valid) to a COPY of the database
    (<salida>/database.db) and writes the pair matches (old raw matches + RoMa ones) through `matches_importer --match_type raw`.
Everything RoMa-related is isolated: if the `romatch` package or a weight is missing/fails the command exits with code 3 after printing why,
and the caller continues without RoMa. RoMa coordinates are already in COLMAP convention (normalised [-1,1] with align_corners=False).
"""
import argparse
import collections
import os
import shutil
import sqlite3
import sys
import time

import numpy as np

from . import pesos as _pesos
from .aprendidos_comun import (abrir_rgb, cargar_config, elegir_dispositivo, es_dron, escribir_json_atomico, eta_texto, leer_catalogo,
                               leer_pares, log as _log, ruta_foto)
from .colmap_base import DEFECTOS as _DEF_BASE, escribir_lista_raw, importar_pares_raw, pair_id

MODULO = "roma"
DEFECTOS = {"habilitado": True, "max_pares": 20000, "k": 5000, "celda": 3.0, "max_nuevos": 30000, "inliers_debil": 60, "matches_min": 8,
            "coarse_res": 560, "upsample_res": 864, "max_error": 6.0, "lado_cache": 1728, "bloque": 200}
SALIDA_EXITO, SALIDA_NO_DISPONIBLE = 0, 3


def log(msg):
    _log(MODULO, msg)


class RomaNoDisponible(Exception):
    pass


# ---------------------------------------------------------------- pair selection (pure sqlite/numpy)

def leer_estado_pares(db):
    """-> (names {id: name}, raw {(id1,id2): n}, inliers {(id1,id2): n})."""
    con = sqlite3.connect(db)
    try:
        names = {i: n for i, n in con.execute("select image_id, name from images")}
        dec = lambda pid: (pid // 2147483647, pid % 2147483647)
        raw = {dec(p): r for p, r in con.execute("select pair_id, rows from matches")}
        inl = {dec(p): r for p, r in con.execute("select pair_id, rows from two_view_geometries")}
    finally:
        con.close()
    return names, raw, inl


def seleccionar_pares(db, pares, cat, cfg):
    """pares: list of (name_a, name_b). -> list of (name_a, name_b, motivo) sorted by priority, capped at max_pares."""
    names, raw, inl = leer_estado_pares(db)
    ids = {n: i for i, n in names.items()}
    cam = {r["imagen"]: r["camara"] for r in cat}
    cand = []
    for a, b in pares:
        if a not in ids or b not in ids:
            continue
        k = (min(ids[a], ids[b]), max(ids[a], ids[b]))
        n_raw, n_inl = raw.get(k, 0), inl.get(k, 0)
        if n_inl >= int(cfg["inliers_debil"]):
            continue
        dt = es_dron(cam.get(a, "")) != es_dron(cam.get(b, ""))
        if dt:
            cand.append((0, -n_raw, a, b, "dron_tel"))
        elif n_raw >= int(cfg["matches_min"]):
            cand.append((1, -n_raw, a, b, "debil"))
    cand.sort()
    return [(a, b, m) for _, _, a, b, m in cand[:int(cfg["max_pares"])]]


# ---------------------------------------------------------------- quantisation (pure numpy)

def cuantizar(coords_por_imagen, celda, max_nuevos):
    """coords_por_imagen: {name: [arrays (n,2)]} -> {name: (new_xy float32 (m,2), lookup function)}.
    Returns {name: (xy (m,2), keys sorted int64 (m,), key->index via searchsorted)} where a point maps to its cell key."""
    out = {}
    for n, lista in coords_por_imagen.items():
        xy = np.concatenate(lista).astype(np.float64)
        cx, cy = np.floor(xy[:, 0] / celda).astype(np.int64), np.floor(xy[:, 1] / celda).astype(np.int64)
        clave = cx * 1000003 + cy
        uniq, inv, cuenta = np.unique(clave, return_inverse=True, return_counts=True)
        if len(uniq) > max_nuevos:
            keep = np.sort(np.argsort(-cuenta, kind="stable")[:max_nuevos])
        else:
            keep = np.arange(len(uniq))
        suma = np.zeros((len(uniq), 2)); np.add.at(suma, inv, xy)
        medias = suma / cuenta[:, None]
        out[n] = (medias[keep].astype(np.float32), uniq[keep])
    return out


def clave_celda(xy, celda):
    return np.floor(xy[:, 0] / celda).astype(np.int64) * 1000003 + np.floor(xy[:, 1] / celda).astype(np.int64)


def indices_en(keys_ordenadas, claves):
    """Index of every key in the sorted array, -1 where the cell was dropped."""
    pos = np.searchsorted(keys_ordenadas, claves)
    pos = np.clip(pos, 0, max(len(keys_ordenadas) - 1, 0))
    ok = (len(keys_ordenadas) > 0) & (keys_ordenadas[pos] == claves) if len(keys_ordenadas) else np.zeros(len(claves), bool)
    return np.where(ok, pos, -1)


def uno_a_uno(ia, ib, cert):
    """Keep one correspondence per keypoint on each side (highest certainty first). Dense matches collapse into the same cell, and COLMAP
    discards whole tracks when one keypoint is matched to several points of the other image."""
    orden = np.argsort(-cert, kind="stable")
    ia, ib = ia[orden], ib[orden]
    _, p = np.unique(ia, return_index=True)
    ia, ib = ia[np.sort(p)], ib[np.sort(p)]
    _, p = np.unique(ib, return_index=True)
    return np.stack([ia[np.sort(p)], ib[np.sort(p)]], 1).astype(np.int64)


# ---------------------------------------------------------------- RoMa model

class Roma:
    def __init__(self, dispositivo, cfg, directorio_pesos):
        try:
            import torch
            from romatch import roma_outdoor
        except Exception as e:  # missing package, missing torchvision/einops/loguru ...
            raise RomaNoDisponible("no se pudo importar romatch (%s: %s)" % (type(e).__name__, e))
        try:
            w = _pesos.cargar_estado("roma_outdoor.pth", directorio_pesos)
            d = _pesos.cargar_estado("dinov2_vitl14_pretrain.pth", directorio_pesos)
            amp = torch.float16 if dispositivo.type == "cuda" else torch.float32
            self.m = roma_outdoor(dispositivo, weights=w, dinov2_weights=d, coarse_res=int(cfg["coarse_res"]),
                                  upsample_res=int(cfg["upsample_res"]), amp_dtype=amp, use_custom_corr=False)
        except Exception as e:
            raise RomaNoDisponible("no se pudo construir RoMa (%s: %s)" % (type(e).__name__, e))
        self.torch, self.dev, self.k = torch, dispositivo, int(cfg["k"])

    def emparejar(self, im_a, im_b, tam_a, tam_b):
        """PIL images (any size) + original sizes (W, H). -> (xyA (K,2), xyB (K,2), certeza (K,)) in COLMAP pixels of the originals."""
        t = self.torch
        with t.inference_mode():
            warp, cert = self.m.match(im_a, im_b, device=self.dev)
            mt, c = self.m.sample(warp, cert, num=self.k)
            ka, kb = self.m.to_pixel_coordinates(mt, tam_a[1], tam_a[0], tam_b[1], tam_b[0])
        return ka.float().cpu().numpy(), kb.float().cpu().numpy(), c.float().cpu().numpy()


def _cargar_pil(ruta, lado):
    """Photo as a PIL image whose long side is <= lado (keeps aspect), plus its original (W, H)."""
    from PIL import Image
    with Image.open(ruta) as im:
        W, H = im.size
        s = min(1.0, lado / max(W, H))
        if s < 1:
            im.draft("RGB", (int(W * s), int(H * s)))
        im = im.convert("RGB")
        if s < 1:
            im = im.resize((max(1, round(W * s)), max(1, round(H * s))), Image.LANCZOS)
        return im, (W, H)


# ---------------------------------------------------------------- command

def anadir(args):
    import h5py
    cfg = cargar_config(args.config, "roma", DEFECTOS)
    for k, v in (("max_pares", args.max_pares), ("k", args.k), ("celda", args.celda)):
        if v:
            cfg[k] = v
    if not cfg.get("habilitado", True):
        log("RoMa deshabilitado en la configuracion")
        return SALIDA_NO_DISPONIBLE
    _pesos.configurar_offline(args.pesos)
    trab = os.path.abspath(args.trabajo or os.path.dirname(os.path.abspath(args.salida)))
    base = args.base_db or os.path.join(trab, args.base_run, "database.db")
    if not os.path.isfile(base):
        log("ERROR: no existe la base %s" % base)
        return 2
    salida = os.path.abspath(args.salida)
    os.makedirs(salida, exist_ok=True)
    cat = leer_catalogo(args.catalogo)
    lista_pares = args.pares or os.path.join(trab, "pares.txt")
    sel = seleccionar_pares(base, leer_pares(lista_pares), cat, cfg)
    n_dt = sum(1 for s in sel if s[2] == "dron_tel")
    log("pares elegidos para RoMa: %d (%d dron-telefono, %d debiles) de la base %s" % (len(sel), n_dt, len(sel) - n_dt, base))
    if not sel:
        log("no hay pares que ayudar: no se agrega nada")
        return SALIDA_NO_DISPONIBLE
    try:
        disp = elegir_dispositivo(args.dispositivo)
        modelo = Roma(disp, cfg, args.pesos)
    except RomaNoDisponible as e:
        log("RoMa NO DISPONIBLE: %s. El orquestador sigue sin RoMa." % e)
        return SALIDA_NO_DISPONIBLE
    except Exception as e:
        log("RoMa fallo al iniciar (%s: %s). El orquestador sigue sin RoMa." % (type(e).__name__, e))
        return SALIDA_NO_DISPONIBLE

    # ---- 2. dense matching, resumable
    ruta_h5 = os.path.join(salida, "roma_pares.h5")
    firma = "%d|%d|%d|%d" % (len(sel), cfg["k"], cfg["coarse_res"], cfg["upsample_res"]) + "|" + sel[0][0] + sel[-1][1]
    hechos = 0
    if os.path.exists(ruta_h5):
        with h5py.File(ruta_h5, "a") as f:
            if f.attrs.get("firma") == firma:
                hechos = int(f.attrs["n_hechos"])
                for k in [k for k in f if int(k[1:]) >= hechos]:
                    del f[k]
            else:
                log("roma_pares.h5 es de otra seleccion: se rehace")
                os.remove(ruta_h5)
    if not os.path.exists(ruta_h5):
        with h5py.File(ruta_h5, "w") as f:
            f.attrs["firma"] = firma
            f.attrs["n_hechos"] = 0
    cache = collections.OrderedDict()

    def imagen(n):
        if n not in cache:
            cache[n] = _cargar_pil(ruta_foto(args.fotos, n), int(cfg["lado_cache"]))
            if len(cache) > 24:
                cache.popitem(last=False)
        return cache[n]

    t0, ult, fallos = time.time(), time.time(), 0
    try:
        i = hechos
        while i < len(sel):
            fin = min(i + int(cfg["bloque"]), len(sel))
            res = []
            for k in range(i, fin):
                a, b, _ = sel[k]
                (ia, ta), (ib, tb) = imagen(a), imagen(b)
                try:
                    res.append((k,) + modelo.emparejar(ia, ib, ta, tb))
                except Exception as e:
                    fallos += 1
                    log("AVISO: RoMa fallo en el par %s %s (%s: %s)" % (a, b, type(e).__name__, e))
                    if fallos > 20 and fallos > (k - hechos) // 2:
                        raise RomaNoDisponible("demasiados pares fallan")
                    res.append((k, np.zeros((0, 2), np.float32), np.zeros((0, 2), np.float32), np.zeros(0, np.float32)))
                if time.time() - ult > 30:
                    ult = time.time()
                    vel = (k + 1 - hechos) / max(ult - t0, 1e-6)
                    log("RoMa %d/%d pares (%.2f pares/s, faltan ~%s)" % (k + 1, len(sel), vel, eta_texto((len(sel) - k - 1) / max(vel, 1e-9))))
            with h5py.File(ruta_h5, "a") as f:
                for k, ka, kb, c in res:
                    g = f.create_group("p%d" % k)
                    g["a"], g["b"], g["c"] = ka, kb, c.astype(np.float16)
                f.attrs["n_hechos"] = fin
            i = fin
            if disp.type == "cuda":
                __import__("torch").cuda.empty_cache()
    except RomaNoDisponible as e:
        log("RoMa abandonado: %s" % e)
        return SALIDA_NO_DISPONIBLE
    except Exception as e:
        log("RoMa fallo (%s: %s). El orquestador sigue sin RoMa." % (type(e).__name__, e))
        return SALIDA_NO_DISPONIBLE
    log("RoMa termino %d pares en %s" % (len(sel), eta_texto(time.time() - t0)))

    # ---- 3. new keypoints + matches in a COPY of the base
    dbn = os.path.join(salida, "database.db")
    for p in (dbn, dbn + "-wal", dbn + "-shm"):
        if os.path.exists(p):
            os.remove(p)
    shutil.copy2(base, dbn)
    celda, max_nuevos = float(cfg["celda"]), int(cfg["max_nuevos"])
    coords = collections.defaultdict(list)
    with h5py.File(ruta_h5, "r") as f:
        for k, (a, b, _) in enumerate(sel):
            g = f["p%d" % k]
            if g["a"].shape[0]:
                coords[a].append(g["a"][()]); coords[b].append(g["b"][()])
    cuant = cuantizar(coords, celda, max_nuevos)
    con = sqlite3.connect(dbn)
    ids = {n: i for i, n in con.execute("select image_id, name from images")}
    n_viejos = {}
    for n, (xy, _) in cuant.items():
        iid = ids[n]
        rows, cols, data = con.execute("select rows, cols, data from keypoints where image_id=?", (iid,)).fetchone()
        viejo = np.frombuffer(data, np.float32).reshape(rows, cols) if rows else np.zeros((0, 6), np.float32)
        nuevo = np.zeros((len(xy), 6), np.float32)
        nuevo[:, :2] = xy; nuevo[:, 2] = 1; nuevo[:, 5] = 1
        todo = np.concatenate([viejo, nuevo]).astype(np.float32)
        con.execute("update keypoints set rows=?, cols=?, data=? where image_id=?", (len(todo), 6, todo.tobytes(), iid))
        con.execute("update descriptors set rows=?, data=? where image_id=?", (len(todo), np.zeros((len(todo), 128), np.uint8).tobytes(), iid))
        n_viejos[n] = rows
    # matches: old raw + RoMa, per selected pair
    names_por_id = {i: n for n, i in ids.items()}
    nuevas_total = 0

    def bloques():
        nonlocal nuevas_total
        with h5py.File(ruta_h5, "r") as f:
            for k, (a, b, _) in enumerate(sel):
                g = f["p%d" % k]
                ka, kb = g["a"][()], g["b"][()]
                if len(ka) == 0 or a not in cuant or b not in cuant:
                    continue
                ia = indices_en(cuant[a][1], clave_celda(ka, celda)); ib = indices_en(cuant[b][1], clave_celda(kb, celda))
                ok = (ia >= 0) & (ib >= 0)
                m = uno_a_uno(ia[ok], ib[ok], g["c"][()].astype(np.float32)[ok])
                m = m + np.array([n_viejos[a], n_viejos[b]])
                pid = pair_id(ids[a], ids[b])
                fila = con.execute("select rows, data from matches where pair_id=?", (pid,)).fetchone()
                if fila and fila[0]:
                    viejas = np.frombuffer(fila[1], np.uint32).reshape(-1, 2)
                    if ids[a] > ids[b]:
                        viejas = viejas[:, ::-1]  # stored as (smaller id, larger id)
                    m = np.unique(np.concatenate([viejas.astype(np.int64), m]), axis=0)
                con.execute("delete from matches where pair_id=?", (pid,))
                con.execute("delete from two_view_geometries where pair_id=?", (pid,))
                nuevas_total += len(m)
                yield a, b, m.astype(np.int64)
    con.commit()
    bloque = int(_DEF_BASE["bloque_pares"])
    gen = bloques()
    cfg_v = dict(_DEF_BASE, max_error=float(cfg["max_error"]))
    lista = os.path.join(salida, "pares_raw.txt")
    logc = os.path.join(salida, "roma_colmap.log")
    total_blq = 0
    while True:
        trozo = []
        for _ in range(bloque):
            x = next(gen, None)
            if x is None:
                break
            trozo.append(x)
        if not trozo:
            break
        con.commit()
        escribir_lista_raw(lista, trozo)
        importar_pares_raw(dbn, lista, cfg_v, logc)
        total_blq += len(trozo)
        log("pares RoMa importados y verificados: %d/%d" % (total_blq, len(sel)))
    con.close()
    if os.path.exists(lista):
        os.remove(lista)
    con = sqlite3.connect(dbn)
    ver_antes = sqlite3.connect(base).execute("select count(*) from two_view_geometries where rows>0").fetchone()[0]
    ver_desp = con.execute("select count(*) from two_view_geometries where rows>0").fetchone()[0]
    con.close()
    est = {"pares_roma": len(sel), "dron_tel": n_dt, "keypoints_nuevos": int(sum(len(v[0]) for v in cuant.values())),
           "pares_verificados_antes": ver_antes, "pares_verificados_despues": ver_desp}
    escribir_json_atomico(os.path.join(salida, "estado.json"), est)
    log("listo: %s" % est)
    return SALIDA_EXITO


def main(argv=None):
    ap = argparse.ArgumentParser(prog="roma", description="RoMa v1 denso sobre pares dron-telefono y pares debiles.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("anadir")
    c.add_argument("--base-run", default="", dest="base_run")
    c.add_argument("--base-db", default=None, dest="base_db", help="ruta directa a la base (en vez de <trabajo>/<run>/database.db)")
    c.add_argument("--catalogo", required=True)
    c.add_argument("--fotos", required=True)
    c.add_argument("--salida", required=True)
    c.add_argument("--trabajo", default=None)
    c.add_argument("--pares", default=None)
    c.add_argument("--config", default=None)
    c.add_argument("--pesos", default=None)
    c.add_argument("--dispositivo", default="auto")
    c.add_argument("--max-pares", type=int, default=0, dest="max_pares")
    c.add_argument("--k", type=int, default=0)
    c.add_argument("--celda", type=float, default=0.0)
    args = ap.parse_args(argv)
    return anadir(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
