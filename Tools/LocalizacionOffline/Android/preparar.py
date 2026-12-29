"""Instala un mapa nuevo en el proyecto de Unity y audita el APK compilado. Solo usa la biblioteca estándar.

  preparar.py instalar CARPETA_DEL_MAPA [--registro registro.json]
  preparar.py auditar APK
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[3]
STREAMING = ROOT / "Assets/StreamingAssets/CampusOffline"
DATA = ROOT / "Assets/CampusData"
SECTORS = {"CienciasBasicas", "EIC", "Teologia", "X1"}


def sha(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def map_checksums(index):
    files = {"xfeat.onnx": index["onnx_sha256"]}
    files.update((f"{sector['id']}.bin", sector["sha256"]) for sector in index["sectors"])
    if (lateral := index.get("teologia_lateral")) is not None:
        files["TeologiaLateral.bin"] = lateral["sha256"]
    return files


def install(args):
    index = json.loads((args.map / "indice.json").read_text())
    if (ids := {sector["id"] for sector in index["sectors"]}) != SECTORS:
        raise ValueError(f"La app espera los sectores {SECTORS}; el mapa contiene {ids}.")
    files = map_checksums(index)
    for name, expected in files.items():
        if sha(args.map / name) != expected:
            raise ValueError(f"Archivo de mapa alterado: {name}.")
    register = None
    if args.registro:
        register = json.loads(args.registro.read_text())
        # The map and the campus cloud share the ENU origin; the app uses it to rank buildings by GPS.
        geo = json.loads((ROOT / "Escenas/Campus/Campus-georef.json").read_text())
        register.update(latitude=geo["lat0"], longitude=geo["lon0"])
    for name in ("indice.json", *files):
        shutil.copyfile(args.map / name, STREAMING / name)
    if register:
        (DATA / "registro.json").write_text(json.dumps(register))
    print(f"Mapa instalado en {STREAMING.relative_to(ROOT)}. Falta preparar la escena, probar y compilar.")


def audit(args):
    with zipfile.ZipFile(args.apk) as archive:
        names = set(archive.namelist())
        required = {f"lib/arm64-v8a/{lib}.so" for lib in
                    ("libarcore_sdk_c", "libUnityARCore", "libopencv_java4", "libonnxruntime", "libonnxruntime4j_jni")}
        required.update(f"assets/CampusOffline/{name}" for name in
                        ("indice.json", "xfeat.onnx", "TERCEROS.txt", *(f"{s}.bin" for s in SECTORS)))
        if missing := required - names:
            raise ValueError(f"Contenido requerido ausente: {missing}.")
        if not any(b"Lcl/ancora/campus/MobileLocalizer;" in archive.read(n) for n in names if n.endswith(".dex")):
            raise ValueError("No se encontró el localizador Java en el APK.")
        if "android.permission.INTERNET".encode("utf-16le") in archive.read("AndroidManifest.xml"):
            raise ValueError("El APK pide el permiso INTERNET.")
        index = json.loads(archive.read("assets/CampusOffline/indice.json"))
        for name, expected in map_checksums(index).items():
            if hashlib.sha256(archive.read(f"assets/CampusOffline/{name}")).hexdigest() != expected:
                raise ValueError(f"SHA-256 inválido en el APK: {name}.")
    print("APK correcto: cuatro sectores, XFeat, ONNX Runtime, OpenCV y ARCore, sin permiso de internet.")
    print(sha(args.apk), args.apk)


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = cli.add_subparsers(required=True)
    p = sub.add_parser("instalar")
    p.add_argument("map", type=Path)
    p.add_argument("--registro", type=Path, help="Registro de registrar_campus.py, si cambió la posición del mapa.")
    p.set_defaults(operation=install)
    p = sub.add_parser("auditar")
    p.add_argument("apk", type=Path)
    p.set_defaults(operation=audit)
    options = cli.parse_args()
    options.operation(options)


if __name__ == "__main__":
    main()
