"""Shared data access for the GPU reinforcement scripts (runs on the server)."""
import hashlib
import json
import struct
import sys
from pathlib import Path

import cv2
import numpy as np

HOME = Path.home()
PACKAGE = HOME / "ancora-mapa-campus-2026-11-13"
PREVIOUS = HOME / "ancora-refuerzo-2026-12-22"
WORK = HOME / "ancora-refuerzo-2026-12-25"
SFM = WORK / "sfm"
IMAGES = WORK / "imagenes"
# Copy of the repository's offline tools and of the packs the app ships today.
TOOLS = WORK / "codigo/offline"
APP_MAP = WORK / "mapa-app"
MODEL_NOV = PACKAGE / "resultados-a5000/corridas/sift-incremental/modelo-metrico"
DENSE = PACKAGE / "resultados-a5000/trabajo/densa-todas-sift-20261218-185122"
MVS = DENSE / "mvs"
CLOUD = DENSE / "nube-densa-cache16.ply"
CATALOG = PACKAGE / "catalogo.csv"
SECTORS = ["Teologia", "CienciasBasicas", "X1", "EIC"]
PACK = np.dtype([("xyz", "<f4", 3), ("desc", "i1", 64)])

sys.path.insert(0, str(TOOLS))
import campus_offline as co  # noqa: E402
from colmap_campus import OBSERVATION, cameras, image_records, point_records, pose, walk_catalog  # noqa: E402

APP_FRAMES = ("rec", "d22rec")
# Batches measured on their own before they are used to build or train anything.
NEW = ("t22", "cata")


def cell(center):
    key = f"{int(np.floor(center[0] / 5))},{int(np.floor(center[1] / 5))}"
    return hashlib.md5(key.encode()).digest()[0] % 8


def split_of(group, center):
    """App recordings are never used to build anything; photos are held out in 5 m ground cells."""
    if group in NEW:
        return "nueva"
    if group in APP_FRAMES:
        return "prueba"
    value = cell(center)
    if group == "d22":
        # The hardest light: hold out more of it, and pick checkpoints with other days.
        return "prueba" if value < 3 else "mapa"
    return "prueba" if value < 2 else "validacion" if value == 2 else "mapa"


def queries():
    """Every December photo or app frame with a trusted pose, its intrinsics and split.

    Poses come from dense matching (verdad.py) when available, else from the SIFT registration.
    """
    state = json.loads((SFM / "estado.json").read_text())
    dense = WORK / "verdad.json"
    if dense.exists():
        truth = json.loads(dense.read_text())
        result = []
        for q in state["queries"]:
            p = truth.get(q["name"])
            if not p or not p["trusted"]:
                continue
            R, t = np.array(p["R"]), np.array(p["t"])
            center = -R.T @ t
            K = np.array([[p["f"], 0, p["cx"]], [0, p["f"], p["cy"]], [0, 0, 1.]])
            if "K" in q:
                fx, fy, cx, cy = q["K"]
                K = np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1.]])
            result.append(dict(name=q["name"], group=q["group"], R=R, t=t, center=center, K=K, k=float(p["k"]),
                               inliers=p["inliers"], split=split_of(q["group"], center)))
        return result
    poses = json.loads((PREVIOUS / "sfm/poses.json").read_text())
    for batch in state["batches"]:
        poses.update(json.loads((SFM / f"poses-{batch}.json").read_text()))
    result = []
    for q in state["queries"]:
        p = poses.get(q["name"])
        if not p or p["inliers"] < (60 if q["group"] in APP_FRAMES else 80):
            continue
        R, t = np.array(p["R"]), np.array(p["t"])
        center = -R.T @ t
        f, cx, cy, k = p["params"]
        if "K" in q:
            fx, fy, qx, qy = q["K"]
            K = np.array([[fx, 0, qx], [0, fy, qy], [0, 0, 1.]])
            k = 0.0
        else:
            K = np.array([[f, 0, cx - .5], [0, f, cy - .5], [0, 0, 1.]])
        result.append(dict(name=q["name"], group=q["group"], R=R, t=t, center=center, K=K, k=float(k),
                           inliers=p["inliers"], split=split_of(q["group"], center)))
    return result


def load_query(q):
    """Undistorted gray image and its OpenCV intrinsics."""
    image = cv2.imread(str(IMAGES / q["name"]), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise ValueError(f"No se puede leer {q['name']}")
    if q["k"]:
        image = cv2.undistort(image, q["K"], np.array([q["k"], 0, 0, 0.]))
    return image, q["K"].copy()


def nov_views():
    """November photos as the dense reconstruction left them: undistorted, at most 1000 px, with depth."""
    cams = cameras(MVS / "sparse/cameras.bin")
    wanted = {str(p.relative_to(MVS / "images")) for p in (MVS / "images").rglob("*.jpg")}
    result = []
    for name, header, _ in image_records(MVS / "sparse/images.bin", wanted, observations=False):
        R, t, camera = pose(header)
        c = cams[camera]
        K, _ = c.calibration(c.width, c.height)
        result.append(dict(name=name, R=R, t=t, center=-R.T @ t, K=K, width=c.width, height=c.height))
    return result


def read_depth(name):
    path = MVS / "stereo/depth_maps" / f"{name}.geometric.bin"
    with path.open("rb") as source:
        header = b""
        while header.count(b"&") < 3:
            header += source.read(1)
        width, height, channels = (int(v) for v in header.split(b"&")[:3])
        data = np.fromfile(source, "<f4")
    return data.reshape(height, width, channels)[..., 0] if channels > 1 else data.reshape(height, width)


def cloud():
    """Dense November point cloud as an (N, 3) float32 array in map metres."""
    with CLOUD.open("rb") as source:
        count = 0
        while (line := source.readline().strip()) != b"end_header":
            if line.startswith(b"element vertex"):
                count = int(line.split()[-1])
        kind = np.dtype([("xyz", "<f4", 3), ("n", "<f4", 3), ("rgb", "u1", 3)])
        data = np.fromfile(source, kind, count)
    return np.ascontiguousarray(data["xyz"])


def model_points(ids=None):
    """{id: xyz} of the November sparse model."""
    path = MODEL_NOV / "points3D.bin"
    result = {}
    with path.open("rb") as source:
        count, = struct.unpack("<Q", source.read(8))
        head = struct.Struct("<Q3d3BdQ")
        for _ in range(count):
            point_id, x, y, z, *_, error, track = head.unpack(source.read(head.size))
            source.seek(track * 8, 1)
            if (ids is None or point_id in ids) and error <= 3.5:
                result[point_id] = (x, y, z)
    return result
