"""LightGlue matching (kornia, official ALIKED / DISK checkpoints) over a list of image pairs.

  emparejar correr --extractor aliked|disk --features F.h5 --pares pares.txt --salida matches.h5
                   [--config campus.json] [--pesos DIR] [--dispositivo cuda|cpu] [--bloque 2000] [--max-pares N]

matches.h5 layout (compact; one group per pair would be slow with ~500 000 pairs):
  imagenes   (n_img,)   utf8 names, sorted
  pares      (n_par, 2) int32  indices into `imagenes`, in PROCESSING order (sorted by (a, b))
  n_matches  (n_par,)   uint32 matches of each pair (0 until the pair is done)
  indices    (total, 2) uint16/uint32  keypoint index in image a, in image b (concatenated, pair after pair)
  confianza  (total,)   float16 LightGlue matching score
  attrs: extractor, filter_threshold, pares_sha256, n_pares, n_hechos (pairs done), n_filas (valid rows of indices)
Resume: pairs are processed in the stored order; n_hechos/n_filas are updated after every block (default 2000 pairs), datasets are
truncated to n_filas on resume. Coordinates are never touched here: indices refer to the keypoints of features.h5.
"""
import argparse
import collections
import os
import sys
import time

import numpy as np

from . import pesos as _pesos
from .aprendidos_comun import cargar_config, elegir_dispositivo, eta_texto, hash_texto_archivo, leer_pares, log as _log
from .extraer import leer_imagen

MODULO = "emparejar"
DEFECTOS = {"filter_threshold": 0.1, "depth_confidence": -1, "width_confidence": -1, "fp16": True}
PESO_LG = {"aliked": "aliked_lightglue.pth", "disk": "disk_lightglue.pth"}


def log(msg):
    _log(MODULO, msg)


def cargar_lightglue(extractor, dispositivo, cfg, directorio_pesos=None):
    """kornia LightGlue built without any download, loaded from the local official checkpoint."""
    from kornia.feature import LightGlue
    lg = LightGlue(features=None, input_dim=128, filter_threshold=float(cfg["filter_threshold"]),
                   depth_confidence=float(cfg["depth_confidence"]), width_confidence=float(cfg["width_confidence"]),
                   mp=False)
    sd = _pesos.cargar_estado(PESO_LG[extractor], directorio_pesos)
    for i in range(lg.conf.n_layers):  # old checkpoint key names
        for a, b in ((f"self_attn.{i}", f"transformers.{i}.self_attn"), (f"cross_attn.{i}", f"transformers.{i}.cross_attn")):
            sd = {k.replace(a, b): v for k, v in sd.items()}
    inc = lg.load_state_dict(sd, strict=False)
    malas = [k for k in inc.missing_keys if k != "confidence_thresholds"]
    if malas:
        raise RuntimeError("los pesos de LightGlue no encajan: faltan %s" % malas[:5])
    return lg.to(dispositivo).eval()


class Emparejador:
    def __init__(self, extractor, dispositivo, cfg, directorio_pesos=None):
        import torch
        self.torch = torch
        self.dev = dispositivo
        self.lg = cargar_lightglue(extractor, dispositivo, cfg, directorio_pesos)
        self.mp = bool(cfg["fp16"]) and dispositivo.type == "cuda"

    def _datos(self, kp, desc, size):
        t = self.torch
        return {"keypoints": t.from_numpy(kp).float().to(self.dev)[None],
                "descriptors": t.from_numpy(desc).float().to(self.dev)[None],
                "image_size": t.tensor([[size[0], size[1]]], dtype=t.float32, device=self.dev)}

    def emparejar(self, fa, fb, mp=None):
        """fa, fb = (kp, desc, size). -> (indices Mx2 int64, scores M float32)."""
        t = self.torch
        if len(fa[0]) == 0 or len(fb[0]) == 0:
            return np.zeros((0, 2), np.int64), np.zeros(0, np.float32)
        self.lg.conf.mp = self.mp if mp is None else mp
        with t.inference_mode():
            out = self.lg({"image0": self._datos(*fa), "image1": self._datos(*fb)})
        m = out["matches"][0].cpu().numpy().astype(np.int64)
        s = out["scores"][0].float().cpu().numpy()
        return m, s

    def comprobar_fp16(self, fa, fb):
        """Compare fp16 (autocast) against fp32 on one real pair; fall back to fp32 if they disagree by > 10 % or give NaN."""
        if not self.mp:
            return
        m32, _ = self.emparejar(fa, fb, mp=False)
        m16, s16 = self.emparejar(fa, fb, mp=True)
        if np.isnan(s16).any() or abs(len(m16) - len(m32)) > 0.1 * max(len(m32), 1):
            log("fp16 inestable (%d vs %d correspondencias): se usa fp32" % (len(m16), len(m32)))
            self.mp = False
        else:
            log("fp16 estable (%d correspondencias contra %d en fp32)" % (len(m16), len(m32)))


