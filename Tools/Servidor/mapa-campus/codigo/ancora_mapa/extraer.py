"""Learned local features (ALIKED / DISK through kornia) for every photo of the catalogue.

  extraer correr --extractor aliked|disk --catalogo C --fotos F --salida features.h5 [--dispositivo cuda|cpu]
                 [--config campus.json] [--pesos DIR] [--lote 50] [--max-imagenes N] [--camaras c1 c2] [--forzar]

Why kornia: its ALIKED / DISK / LightGlue are Apache-2.0 re-implementations of the official models that load the OFFICIAL checkpoints
(BSD-3 ALIKED, Apache-2.0 DISK and LightGlue), run on plain PyTorch (no compiled CUDA ops: kornia's deformable convolution is pure
torch), and are packaged on conda-forge. The weights are loaded from local files (pesos.lock), never from the network.

Output h5, one group per image (nested by the camera folder, i.e. f["15t/TEO__cerca__x.jpg"]):
  keypoints    (N, 2) float32  COLMAP convention, pixels of the ORIGINAL photo (origin = top-left corner of the top-left pixel)
  descriptors  (N, D) float16  L2-normalised (D = 128)
  scores       (N,)   float32
  attrs: image_size = [W, H] of the original, resize_size = [w, h] actually fed to the network, ok = 1 (written last)
File attrs: extractor, resize, max_keypoints, convencion. The file is closed after every batch of images, so a kill loses at most
the batch in progress; groups without ok=1 are discarded on resume.
"""
import argparse
import collections
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from . import pesos as _pesos
from .aprendidos_comun import (abrir_rgb, cargar_config, elegir_dispositivo, eta_texto, leer_catalogo, log as _log, ruta_foto)

MODULO = "extraer"
DEFECTOS = {
    "aliked": {"max_keypoints": 8192, "resize": 2400, "detection_threshold": 0.2, "nms_radius": 2, "modelo": "aliked-n16"},
    "disk": {"max_keypoints": 8192, "resize": 2400, "window_size": 5},
}
PESO_EXTRACTOR = {"aliked": "aliked-n16.pth", "disk": "disk-depth-save.pth"}
CONVENCION = "colmap: origen en la esquina superior izquierda del primer pixel (centro de pixel = +0.5)"


def log(msg):
    _log(MODULO, msg)


# ---------------------------------------------------------------- models

class Extractor:
    """Wraps a kornia detector+descriptor. __call__(rgb uint8 HxWx3) -> (keypoints Nx2 float32 with pixel CENTRES at integers, desc NxD float32, scores N)."""

    def __init__(self, nombre, dispositivo, cfg, directorio_pesos=None):
        import torch
        self.torch = torch
        self.nombre = nombre
        self.dispositivo = dispositivo
        self.cfg = cfg
        if nombre == "aliked":
            from kornia.feature import ALIKED
            m = ALIKED(model_name=cfg["modelo"], max_num_keypoints=int(cfg["max_keypoints"]),
                       detection_threshold=float(cfg["detection_threshold"]), nms_radius=int(cfg["nms_radius"]))
            incompat = m.load_state_dict(_pesos.cargar_estado(PESO_EXTRACTOR[nombre], directorio_pesos), strict=False)
            # only derived buffers may be missing (the grid of the keypoint decoder); anything else means the wrong checkpoint
            malas = [k for k in list(incompat.missing_keys) + list(incompat.unexpected_keys) if k != "dkd.hw_grid"]
            if malas:
                raise RuntimeError("los pesos de ALIKED no encajan con el modelo: %s" % malas[:5])
        elif nombre == "disk":
            from kornia.feature import DISK
            m = DISK()
            m.load_state_dict(_pesos.cargar_estado(PESO_EXTRACTOR[nombre], directorio_pesos)["extractor"])
        else:
            raise ValueError("extractor desconocido: %s" % nombre)
        self.modelo = m.to(dispositivo).eval()
        self.dim = 128

    def __call__(self, rgb):
        torch = self.torch
        x = torch.from_numpy(np.ascontiguousarray(rgb)).to(self.dispositivo).permute(2, 0, 1)[None].float() / 255.0
        with torch.inference_mode():
            if self.nombre == "aliked":
                f = self.modelo(x)[0]
                kp, desc, sc = f.keypoints, f.descriptors, f.keypoint_scores
            else:
                f = self.modelo(x, n=int(self.cfg["max_keypoints"]), window_size=int(self.cfg["window_size"]),
                                score_threshold=0.0, pad_if_not_divisible=True)[0]
                kp, desc, sc = f.keypoints, f.descriptors, f.detection_scores
            out = (kp.float().cpu().numpy(), desc.float().cpu().numpy(), sc.float().cpu().numpy())
        del x, f
        return out


