"""Image retrieval (DINOv2-small global descriptors) and construction of the list of image pairs to match.

  retrieval pares --catalogo C --fotos F --salida pares.txt [--detecciones marcas/detecciones.json] [--config campus.json]
                  [--trabajo $TRAB] [--pesos DIR] [--dispositivo cuda|cpu]

Descriptors: DINOv2 ViT-S/14 (official facebookresearch weights, Apache-2.0) at long side `retrieval.resize` (448; the short side is
rounded to a multiple of 14). Descriptor = [L2-normalised CLS | L2-normalised mean of the patch tokens], re-normalised (768 dims), stored in
<trabajo>/globales.h5 (resumable). The ViT is implemented here (small, loads the official state dict as is) so that retrieval does not
depend on torch.hub or on optional packages.

Pairs (a b per line, names = `imagen` column of the catalogue; a comes before b in catalogue order; sorted; no duplicates):
  (i)   K most similar photos of every photo (retrieval.vecinos, 100)
  (ii)  +-ventana_tiempo (30) neighbours by `orden` inside the same `sesion`
  (iii) drone GPS neighbours (<= vecinos_gps_dron_m = 60 m, at most vecinos_gps_max nearest per photo)
  (iv)  phone <-> drone: for every phone photo its pares_dron_telefono (30) most similar drone photos, and the reverse
  (v)   photos that see the same marker: up to pares_por_marca (40) pairs per id, cross-camera pairs first (per-photo cap)
  (vi)  dron1028 <-> dron1111: the 30 most similar of the other flight, both ways
"""
import argparse
import collections
import json
import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from . import pesos as _pesos
from .aprendidos_comun import (abrir_rgb, cargar_config, elegir_dispositivo, escribir_json_atomico, es_dron, eta_texto, flotante,
                               leer_catalogo, log as _log, ruta_foto)

MODULO = "retrieval"
DEFECTOS = {"modelo": "dinov2_vits14", "vecinos": 100, "ventana_tiempo": 30, "vecinos_gps_dron_m": 60.0, "vecinos_gps_max": 40,
            "vecinos_gps_tel_dron_m": 50.0, "pares_dron_telefono": 30, "pares_por_marca": 40, "pares_dron_dron": 30, "resize": 448,
            "tope_por_foto_marca": 4}
PESO = "dinov2_vits14_pretrain.pth"
TIPOS = ["similares", "tiempo", "gps", "dron_tel", "marcas", "dron_epocas"]


def log(msg):
    _log(MODULO, msg)


# ---------------------------------------------------------------- DINOv2 ViT-S/14 (compatible with the official state dict)

