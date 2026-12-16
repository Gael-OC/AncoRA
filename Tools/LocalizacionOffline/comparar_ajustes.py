"""Proyecta las cajas de un ZIP de calibración sobre las imágenes sincronizadas del teléfono."""
import argparse
from itertools import product
import json
from pathlib import Path, PurePosixPath
import zipfile

import cv2
import numpy as np

CORNERS = np.asarray(list(product([-1, 1], repeat=3)))
EDGES = [(i, j) for i in range(8) for j in range(i + 1, 8) if i ^ j in (1, 2, 4)]


def optical_corners(box, campus_world, optical_world):
    angle = np.deg2rad(box["giro"])
    c, s = np.cos(angle), np.sin(angle)
    yaw = np.array([[c, 0., s], [0., 1., 0.], [-s, 0., c]])
    xyz = (CORNERS * np.asarray(box["tamano"]) / 2.) @ yaw.T + box["posicion"]
    optical_from_campus = np.linalg.solve(np.asarray(optical_world).reshape(4, 4), np.asarray(campus_world).reshape(4, 4))
    return xyz @ optical_from_campus[:3, :3].T + optical_from_campus[:3, 3]


def draw_box(image, record, box, title, color):
    preview = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    points = optical_corners(box, record["campus_world"], record["optical_world"])
    fx, fy, cx, cy = record["intrinsecos_fx_fy_cx_cy"]
    near = .05
    for i, j in EDGES:
        a, b = points[[i, j]]
        if max(a[2], b[2]) < near:
            continue
        if min(a[2], b[2]) < near:
            if b[2] < a[2]:
                a, b = b, a
            a += (b - a) * ((near - a[2]) / (b[2] - a[2]))
        xy = [(round(fx * x / z + cx), round(cy - fy * y / z)) for x, y, z in (a, b)]
        good, start, end = cv2.clipLine((0, 0, image.shape[1], image.shape[0]), *xy)
        if good:
            cv2.line(preview, start, end, color, 2, cv2.LINE_AA)
    preview = cv2.copyMakeBorder(preview, 34, 0, 0, 0, cv2.BORDER_CONSTANT)
    cv2.putText(preview, title, (12, 22), cv2.FONT_HERSHEY_SIMPLEX, .6, color, 1, cv2.LINE_AA)
    return preview


def compare(source, output, reference):
    output.mkdir(parents=True, exist_ok=False)
    measurements = []
    with zipfile.ZipFile(source) as archive:
        records = sorted(name for name in archive.namelist()
                         if name.startswith("vistas/vista-") and name.endswith("/ajuste.json"))
        for index, name in enumerate(records, 1):
            record = json.loads(archive.read(name))
            if record.get("version") != 1:
                raise ValueError(f"Versión de muestra desconocida: {name}.")
            folder = PurePosixPath(name).parent
            data = archive.read(str(folder / "camara.pgm"))
            raw = cv2.imdecode(np.frombuffer(data, dtype="u1"), cv2.IMREAD_GRAYSCALE)
            if raw is None or raw.shape != (record["alto_imagen"], record["ancho_imagen"]):
                raise ValueError(f"Dimensiones de la foto incorrectas: {name}.")
            old = record[reference]
            new = record["ajustada"]
            images = [draw_box(raw, record, old, "Caja original" if reference == "original" else "Ajuste anterior", (40, 182, 255)),
                      draw_box(raw, record, new, "Ajuste guardado", (109, 231, 112))]
            file = f"vista-{index:03d}.jpg"
            if not cv2.imwrite(str(output / file), cv2.hconcat(images)):
                raise OSError(f"No se pudo guardar {file}.")
            shift = np.asarray(new["posicion"]) - old["posicion"]
            dimensions = np.asarray(new["tamano"]) - old["tamano"]
            measurements.append(dict(archivo=file, muestra=str(folder.name), vista=record["vista"], edificio=new["id"],
                                     dispositivo=record["dispositivo"], delta_escena_m=shift.tolist(),
                                     delta_dimensiones_m=dimensions.tolist(),
                                     delta_giro_grados=(new["giro"] - old["giro"] + 180) % 360 - 180))
    if not measurements:
        raise ValueError("El ZIP no incluye vistas de calibración.")
    (output / "comparacion.json").write_text(json.dumps(measurements, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reference", choices=("anterior", "original"), default="anterior")
    args = parser.parse_args()
    compare(args.zip, args.output, args.reference)