def tamano_red(ancho, alto, lado_largo):
    """(w, h) fed to the network: long side = lado_largo (never upscaled)."""
    s = min(1.0, float(lado_largo) / max(ancho, alto))
    return max(1, int(round(ancho * s))), max(1, int(round(alto * s)))


def cargar_y_reducir(ruta, lado_largo, avisar):
    """-> (rgb uint8 resized, (W, H) original, (w, h) resized). Runs in a worker thread (PIL and cv2 release the GIL)."""
    import cv2
    img = abrir_rgb(ruta, avisar)
    h0, w0 = img.shape[:2]
    w, h = tamano_red(w0, h0, lado_largo)
    if (w, h) != (w0, h0):
        img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
    return img, (w0, h0), (w, h)


def a_colmap(kp_centros, tam_original, tam_red):
    """Keypoints with pixel centres at integers on the resized image -> COLMAP convention on the original photo."""
    esc = np.array([tam_original[0] / tam_red[0], tam_original[1] / tam_red[1]], dtype=np.float64)
    return ((kp_centros.astype(np.float64) + 0.5) * esc).astype(np.float32)


# ---------------------------------------------------------------- h5 helpers (also used by emparejar / colmap_base / roma)

def imagen_completa(f, nombre):
    return nombre in f and bool(f[nombre].attrs.get("ok", 0))


def leer_imagen(f, nombre):
    """-> (keypoints float32 Nx2, descriptors float16 NxD, scores float32 N, (W, H))."""
    g = f[nombre]
    return g["keypoints"][()], g["descriptors"][()], g["scores"][()], tuple(int(v) for v in g.attrs["image_size"])


def escribir_imagen(f, nombre, kp, desc, sc, tam_original, tam_red):
    if nombre in f:
        del f[nombre]
    g = f.create_group(nombre)
    g.create_dataset("keypoints", data=kp.astype(np.float32))
    g.create_dataset("descriptors", data=desc.astype(np.float16))
    g.create_dataset("scores", data=sc.astype(np.float32))
    g.attrs["image_size"] = np.array(tam_original, dtype=np.int32)
    g.attrs["resize_size"] = np.array(tam_red, dtype=np.int32)
    g.attrs["ok"] = 1  # last: a group without it is a half-written one


# ---------------------------------------------------------------- main command

