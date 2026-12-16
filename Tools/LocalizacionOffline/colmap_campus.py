"""Lectura selectiva del COLMAP métrico. También permite reducirlo para trasladarlo a otro equipo."""
from collections import Counter
from dataclasses import dataclass
import argparse
import csv
import json
from pathlib import Path
import struct

import cv2
import numpy as np
from scipy.spatial.transform import Rotation

SECTORS = {"TEO": "Teologia", "EIC": "EIC", "CB": "CienciasBasicas", "X1": "X1"}
WALK = {"cerca", "lejos", "intermedio", "mano"}
IMAGE_HEADER = struct.Struct("<I7dI")
POINT_HEADER = struct.Struct("<Q3d3BdQ")
OBSERVATION = np.dtype([("xy", "<f8", 2), ("id", "<i8")])
CAMERA_MODELS = {
    0: ("SIMPLE_PINHOLE", 3), 1: ("PINHOLE", 4), 2: ("SIMPLE_RADIAL", 4),
    3: ("RADIAL", 5), 4: ("OPENCV", 8), 6: ("FULL_OPENCV", 12),
}


def read(source, fmt):
    return struct.unpack(fmt, source.read(struct.calcsize(fmt)))


@dataclass
class Camera:
    model: str
    width: int
    height: int
    params: tuple

    def calibration(self, width, height):
        # COLMAP corner coordinates -> OpenCV integer pixel centres, also under resize.
        if self.model.startswith("SIMPLE_") or self.model == "RADIAL":
            focal, cx, cy, *d = self.params
            fx = fy = focal
        else:
            fx, fy, cx, cy, *d = self.params
        sx, sy = width / self.width, height / self.height
        K = np.array([[sx * fx, 0, sx * cx - .5], [0, sy * fy, sy * cy - .5], [0, 0, 1.]])
        return K, np.pad(d, (0, max(0, 4 - len(d)))).astype(np.float64)


def cameras(path):
    with path.open("rb") as source:
        count, = read(source, "<Q")
        result = {}
        for _ in range(count):
            id_, model_id, w, h = read(source, "<iiQQ")
            if model_id not in CAMERA_MODELS:
                raise ValueError(f"Modelo COLMAP {model_id} fuera del contrato OpenCV.")
            name, n = CAMERA_MODELS[model_id]
            result[id_] = Camera(name, w, h, read(source, f"<{n}d"))
        return result


def image_records(path, wanted, observations=True):
    with path.open("rb") as source:
        count, = read(source, "<Q")
        for _ in range(count):
            header = source.read(IMAGE_HEADER.size)
            name = bytearray()
            while (char := source.read(1)) != b"\0":
                if not char:
                    raise EOFError("Nombre COLMAP truncado")
                name.extend(char)
            key = name.decode()
            count_obs, = read(source, "<Q")
            size = count_obs * OBSERVATION.itemsize
            if key in wanted:
                raw = source.read(size) if observations else None
                if not observations:
                    source.seek(size, 1)
                elif len(raw) != size:
                    raise EOFError(f"Observaciones truncadas: {key}")
                yield key, header, raw
            else:
                source.seek(size, 1)


def point_records(path, wanted):
    with path.open("rb") as source:
        count, = read(source, "<Q")
        for _ in range(count):
            header = source.read(POINT_HEADER.size)
            point_id, x, y, z, *_, error, track_count = POINT_HEADER.unpack(header)
            source.seek(track_count * 8, 1)
            if point_id in wanted:
                yield point_id, (x, y, z), error


def pose(header):
    _, qw, qx, qy, qz, tx, ty, tz, camera_id = IMAGE_HEADER.unpack(header)
    return Rotation.from_quat([qx, qy, qz, qw]).as_matrix(), np.array([tx, ty, tz]), camera_id


def walk_catalog(path, sectors):
    with path.open(encoding="utf-8-sig", newline="") as source:
        rows = csv.DictReader(source)
        result = {}
        for row in rows:
            name = row["imagen"]
            sector = SECTORS.get(row["edificio"])
            if sector not in sectors or row["clase"] not in WALK:
                continue
            if Path(name).is_absolute() or ".." in Path(name).parts or name in result:
                raise ValueError(f"Ruta COLMAP insegura o repetida: {name}")
            result[name] = dict(row, sector=sector)
        return result


def crop(args):
    import shutil
    cv2.setNumThreads(1)
    rows = walk_catalog(args.catalog, args.sectors)
    names = [k for k, _, _ in image_records(args.model / "images.bin", rows, observations=False)]
    if not names:
        raise ValueError("Ninguna referencia a pie registrada.")
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    (out / "modelo").mkdir()
    shutil.copy2(args.catalog, out / "catalogo.csv")
    shutil.copy2(args.model / "cameras.bin", out / "modelo/cameras.bin")
    shutil.copy2(args.model.parent / "metricas.json", out / "metricas.json")
    wanted = Counter()
    with (out / "modelo/images.bin").open("wb") as target:
        target.write(struct.pack("<Q", len(names)))
        for name, header, raw in image_records(args.model / "images.bin", set(names)):
            obs = np.frombuffer(raw, OBSERVATION)
            valid = obs[obs["id"] >= 0]
            wanted.update(map(int, valid["id"]))
            target.write(header + name.encode() + b"\0" + struct.pack("<Q", len(valid)))
            target.write(valid.tobytes())
            if args.photos is not None:
                # Keep original aspect and EXIF orientation as COLMAP saw them. Reduced copies are local working inputs.
                image = cv2.imread(str(args.photos / name), cv2.IMREAD_GRAYSCALE)
                if image is None:
                    raise ValueError(f"No se puede leer {name}")
                h, w = image.shape
                ratio = min(1, args.max_side / max(h, w))
                image = cv2.resize(image, (round(w * ratio), round(h * ratio)), interpolation=cv2.INTER_AREA)
                target_path = out / "fotos" / name
                target_path.parent.mkdir(parents=True, exist_ok=True)
                # Lossless after the reduction and independent of the original file extension.
                target_path.write_bytes(cv2.imencode(".png", image)[1].tobytes())
    with (out / "modelo/points3D.bin").open("wb") as target:
        target.write(b"\0" * 8)
        count = 0
        for point_id, xyz, error in point_records(args.model / "points3D.bin", {p for p, n in wanted.items() if n >= 2}):
            target.write(POINT_HEADER.pack(point_id, *xyz, 0, 0, 0, error, 0))
            count += 1
        target.seek(0)
        target.write(struct.pack("<Q", count))
    provenance = {"source": args.model.name, "max_side": args.max_side, "images": len(names), "points": count}
    (out / "recorte.json").write_text(json.dumps(provenance, indent=2))
    print(json.dumps(provenance), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("model", "catalog", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--photos", type=Path, help="Omite para reutilizar un recorte previo de las mismas fotos.")
    parser.add_argument("--sectors", choices=SECTORS.values(), nargs="+", default=list(SECTORS.values()))
    parser.add_argument("--max-side", type=int, default=640)
    crop(parser.parse_args())