# ---------------------------------------------------------------- reader of matches.h5

class MatchesH5:
    """Read access to a matches.h5 (see module docstring)."""

    def __init__(self, ruta):
        import h5py
        self.f = h5py.File(ruta, "r")
        self.imagenes = [s.decode() if isinstance(s, bytes) else s for s in self.f["imagenes"][()]]
        n = int(self.f.attrs["n_hechos"])
        self.pares = self.f["pares"][:n]
        self.n = self.f["n_matches"][:n].astype(np.int64)
        self.offsets = np.concatenate([[0], np.cumsum(self.n)])
        self.indices = self.f["indices"]
        self.confianza = self.f["confianza"]

    def par(self, i):
        return self.imagenes[self.pares[i, 0]], self.imagenes[self.pares[i, 1]]

    def get(self, i):
        a, b = int(self.offsets[i]), int(self.offsets[i + 1])
        return self.indices[a:b].astype(np.int64), self.confianza[a:b].astype(np.float32)

    def close(self):
        self.f.close()


# ---------------------------------------------------------------- command

def preparar_h5(ruta, extractor, cfg, nombres, pares_idx, sha, forzar):
    """Create (or validate and open for resume) matches.h5. Returns (n_hechos, n_filas)."""
    import h5py
    dt_idx = np.uint16 if True else np.uint32
    if os.path.exists(ruta):
        with h5py.File(ruta, "a") as f:
            ok = (f.attrs.get("pares_sha256") == sha and f.attrs.get("extractor") == extractor
                  and abs(float(f.attrs.get("filter_threshold", -1)) - float(cfg["filter_threshold"])) < 1e-9)
            if not ok:
                if not forzar:
                    raise RuntimeError("%s se hizo con otra lista de pares/extractor/umbral; usa otra carpeta o --forzar" % ruta)
                os.remove(ruta)
            else:
                nf = int(f.attrs["n_filas"])
                f["indices"].resize(nf, axis=0)
                f["confianza"].resize(nf, axis=0)
                return int(f.attrs["n_hechos"]), nf
    with h5py.File(ruta, "w") as f:
        f.create_dataset("imagenes", data=np.array(nombres, dtype=object), dtype=h5py.string_dtype("utf-8"))
        f.create_dataset("pares", data=pares_idx.astype(np.int32))
        f.create_dataset("n_matches", shape=(len(pares_idx),), dtype=np.uint32, data=np.zeros(len(pares_idx), np.uint32))
        f.create_dataset("indices", shape=(0, 2), maxshape=(None, 2), dtype=dt_idx, chunks=(65536, 2))
        f.create_dataset("confianza", shape=(0,), maxshape=(None,), dtype=np.float16, chunks=(65536,))
        f.attrs.update({"extractor": extractor, "filter_threshold": float(cfg["filter_threshold"]), "pares_sha256": sha,
                        "n_pares": len(pares_idx), "n_hechos": 0, "n_filas": 0})
    return 0, 0


