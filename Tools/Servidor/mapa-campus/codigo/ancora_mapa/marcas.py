"""ArUco mark detection at full resolution over the whole catalogue (`marcas detectar`).

Output (`--salida X.json`): {image: [{"id": int, "lado_px": float, "esquinas": [[x, y] x 4]}, ...]} for EVERY catalogue image
(an empty list = processed, no marks).  Corners are in COLMAP pixel convention (OpenCV coordinates + 0.5) and keep OpenCV's
order: corner 0 is the top-left one when the mark is upright, i.e. the printed "corner 0".  Only ids 0..15 are kept (higher ids
are false positives of the 4x4_50 dictionary).  Detection is resumable: every batch of `lote` images is saved to
`<salida>.lotes/lote-NNNN.json`; a relaunch skips the batches that are already done (and still match the image list).
"""
import argparse
import csv
import hashlib
import json
import multiprocessing
import os
import sys
import time

import numpy as np

DEFAULTS = {"ids_max": 15, "lote": 200, "procesos": 0, "refinar_subpixel": True}

_DETECTOR = None


def _log(msg):
    print("[marcas] " + msg, flush=True)


def load_config(path, section):
    """Section `section` of a config/campus.json (empty dict if the file or the section is missing)."""
    if not path or not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f).get(section, {}) or {}


def read_catalog_images(path):
    """List of the `imagen` column of the catalogue CSV, in file order."""
    with open(path, newline="", encoding="utf-8") as f:
        return [r["imagen"] for r in csv.DictReader(f) if r.get("imagen")]


def make_detector(refine=True):
    import cv2
    params = cv2.aruco.DetectorParameters()
    if refine:
        params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
        params.cornerRefinementWinSize = 5
        params.cornerRefinementMaxIterations = 50
        params.cornerRefinementMinAccuracy = 0.01
    return cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50), params)


def detect_array(gray, detector, ids_max=15):
    """Detect marks in a grayscale uint8 array. Returns the list of dicts of the output format (COLMAP-convention corners)."""
    corners, ids, _ = detector.detectMarkers(gray)
    out = []
    if ids is None:
        return out
    for c, i in zip(corners, ids.flatten()):
        if int(i) > ids_max:
            continue
        pts = np.asarray(c, float).reshape(4, 2)
        side = float(np.mean([np.linalg.norm(pts[k] - pts[(k + 1) % 4]) for k in range(4)]))
        pts = pts + 0.5                                   # OpenCV pixel centres at integers -> COLMAP pixel centres at +0.5
        out.append({"id": int(i), "lado_px": round(side, 3), "esquinas": [[round(float(x), 3), round(float(y), 3)] for x, y in pts]})
    return out


def _init_worker(refine, ids_max):
    global _DETECTOR
    import cv2
    cv2.setNumThreads(1)
    _DETECTOR = (make_detector(refine), ids_max)


def _work(path):
    """Worker: (path, detections or None, error message or None); never raises."""
    try:
        import cv2
        gray = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
        if gray is None:
            return path, None, "no se pudo leer la imagen"
        det, ids_max = _DETECTOR
        return path, detect_array(gray, det, ids_max), None
    except Exception as e:  # unreadable or odd photo: log and go on
        return path, None, "%s: %s" % (type(e).__name__, e)


def _batch_key(names):
    return hashlib.sha1("\n".join(names).encode("utf-8")).hexdigest()


def _atomic_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, separators=(",", ":"))
    os.replace(tmp, path)