def _crear_vit(torch, nn):
    class Block(nn.Module):
        def __init__(self, d, heads):
            super().__init__()
            self.norm1 = nn.LayerNorm(d, eps=1e-6)
            self.attn = nn.Module()
            self.attn.qkv = nn.Linear(d, 3 * d)
            self.attn.proj = nn.Linear(d, d)
            self.ls1 = nn.Module(); self.ls1.gamma = nn.Parameter(torch.ones(d))
            self.norm2 = nn.LayerNorm(d, eps=1e-6)
            self.mlp = nn.Module(); self.mlp.fc1 = nn.Linear(d, 4 * d); self.mlp.fc2 = nn.Linear(4 * d, d)
            self.ls2 = nn.Module(); self.ls2.gamma = nn.Parameter(torch.ones(d))
            self.h = heads

        def forward(self, x):
            B, N, D = x.shape
            qkv = self.attn.qkv(self.norm1(x)).reshape(B, N, 3, self.h, D // self.h).permute(2, 0, 3, 1, 4)
            a = torch.nn.functional.scaled_dot_product_attention(qkv[0], qkv[1], qkv[2])
            x = x + self.ls1.gamma * self.attn.proj(a.transpose(1, 2).reshape(B, N, D))
            return x + self.ls2.gamma * self.mlp.fc2(torch.nn.functional.gelu(self.mlp.fc1(self.norm2(x))))

    class ViT(nn.Module):
        def __init__(self, d=384, depth=12, heads=6, patch=14, grid=37):
            super().__init__()
            self.patch = patch
            self.cls_token = nn.Parameter(torch.zeros(1, 1, d))
            self.pos_embed = nn.Parameter(torch.zeros(1, grid * grid + 1, d))
            self.mask_token = nn.Parameter(torch.zeros(1, d))
            self.patch_embed = nn.Module(); self.patch_embed.proj = nn.Conv2d(3, d, patch, patch)
            self.blocks = nn.ModuleList([Block(d, heads) for _ in range(depth)])
            self.norm = nn.LayerNorm(d, eps=1e-6)
            self.grid = grid

        def forward_features(self, x):
            B, _, H, W = x.shape
            h0, w0 = H // self.patch, W // self.patch
            t = self.patch_embed.proj(x).flatten(2).transpose(1, 2)
            pe = self.pos_embed[:, 1:].reshape(1, self.grid, self.grid, -1).permute(0, 3, 1, 2)
            # same call as the official code (scale_factor with a +0.1 offset against float error), so features match the reference
            pe = torch.nn.functional.interpolate(pe.float(), scale_factor=((h0 + 0.1) / self.grid, (w0 + 0.1) / self.grid), mode="bicubic")
            pe = pe.permute(0, 2, 3, 1).reshape(1, h0 * w0, -1).to(t.dtype)
            t = torch.cat([self.cls_token.expand(B, -1, -1), t], 1) + torch.cat([self.pos_embed[:, :1], pe], 1)
            for b in self.blocks:
                t = b(t)
            return self.norm(t)

    return ViT


def cargar_dino(dispositivo, directorio_pesos=None):
    import torch
    from torch import nn
    m = _crear_vit(torch, nn)()
    m.load_state_dict(_pesos.cargar_estado(PESO, directorio_pesos), strict=True)
    return m.to(dispositivo).eval()


def descriptor_global(vit, x):
    """x (B,3,H,W) normalised -> (B, 768) [CLS | mean(patch tokens)], L2-normalised."""
    import torch
    import torch.nn.functional as F
    t = vit.forward_features(x)
    cls = F.normalize(t[:, 0], dim=-1)
    pt = t[:, 1:]
    avg = F.normalize(pt.mean(1), dim=-1)  # plain average of the patch tokens (GeM needs positive features; DINOv2 tokens are signed)
    return F.normalize(torch.cat([cls, avg], -1), dim=-1)


def tamano_dino(ancho, alto, lado):
    s = float(lado) / max(ancho, alto)
    w, h = max(14, int(round(ancho * s / 14)) * 14), max(14, int(round(alto * s / 14)) * 14)
    return w, h


def _cargar_pequena(ruta, lado):
    """Decode (JPEG draft mode: DCT downscale, much faster for 12 MP) and resize to a multiple of 14."""
    import cv2
    from PIL import Image
    with Image.open(ruta) as im:
        W, H = im.size
        w, h = tamano_dino(W, H, lado)
        im.draft("RGB", (w, h))
        im.load()
        a = np.asarray(im.convert("RGB"))
    if a.shape[1] != w or a.shape[0] != h:
        a = cv2.resize(a, (w, h), interpolation=cv2.INTER_AREA)
    return a


def calcular_globales(cat, fotos, ruta_h5, cfg, dispositivo, directorio_pesos, lote=16):
    """Fill globales.h5 (resumable). Returns the (N, D) float32 matrix in catalogue order."""
    import h5py
    import torch
    nombres = [r["imagen"] for r in cat]
    D = 768
    if os.path.exists(ruta_h5):
        with h5py.File(ruta_h5, "a") as f:
            if list(f["nombres"].asstr()[()]) != nombres or int(f.attrs["resize"]) != int(cfg["resize"]):
                log("globales.h5 no corresponde a este catalogo/resize: se rehace")
                del f["nombres"], f["desc"], f["hecho"]
                f.create_dataset("nombres", data=np.array(nombres, dtype=object), dtype=h5py.string_dtype("utf-8"))
                f.create_dataset("desc", shape=(len(nombres), D), dtype=np.float16)
                f.create_dataset("hecho", shape=(len(nombres),), dtype=np.uint8)
                f.attrs["resize"] = int(cfg["resize"])
    else:
        with h5py.File(ruta_h5, "w") as f:
            f.create_dataset("nombres", data=np.array(nombres, dtype=object), dtype=h5py.string_dtype("utf-8"))
            f.create_dataset("desc", shape=(len(nombres), D), dtype=np.float16)
            f.create_dataset("hecho", shape=(len(nombres),), dtype=np.uint8)
            f.attrs["resize"] = int(cfg["resize"])
            f.attrs["modelo"] = cfg["modelo"]
    with h5py.File(ruta_h5, "r") as f:
        hecho = f["hecho"][()].astype(bool)
    pend = [i for i in range(len(nombres)) if not hecho[i]]
    log("descriptores globales: %d fotos, %d por calcular" % (len(nombres), len(pend)))
    if pend:
        vit = cargar_dino(dispositivo, directorio_pesos)
        mean = torch.tensor([0.485, 0.456, 0.406], device=dispositivo).view(1, 3, 1, 1)
        std = torch.tensor([0.229, 0.224, 0.225], device=dispositivo).view(1, 3, 1, 1)
        ex = ThreadPoolExecutor(max_workers=4)
        t0 = time.time()
        guardar = []
        try:
            futs = {i: ex.submit(_cargar_pequena, ruta_foto(fotos, nombres[i]), cfg["resize"]) for i in pend[:64]}
            sig = 64
            grupo = collections.defaultdict(list)  # (h, w) -> [(i, array)]
            def procesar(clave):
                items = grupo.pop(clave)
                x = torch.from_numpy(np.stack([a for _, a in items])).to(dispositivo).permute(0, 3, 1, 2).float() / 255.0
                with torch.inference_mode():
                    d = descriptor_global(vit, (x - mean) / std).float().cpu().numpy()
                for (i, _), v in zip(items, d):
                    guardar.append((i, v))
            for k, i in enumerate(pend):
                a = futs.pop(i).result()
                if sig < len(pend):
                    futs[pend[sig]] = ex.submit(_cargar_pequena, ruta_foto(fotos, nombres[pend[sig]]), cfg["resize"]); sig += 1
                grupo[a.shape[:2]].append((i, a))
                if len(grupo[a.shape[:2]]) >= lote:
                    procesar(a.shape[:2])
                if len(guardar) >= 200 or k == len(pend) - 1:
                    for c in list(grupo):
                        procesar(c)
                    with h5py.File(ruta_h5, "a") as f:
                        for j, v in guardar:
                            f["desc"][j] = v.astype(np.float16)
                            f["hecho"][j] = 1
                    guardar.clear()
                    vel = (k + 1) / max(time.time() - t0, 1e-6)
                    log("globales %d/%d (%.1f img/s, faltan ~%s)" % (k + 1, len(pend), vel, eta_texto((len(pend) - k - 1) / vel)))
        finally:
            ex.shutdown(wait=False, cancel_futures=True)
    with h5py.File(ruta_h5, "r") as f:
        return f["desc"][()].astype(np.float32)


# ---------------------------------------------------------------- pair construction (pure numpy, tested without models)

def enu_metros(lat, lon, lat0, lon0):
    k = 111320.0
    return np.stack([(np.asarray(lon) - lon0) * k * math.cos(math.radians(lat0)), (np.asarray(lat) - lat0) * k], -1)


def _topk(sim, filas, cols, k):
    """For each row index in `filas`, the k best columns among `cols` (index arrays into the full matrix), excluding itself."""
    out = []
    if len(cols) == 0 or len(filas) == 0:
        return out
    cols = np.asarray(cols)
    sub = sim[np.ix_(filas, cols)].copy()
    for r, i in enumerate(filas):
        sub[r, cols == i] = -np.inf
    kk = min(k, len(cols))
    idx = np.argpartition(-sub, kk - 1, axis=1)[:, :kk] if kk < len(cols) else np.tile(np.arange(len(cols)), (len(filas), 1))
    for r, i in enumerate(filas):
        for c in idx[r]:
            if np.isfinite(sub[r, c]):
                out.append((int(i), int(cols[c])))
    return out


def construir_pares(cat, sim, cfg, detecciones=None):
    """cat: catalogue rows; sim: (N,N) similarity. -> (sorted list of (i, j) with i<j, dict type -> set of pairs)."""
    N = len(cat)
    camaras = [r["camara"] for r in cat]
    dron = np.array([es_dron(c) for c in camaras])
    por_tipo = {t: set() for t in TIPOS}

    def anadir(tipo, i, j):
        if i != j:
            por_tipo[tipo].add((min(i, j), max(i, j)))

    for i, j in _topk(sim, np.arange(N), np.arange(N), int(cfg["vecinos"])):
        anadir("similares", i, j)
    # time neighbours in the same session
    ses = collections.defaultdict(list)
    for i, r in enumerate(cat):
        o = flotante(r.get("orden"))
        if r.get("sesion") and o is not None:
            ses[r["sesion"]].append((o, i))
    w = int(cfg["ventana_tiempo"])
    for lista in ses.values():
        lista.sort()
        for p, (_, i) in enumerate(lista):
            for q in range(max(0, p - w), min(len(lista), p + w + 1)):
                anadir("tiempo", i, lista[q][1])
    # drone GPS neighbours (and phone-drone if a phone ever has GPS)
    lat = np.array([flotante(r.get("lat"), np.nan) for r in cat]); lon = np.array([flotante(r.get("lon"), np.nan) for r in cat])
    con_gps = np.isfinite(lat) & np.isfinite(lon)
    if con_gps.any():
        pos = enu_metros(lat, lon, np.nanmean(lat), np.nanmean(lon))
        g = np.where(dron & con_gps)[0]
        for a_idx, i in enumerate(g):
            d = np.linalg.norm(pos[g] - pos[i], axis=1)
            orden = np.argsort(d)
            n = 0
            for q in orden:
                if g[q] == i:
                    continue
                if d[q] > float(cfg["vecinos_gps_dron_m"]) or n >= int(cfg["vecinos_gps_max"]):
                    break
                anadir("gps", i, int(g[q])); n += 1
        tel_gps = np.where(~dron & con_gps)[0]
        for i in tel_gps:
            for j in g:
                if np.linalg.norm(pos[i] - pos[j]) <= float(cfg["vecinos_gps_tel_dron_m"]):
                    anadir("gps", int(i), int(j))
    # phone <-> drone by similarity
    tel_i, dron_i = np.where(~dron)[0], np.where(dron)[0]
    k = int(cfg["pares_dron_telefono"])
    for i, j in _topk(sim, tel_i, dron_i, k) + _topk(sim, dron_i, tel_i, k):
        anadir("dron_tel", i, j)
    # drone flights against each other
    a_i = np.array([i for i in dron_i if camaras[i] == "dron1028"], dtype=int)
    b_i = np.array([i for i in dron_i if camaras[i] == "dron1111"], dtype=int)
    kd = int(cfg["pares_dron_dron"])
    for i, j in _topk(sim, a_i, b_i, kd) + _topk(sim, b_i, a_i, kd):
        anadir("dron_epocas", i, j)
    # shared markers
    if detecciones:
        indice = {r["imagen"]: i for i, r in enumerate(cat)}
        por_id = collections.defaultdict(set)
        for nombre, dets in detecciones.items():
            i = indice.get(nombre)
            if i is None:
                continue
            for d in dets:
                mid = d.get("id") if isinstance(d, dict) else d
                if mid is not None and 0 <= int(mid) < 12:
                    por_id[int(mid)].add(i)
        for mid, s in sorted(por_id.items()):
            s = sorted(s)
            cand = [(0 if camaras[i] != camaras[j] else 1, -float(sim[i, j]), i, j) for x, i in enumerate(s) for j in s[x + 1:]]
            cand.sort()
            usados = collections.Counter(); n = 0
            for _, _, i, j in cand:
                if n >= int(cfg["pares_por_marca"]):
                    break
                if usados[i] >= int(cfg["tope_por_foto_marca"]) or usados[j] >= int(cfg["tope_por_foto_marca"]):
                    continue
                anadir("marcas", i, j); usados[i] += 1; usados[j] += 1; n += 1
    todos = sorted(set().union(*por_tipo.values()))
    return todos, por_tipo


def estadisticas(cat, todos, por_tipo):
    camaras = [r["camara"] for r in cat]
    por_cam = collections.Counter("%s-%s" % tuple(sorted((camaras[i], camaras[j]))) for i, j in todos)
    return {"n_pares": len(todos), "por_tipo": {t: len(s) for t, s in por_tipo.items()}, "por_camaras": dict(sorted(por_cam.items()))}


# ---------------------------------------------------------------- command

def pares(args):
    cfg = cargar_config(args.config, "retrieval", DEFECTOS)
    _pesos.configurar_offline(args.pesos)
    cat = leer_catalogo(args.catalogo)
    trab = args.trabajo or os.path.dirname(os.path.abspath(args.salida))
    os.makedirs(trab, exist_ok=True)
    disp = elegir_dispositivo(args.dispositivo)
    desc = calcular_globales(cat, args.fotos, os.path.join(trab, "globales.h5"), cfg, disp, args.pesos)
    sim = desc @ desc.T
    det = None
    if args.detecciones and os.path.isfile(args.detecciones):
        with open(args.detecciones, encoding="utf-8") as f:
            det = json.load(f)
        log("detecciones de marcas: %d fotos" % len(det))
    elif args.detecciones:
        log("AVISO: no existe %s: se sigue sin pares por marcas" % args.detecciones)
    todos, por_tipo = construir_pares(cat, sim, cfg, det)
    nombres = [r["imagen"] for r in cat]
    tmp = args.salida + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("\n".join("%s %s" % (nombres[i], nombres[j]) for i, j in todos) + "\n")
    os.replace(tmp, args.salida)
    st = estadisticas(cat, todos, por_tipo)
    escribir_json_atomico(os.path.splitext(args.salida)[0] + "-estadisticas.json", st)
    log("pares: %d en total" % st["n_pares"])
    for t in TIPOS:
        log("  tipo %-12s %d" % (t, st["por_tipo"][t]))
    for k, v in st["por_camaras"].items():
        log("  camaras %-18s %d" % (k, v))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="retrieval", description="Descriptores globales DINOv2 y lista de pares.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("pares")
    c.add_argument("--catalogo", required=True)
    c.add_argument("--fotos", required=True)
    c.add_argument("--salida", required=True)
    c.add_argument("--detecciones", default=None)
    c.add_argument("--trabajo", default=None, help="carpeta de globales.h5 (por defecto, la de --salida)")
    c.add_argument("--config", default=None)
    c.add_argument("--pesos", default=None)
    c.add_argument("--dispositivo", default="auto")
    args = ap.parse_args(argv)
    return pares(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
