"""Model weights: list (pesos.lock), download with sha256 verification, and offline loading helpers.

Subcommands:
  descargar --destino DIR [--lock pesos.lock] [--solo NOMBRE ...] [--verificar] [--forzar]

`descargar` downloads every file of pesos.lock that is missing from DIR and verifies its sha256 (aborts with exit code 1 on any
mismatch, a partial file is never left under its final name). With `--verificar` nothing is downloaded: it only checks that the files
exist and match (exit code 1 otherwise). The rest of the code never downloads anything: it loads weights through `ruta_peso` /
`cargar_estado` from the folder given by --pesos, $ANCORA_PESOS or <package>/pesos, after `configurar_offline`.
"""
import argparse
import hashlib
import os
import shutil
import sys
import time
import urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # .../mapa-campus
LOCK_POR_DEFECTO = os.path.join(RAIZ, "pesos.lock")
USER_AGENT = "ancora-mapa-pesos/1.0"


def log(msg):
    print("[%s] pesos: %s" % (time.strftime("%H:%M:%S"), msg), flush=True)


def leer_lock(ruta=None):
    """Parse pesos.lock -> list of dicts (nombre, sha256, tamano, licencia, uso, urls)."""
    ruta = ruta or LOCK_POR_DEFECTO
    out = []
    with open(ruta, encoding="utf-8") as f:
        for n, linea in enumerate(f, 1):
            linea = linea.strip()
            if not linea or linea.startswith("#"):
                continue
            campos = [c.strip() for c in linea.split(" | ")]
            if len(campos) < 6:
                raise ValueError("%s:%d: se esperaban al menos 6 campos separados por ' | '" % (ruta, n))
            nombre, sha, tam, lic, uso = campos[:5]
            if len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
                raise ValueError("%s:%d: sha256 invalido para %s" % (ruta, n, nombre))
            out.append({"nombre": nombre, "sha256": sha, "tamano": int(tam), "licencia": lic, "uso": uso, "urls": campos[5:]})
    return out


def dir_pesos(arg=None):
    """Folder holding the weights: explicit argument, else $ANCORA_PESOS, else <package>/pesos."""
    return os.path.abspath(arg or os.environ.get("ANCORA_PESOS") or os.path.join(RAIZ, "pesos"))


def sha256_archivo(ruta, bloque=8 << 20):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        while True:
            b = f.read(bloque)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def _entrada(nombre, lock=None):
    for e in leer_lock(lock):
        if e["nombre"] == nombre:
            return e
    raise KeyError("el peso '%s' no esta en pesos.lock" % nombre)


def ruta_peso(nombre, directorio=None, verificar=False, lock=None):
    """Absolute path of a weights file; raises FileNotFoundError (clear message) if it is missing.
    With verificar=True the sha256 is also checked against pesos.lock."""
    d = dir_pesos(directorio)
    p = os.path.join(d, nombre)
    if not os.path.isfile(p):
        raise FileNotFoundError("falta el peso %s en %s (corre: python mapa.py pesos descargar --destino %s)" % (nombre, d, d))
    if verificar:
        e = _entrada(nombre, lock)
        if sha256_archivo(p) != e["sha256"]:
            raise ValueError("el peso %s no coincide con el sha256 de pesos.lock" % p)
    return p


def cargar_estado(nombre, directorio=None):
    """torch.load of a weights file with weights_only=True (a downloaded pickle is never executed). Always on CPU."""
    import torch
    return torch.load(ruta_peso(nombre, directorio), map_location="cpu", weights_only=True)


def configurar_offline(directorio=None):
    """Make accidental downloads impossible: point torch/HF caches to an empty folder inside the weights folder and set the offline flags."""
    cache = os.path.join(dir_pesos(directorio), "_cache_vacia")
    try:
        os.makedirs(cache, exist_ok=True)
    except OSError:
        cache = "/nonexistent"
    os.environ["TORCH_HOME"] = cache
    os.environ["HF_HOME"] = cache
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["XDG_CACHE_HOME"] = cache