def detect_catalog(names, fotos, salida, procesos=0, lote=200, refine=True, ids_max=15):
    """Run detection over `names` (paths relative to `fotos`); returns (detections dict, errors dict)."""
    procesos = procesos if procesos and procesos > 0 else (os.cpu_count() or 1)
    lotes_dir = salida + ".lotes"
    os.makedirs(lotes_dir, exist_ok=True)
    batches = [names[i:i + lote] for i in range(0, len(names), lote)]
    detections, errors = {}, {}
    pool = None
    t0 = time.time()
    done_imgs = 0
    try:
        for bi, batch in enumerate(batches):
            bpath = os.path.join(lotes_dir, "lote-%04d.json" % bi)
            key = _batch_key(batch)
            saved = None
            if os.path.isfile(bpath):
                try:
                    with open(bpath, encoding="utf-8") as f:
                        saved = json.load(f)
                    if saved.get("clave") != key:
                        saved = None
                except (OSError, ValueError):
                    saved = None
            if saved is not None:
                detections.update(saved["detecciones"])
                errors.update(saved["errores"])
                done_imgs += len(batch)
                continue
            paths = [os.path.join(fotos, n) for n in batch]
            if procesos == 1:
                _init_worker(refine, ids_max)
                results = [_work(p) for p in paths]
            else:
                if pool is None:
                    pool = multiprocessing.Pool(procesos, initializer=_init_worker, initargs=(refine, ids_max))
                results = pool.map(_work, paths, chunksize=4)
            det_b, err_b = {}, {}
            for n, (_, d, e) in zip(batch, results):
                if e is not None:
                    err_b[n] = e
                    _log("AVISO: %s: %s" % (n, e))
                else:
                    det_b[n] = d
            _atomic_json(bpath, {"clave": key, "detecciones": det_b, "errores": err_b})
            detections.update(det_b)
            errors.update(err_b)
            done_imgs += len(batch)
            el = time.time() - t0
            _log("lote %d/%d listo (%d/%d fotos, %.0f s)" % (bi + 1, len(batches), done_imgs, len(names), el))
    finally:
        if pool is not None:
            pool.close()
            pool.join()
    return detections, errors


def main(argv=None):
    ap = argparse.ArgumentParser(prog="marcas", description="Deteccion de marcas ArUco")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("detectar", help="ArUco 4x4_50 a resolucion completa en todo el catalogo")
    d.add_argument("--catalogo", required=True)
    d.add_argument("--fotos", required=True, help="carpeta fotos/ (las rutas del catalogo son relativas a ella)")
    d.add_argument("--salida", required=True, help="detecciones.json")
    d.add_argument("--procesos", type=int, default=None, help="procesos en paralelo (0 o sin indicar: todos los nucleos)")
    d.add_argument("--config", default=None)
    d.add_argument("--lote", type=int, default=None, help="fotos por lote guardado (200)")
    d.add_argument("--sin-subpixel", action="store_true")
    a = ap.parse_args(argv)
    cfg = dict(DEFAULTS, **load_config(a.config, "marcas"))
    procesos = a.procesos if a.procesos is not None else cfg["procesos"]
    lote = a.lote or cfg["lote"]
    names = read_catalog_images(a.catalogo)
    if not names:
        _log("ERROR: el catalogo no tiene fotos")
        return 2
    _log("detectando en %d fotos con %s procesos (lotes de %d)" % (len(names), procesos or os.cpu_count(), lote))
    t0 = time.time()
    det, err = detect_catalog(names, a.fotos, a.salida, procesos, lote, refine=cfg["refinar_subpixel"] and not a.sin_subpixel,
                              ids_max=cfg["ids_max"])
    os.makedirs(os.path.dirname(os.path.abspath(a.salida)), exist_ok=True)
    _atomic_json(a.salida, det)
    conteo = {}
    for lst in det.values():
        for m in lst:
            conteo[m["id"]] = conteo.get(m["id"], 0) + 1
    estado = {"estado": "ok", "fotos": len(names), "con_marcas": sum(1 for v in det.values() if v), "con_error": len(err),
              "errores": err, "detecciones_por_id": {str(k): conteo[k] for k in sorted(conteo)}, "segundos": round(time.time() - t0, 1)}
    _atomic_json(os.path.splitext(a.salida)[0] + ".estado.json", estado)
    _log("listo: %d fotos, %d con marcas, %d ilegibles, ids %s, %.0f s" % (
        len(names), estado["con_marcas"], len(err), estado["detecciones_por_id"], estado["segundos"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