def correr(args):
    import h5py
    cfg = cargar_config(args.config, "lightglue", DEFECTOS)
    _pesos.configurar_offline(args.pesos)
    pares = leer_pares(args.pares)
    nombres = sorted({n for p in pares for n in p})
    idx = {n: i for i, n in enumerate(nombres)}
    pares_idx = np.array(sorted((idx[a], idx[b]) for a, b in pares), dtype=np.int64).reshape(-1, 2)
    if args.max_pares:
        pares_idx = pares_idx[:args.max_pares]
    if len(pares_idx) == 0:
        log("ERROR: la lista de pares esta vacia")
        return 2
    sha = hash_texto_archivo(args.pares) + ("-%d" % args.max_pares if args.max_pares else "")
    try:
        hechos, filas = preparar_h5(args.salida, args.extractor, cfg, nombres, pares_idx, sha, args.forzar)
    except (RuntimeError, OSError) as e:
        log("ERROR: " + str(e))
        return 2
    total = len(pares_idx)
    log("%d pares (%d imagenes), %d ya hechos" % (total, len(nombres), hechos))
    if hechos >= total:
        log("nada que hacer")
        return 0
    disp = elegir_dispositivo(args.dispositivo)
    emp = Emparejador(args.extractor, disp, cfg, args.pesos)
    dtype_idx = np.uint16
    ff = h5py.File(args.features, "r")
    cache = collections.OrderedDict()
    max_cache = int(args.cache)

    def feats(i):
        if i in cache:
            cache.move_to_end(i)
            return cache[i]
        kp, desc, _, size = leer_imagen(ff, nombres[i])
        if len(kp) > 65535:
            raise RuntimeError("mas de 65535 puntos por imagen: matches.h5 usa uint16")
        cache[i] = (kp, desc, size)
        if len(cache) > max_cache:
            cache.popitem(last=False)
        return cache[i]

    t0 = time.time()
    ult = t0
    primera = hechos == 0
    i = hechos
    try:
        while i < total:
            fin = min(i + int(args.bloque), total)
            bi, bc, bn = [], [], []
            for k in range(i, fin):
                a, b = int(pares_idx[k, 0]), int(pares_idx[k, 1])
                fa, fb = feats(a), feats(b)
                if primera and len(fa[0]) > 500 and len(fb[0]) > 500:
                    emp.comprobar_fp16(fa, fb)
                    primera = False
                m, s = emp.emparejar(fa, fb)
                bi.append(m.astype(dtype_idx)); bc.append(s.astype(np.float16)); bn.append(len(m))
                if time.time() - ult > 30:
                    ult = time.time()
                    vel = (k + 1 - hechos) / max(ult - t0, 1e-6)
                    log("%d/%d pares (%.1f pares/s, faltan ~%s)" % (k + 1, total, vel, eta_texto((total - k - 1) / max(vel, 1e-9))))
            with h5py.File(args.salida, "a") as f:
                nuevo = np.concatenate(bi) if bi else np.zeros((0, 2), dtype_idx)
                nuevo_c = np.concatenate(bc) if bc else np.zeros(0, np.float16)
                f["indices"].resize(filas + len(nuevo), axis=0)
                f["indices"][filas:filas + len(nuevo)] = nuevo
                f["confianza"].resize(filas + len(nuevo), axis=0)
                f["confianza"][filas:filas + len(nuevo)] = nuevo_c
                f["n_matches"][i:fin] = np.array(bn, dtype=np.uint32)
                filas += len(nuevo)
                f.attrs["n_filas"] = filas
                f.attrs["n_hechos"] = fin
            i = fin
            if disp.type == "cuda":
                __import__("torch").cuda.empty_cache()
    finally:
        ff.close()
    dt = time.time() - t0
    log("listo: %d pares en %s (%.1f pares/s), %.0f correspondencias por par" %
        (total - hechos, eta_texto(dt), (total - hechos) / max(dt, 1e-9), filas / max(total, 1)))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="emparejar", description="LightGlue sobre una lista de pares.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("correr")
    c.add_argument("--extractor", required=True, choices=sorted(PESO_LG))
    c.add_argument("--features", required=True)
    c.add_argument("--pares", required=True)
    c.add_argument("--salida", required=True)
    c.add_argument("--config", default=None)
    c.add_argument("--pesos", default=None)
    c.add_argument("--dispositivo", default="auto")
    c.add_argument("--bloque", type=int, default=2000, help="pares por escritura / punto de reanudacion")
    c.add_argument("--cache", type=int, default=256, help="imagenes de features que se guardan en RAM")
    c.add_argument("--max-pares", type=int, default=0, dest="max_pares")
    c.add_argument("--forzar", action="store_true")
    args = ap.parse_args(argv)
    return correr(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