def _descargar_url(url, destino_parcial, tam_esperado):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    h = hashlib.sha256()
    n = 0
    t0 = time.time()
    ult = t0
    with urllib.request.urlopen(req, timeout=60) as r, open(destino_parcial, "wb") as f:
        while True:
            b = r.read(4 << 20)
            if not b:
                break
            f.write(b)
            h.update(b)
            n += len(b)
            if time.time() - ult > 20:
                ult = time.time()
                log("  %.0f / %.0f MB (%.1f MB/s)" % (n / 1e6, tam_esperado / 1e6, n / 1e6 / max(ult - t0, 1e-6)))
    return h.hexdigest(), n


def asegurar(entrada, destino, forzar=False, reintentos=3):
    """Make sure `destino/nombre` exists and matches the lock entry (downloads if missing). Returns True if it had to download."""
    p = os.path.join(destino, entrada["nombre"])
    if os.path.isfile(p) and not forzar:
        if os.path.getsize(p) == entrada["tamano"] and sha256_archivo(p) == entrada["sha256"]:
            return False
        log("%s existe pero no coincide con el lock: se vuelve a bajar" % entrada["nombre"])
        os.remove(p)
    os.makedirs(destino, exist_ok=True)
    parcial = p + ".parte"
    ultimo_error = None
    for url in entrada["urls"]:
        for intento in range(1, reintentos + 1):
            try:
                log("bajando %s (%.1f MB) de %s" % (entrada["nombre"], entrada["tamano"] / 1e6, url))
                sha, n = _descargar_url(url, parcial, entrada["tamano"])
                if sha != entrada["sha256"]:
                    # a wrong hash is never retried against the same URL: the content is not what the lock promises
                    ultimo_error = "sha256 distinto (%s) en %s" % (sha, url)
                    log("  " + ultimo_error)
                    break
                os.replace(parcial, p)
                log("  ok %s sha256 verificado" % entrada["nombre"])
                return True
            except Exception as e:  # network errors: retry, then next mirror
                ultimo_error = "%s: %s" % (type(e).__name__, e)
                log("  fallo (%d/%d): %s" % (intento, reintentos, ultimo_error))
                time.sleep(3 * intento)
        if os.path.isfile(parcial):
            os.remove(parcial)
    raise RuntimeError("no se pudo obtener %s (%s)" % (entrada["nombre"], ultimo_error))


def descargar(args):
    entradas = leer_lock(args.lock)
    if args.solo:
        faltan = set(args.solo) - {e["nombre"] for e in entradas}
        if faltan:
            log("ERROR: no estan en pesos.lock: %s" % ", ".join(sorted(faltan)))
            return 2
        entradas = [e for e in entradas if e["nombre"] in args.solo]
    destino = dir_pesos(args.destino)
    malos = []
    for e in entradas:
        p = os.path.join(destino, e["nombre"])
        try:
            if args.verificar:
                if not os.path.isfile(p):
                    raise RuntimeError("falta")
                if sha256_archivo(p) != e["sha256"]:
                    raise RuntimeError("sha256 distinto")
                log("ok %s" % e["nombre"])
            else:
                if not asegurar(e, destino, forzar=args.forzar):
                    log("ya estaba y coincide: %s" % e["nombre"])
        except Exception as ex:
            log("ERROR %s: %s" % (e["nombre"], ex))
            malos.append(e["nombre"])
    if malos:
        log("FALLARON %d peso(s): %s" % (len(malos), ", ".join(malos)))
        return 1
    log("todos los pesos (%d) estan en %s con sha256 verificado" % (len(entradas), destino))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pesos", description="Pesos de modelos: descarga con verificacion sha256.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("descargar", help="baja los pesos que falten y verifica el sha256")
    d.add_argument("--destino", default=None, help="carpeta de pesos (por defecto $ANCORA_PESOS o <paquete>/pesos)")
    d.add_argument("--lock", default=LOCK_POR_DEFECTO)
    d.add_argument("--solo", nargs="*", default=None, help="solo estos nombres del lock")
    d.add_argument("--verificar", action="store_true", help="no baja nada: solo comprueba que esten y coincidan")
    d.add_argument("--forzar", action="store_true", help="vuelve a bajar aunque coincida")
    d.add_argument("--config", default=None, help="(sin uso; por uniformidad con los demas comandos)")
    args = ap.parse_args(argv)
    return descargar(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