def correr(args):
    import h5py
    cfg = cargar_config(args.config, args.extractor, DEFECTOS[args.extractor])
    if args.resize:
        cfg["resize"] = args.resize
    if args.max_keypoints:
        cfg["max_keypoints"] = args.max_keypoints
    _pesos.configurar_offline(args.pesos)
    cat = leer_catalogo(args.catalogo)
    if args.camaras:
        cat = [r for r in cat if r["camara"] in args.camaras]
    nombres = [r["imagen"] for r in cat]
    if args.max_imagenes:
        nombres = nombres[:args.max_imagenes]
    if not nombres:
        log("ERROR: no hay imagenes que procesar")
        return 2
    os.makedirs(os.path.dirname(os.path.abspath(args.salida)), exist_ok=True)

    meta = {"extractor": args.extractor, "resize": int(cfg["resize"]), "max_keypoints": int(cfg["max_keypoints"]), "convencion": CONVENCION}
    hechas = set()
    if os.path.exists(args.salida):
        try:
            with h5py.File(args.salida, "a") as f:
                for k, v in meta.items():
                    if k in f.attrs and f.attrs[k] != v and not args.forzar:
                        log("ERROR: %s ya tiene %s=%r y ahora se pidio %r; usa otra carpeta o --forzar" % (args.salida, k, f.attrs[k], v))
                        return 2
                    f.attrs[k] = v
                for n in nombres:
                    if imagen_completa(f, n):
                        hechas.add(n)
                    elif n in f:
                        del f[n]  # half-written group of a killed run
        except OSError as e:
            log("ERROR: no se pudo abrir %s (%s). Si el archivo quedo danado, borralo y vuelve a correr." % (args.salida, e))
            return 3
    else:
        with h5py.File(args.salida, "w") as f:
            for k, v in meta.items():
                f.attrs[k] = v
    pendientes = [n for n in nombres if n not in hechas]
    log("%s: %d imagenes en total, %d ya hechas, %d por procesar (resize %d, max %d puntos)" %
        (args.extractor, len(nombres), len(hechas), len(pendientes), cfg["resize"], cfg["max_keypoints"]))
    if not pendientes:
        log("nada que hacer")
        return 0

    disp = elegir_dispositivo(args.dispositivo)
    import torch
    ext = Extractor(args.extractor, disp, cfg, args.pesos)
    avisos = []

    def avisar(m):
        avisos.append(m)
        log("AVISO: " + m)

    lado = int(cfg["resize"])
    buf = []          # finished images waiting to be flushed
    n_listas, t0, ult = 0, time.time(), time.time()
    total_kp = 0
    prefetch = collections.deque()
    ex = ThreadPoolExecutor(max_workers=max(1, int(args.hilos)))
    it = iter(pendientes)

    def llenar():
        while len(prefetch) < int(args.hilos) * 2:
            n = next(it, None)
            if n is None:
                return
            prefetch.append((n, ex.submit(cargar_y_reducir, ruta_foto(args.fotos, n), lado, avisar)))

    def volcar():
        if not buf:
            return
        with h5py.File(args.salida, "a") as f:
            for n, kp, d, s, t_o, t_r in buf:
                escribir_imagen(f, n, kp, d, s, t_o, t_r)
        buf.clear()

    try:
        llenar()
        while prefetch:
            n, fut = prefetch.popleft()
            llenar()
            img, t_o, t_r = fut.result()
            kp_c, desc, sc = ext(img)
            kp = a_colmap(kp_c, t_o, t_r)
            buf.append((n, kp, desc, sc, t_o, t_r))
            total_kp += len(kp)
            n_listas += 1
            if len(buf) >= int(args.lote):
                volcar()
            if disp.type == "cuda" and n_listas % 25 == 0:
                torch.cuda.empty_cache()
            if time.time() - ult > 30 or n_listas == len(pendientes):
                ult = time.time()
                vel = n_listas / max(ult - t0, 1e-6)
                log("%d/%d imagenes (%.2f img/s, faltan ~%s, %.0f puntos por imagen)" %
                    (n_listas, len(pendientes), vel, eta_texto((len(pendientes) - n_listas) / max(vel, 1e-9)), total_kp / n_listas))
    finally:
        ex.shutdown(wait=False, cancel_futures=True)
        volcar()
    log("listo: %d imagenes nuevas en %s (%s), %d avisos de orientacion" % (n_listas, args.salida, eta_texto(time.time() - t0), len(avisos)))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="extraer", description="Puntos y descriptores aprendidos (ALIKED / DISK).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("correr")
    c.add_argument("--extractor", required=True, choices=sorted(DEFECTOS))
    c.add_argument("--catalogo", required=True)
    c.add_argument("--fotos", required=True)
    c.add_argument("--salida", required=True, help="features.h5")
    c.add_argument("--config", default=None)
    c.add_argument("--pesos", default=None, help="carpeta de pesos (por defecto $ANCORA_PESOS)")
    c.add_argument("--dispositivo", default="auto", help="cuda | cpu | mps | auto")
    c.add_argument("--lote", type=int, default=50, help="imagenes por escritura al h5")
    c.add_argument("--hilos", type=int, default=3, help="hilos que leen y reducen fotos mientras la GPU trabaja")
    c.add_argument("--resize", type=int, default=0, help="sobrescribe el lado largo de la config")
    c.add_argument("--max-keypoints", type=int, default=0, dest="max_keypoints")
    c.add_argument("--max-imagenes", type=int, default=0, dest="max_imagenes")
    c.add_argument("--camaras", nargs="*", default=None)
    c.add_argument("--forzar", action="store_true", help="ignora diferencias de parametros con un h5 existente")
    args = ap.parse_args(argv)
    return correr(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
