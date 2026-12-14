"""Read COLMAP models and run the COLMAP CLI (shared by every module).

COLMAP conventions that matter here:
  * image/keypoint coordinates have their origin at the top-left corner of the top-left pixel, so a pixel centre is at
    (0.5, 0.5). OpenCV detections (pixel centre at integers) must be shifted by +0.5 before using COLMAP intrinsics.
  * images.txt gives the world->camera pose as (qw qx qy qz tx ty tz): x_cam = R(q) x_world + t.
  * COLMAP 4.x also writes rigs.txt / frames.txt next to the model; they are ignored here.
All binary<->text conversion goes through `colmap model_converter`; the binary is found through $ANCORA_COLMAP or PATH.
"""
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field

import numpy as np

CAMERA_MODELS = {  # name -> (number of params, OpenCV-compatible layout builder)
    "SIMPLE_PINHOLE": 3, "PINHOLE": 4, "SIMPLE_RADIAL": 4, "RADIAL": 5, "OPENCV": 8,
    "OPENCV_FISHEYE": 8, "FULL_OPENCV": 12, "SIMPLE_RADIAL_FISHEYE": 4, "RADIAL_FISHEYE": 5,
}


def colmap_bin():
    """Path of the COLMAP executable ($ANCORA_COLMAP, else `colmap` on PATH)."""
    return os.environ.get("ANCORA_COLMAP") or shutil.which("colmap") or "colmap"


def run_colmap(args, log_path=None, check=True):
    """Run `colmap <args...>`; stdout+stderr go to log_path (append) if given. Returns the CompletedProcess."""
    cmd = [colmap_bin()] + [str(a) for a in args]
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    if log_path:
        with open(log_path, "ab") as f:
            f.write(("\n$ " + " ".join(cmd) + "\n").encode())
            f.flush()
            p = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, env=env)
    else:
        p = subprocess.run(cmd, capture_output=True, env=env)
    if check and p.returncode != 0:
        raise RuntimeError("colmap %s fallo (codigo %d)" % (str(args[0]), p.returncode))
    return p


@dataclass
class Camera:
    id: int
    model: str
    width: int
    height: int
    params: np.ndarray

    def k_dist(self):
        """(K 3x3, dist or None) in COLMAP pixel convention (pixel centre at +0.5), for cv2.undistortPoints / projectPoints."""
        p = self.params
        m = self.model
        if m == "SIMPLE_PINHOLE":
            fx = fy = p[0]; cx, cy = p[1], p[2]; d = None
        elif m == "PINHOLE":
            fx, fy, cx, cy = p[:4]; d = None
        elif m == "SIMPLE_RADIAL":
            fx = fy = p[0]; cx, cy = p[1], p[2]; d = np.array([p[3], 0, 0, 0], float)
        elif m == "RADIAL":
            fx = fy = p[0]; cx, cy = p[1], p[2]; d = np.array([p[3], p[4], 0, 0], float)
        elif m == "OPENCV":
            fx, fy, cx, cy = p[:4]; d = np.array(p[4:8], float)   # k1 k2 p1 p2
        elif m == "FULL_OPENCV":
            fx, fy, cx, cy = p[:4]; d = np.array(p[4:12], float)  # k1 k2 p1 p2 k3 k4 k5 k6
        else:
            raise ValueError("modelo de camara no soportado: " + m)
        return np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1]], float), d


@dataclass
class Image:
    id: int
    qvec: np.ndarray        # qw qx qy qz, world -> camera
    tvec: np.ndarray
    camera_id: int
    name: str
    xys: np.ndarray = field(default_factory=lambda: np.zeros((0, 2)))
    point3D_ids: np.ndarray = field(default_factory=lambda: np.zeros(0, int))

    def R(self):
        return qvec_to_rotmat(self.qvec)

    def center(self):
        """Camera centre in world coordinates."""
        return -self.R().T @ self.tvec


@dataclass
class Point3D:
    id: int
    xyz: np.ndarray
    rgb: np.ndarray
    error: float
    image_ids: np.ndarray
    point2D_idxs: np.ndarray


@dataclass
class Model:
    cameras: dict
    images: dict
    points3D: dict


def qvec_to_rotmat(q):
    w, x, y, z = q / np.linalg.norm(q)
    return np.array([
        [1 - 2 * y * y - 2 * z * z, 2 * x * y - 2 * w * z, 2 * x * z + 2 * w * y],
        [2 * x * y + 2 * w * z, 1 - 2 * x * x - 2 * z * z, 2 * y * z - 2 * w * x],
        [2 * x * z - 2 * w * y, 2 * y * z + 2 * w * x, 1 - 2 * x * x - 2 * y * y]])


def rotmat_to_qvec(R):
    t = np.trace(R)
    if t > 0:
        s = 2 * np.sqrt(t + 1); w = s / 4
        x = (R[2, 1] - R[1, 2]) / s; y = (R[0, 2] - R[2, 0]) / s; z = (R[1, 0] - R[0, 1]) / s
    else:
        i = int(np.argmax(np.diag(R))); j, k = (i + 1) % 3, (i + 2) % 3
        s = 2 * np.sqrt(1 + R[i, i] - R[j, j] - R[k, k])
        q = np.zeros(4); q[1 + i] = s / 4; q[1 + j] = (R[j, i] + R[i, j]) / s; q[1 + k] = (R[k, i] + R[i, k]) / s
        q[0] = (R[k, j] - R[j, k]) / s
        w, x, y, z = q
    q = np.array([w, x, y, z])
    return q if q[0] >= 0 else -q


def _data_lines(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.strip() and not line.startswith("#"):
                yield line.rstrip("\n")


def _image_lines(path):
    """Lines of images.txt without comments but KEEPING empty lines (an image without 2D points has an empty second line)."""
    with open(path, encoding="utf-8", errors="replace") as f:
        return [l.rstrip("\n") for l in f if not l.startswith("#")]


def read_model_txt(folder, with_points2d=True):
    """Read cameras.txt / images.txt / points3D.txt from `folder`."""
    cams = {}
    for line in _data_lines(os.path.join(folder, "cameras.txt")):
        p = line.split()
        cams[int(p[0])] = Camera(int(p[0]), p[1], int(p[2]), int(p[3]), np.array(p[4:], float))
    imgs = {}
    lines = _image_lines(os.path.join(folder, "images.txt"))
    for i in range(0, len(lines) - 1, 2):
        p = lines[i].split()
        iid = int(p[0])
        im = Image(iid, np.array(p[1:5], float), np.array(p[5:8], float), int(p[8]), " ".join(p[9:]))
        if with_points2d and i + 1 < len(lines):
            q = np.array(lines[i + 1].split(), float).reshape(-1, 3) if lines[i + 1].strip() else np.zeros((0, 3))
            im.xys, im.point3D_ids = q[:, :2], q[:, 2].astype(int)
        imgs[iid] = im
    pts = {}
    path = os.path.join(folder, "points3D.txt")
    if os.path.isfile(path):
        for line in _data_lines(path):
            p = line.split()
            tr = np.array(p[8:], float).reshape(-1, 2)
            pts[int(p[0])] = Point3D(int(p[0]), np.array(p[1:4], float), np.array(p[4:7], float), float(p[7]),
                                     tr[:, 0].astype(int), tr[:, 1].astype(int))
    return Model(cams, imgs, pts)


def read_model(folder, with_points2d=True):
    """Read a COLMAP model in text or binary form (binary is converted to a temporary text copy)."""
    if os.path.isfile(os.path.join(folder, "images.txt")):
        return read_model_txt(folder, with_points2d)
    with tempfile.TemporaryDirectory() as tmp:
        run_colmap(["model_converter", "--input_path", folder, "--output_path", tmp, "--output_type", "TXT"])
        return read_model_txt(tmp, with_points2d)


def convert_model(src, dst, output_type="BIN"):
    """colmap model_converter src -> dst (output_type BIN, TXT or PLY)."""
    os.makedirs(dst if output_type != "PLY" else os.path.dirname(dst) or ".", exist_ok=True)
    run_colmap(["model_converter", "--input_path", src, "--output_path", dst, "--output_type", output_type])


def transform_model(src, dst, sim3_3x4, in_bin=True):
    """Apply x' = A x + b (A = scale*R, 3x4 matrix [A|b]) with `colmap model_transformer`; dst is written as BIN.

    COLMAP 4.2.1 does NOT read a 3x4 matrix file: --transform_path must hold ONE line "scale qw qx qy qz tx ty tz" (the same format
    `model_aligner --transform_path` writes; x' = scale * R(q) x + t). The 3x4 matrix is converted to that form here."""
    m = np.asarray(sim3_3x4, float).reshape(3, 4)
    a, b = m[:, :3], m[:, 3]
    scale = float(np.cbrt(np.linalg.det(a)))
    if not scale > 0 or np.abs(a / scale @ (a / scale).T - np.eye(3)).max() > 1e-6:
        raise ValueError("la matriz no es una similitud (escala*rotacion)")
    q = rotmat_to_qvec(a / scale)
    os.makedirs(dst, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write(" ".join("%.17g" % float(v) for v in [scale, *q, *b]) + "\n")
        path = f.name
    try:
        run_colmap(["model_transformer", "--input_path", src, "--output_path", dst, "--transform_path", path])
    finally:
        os.unlink(path)


def largest_submodel(models_dir):
    """Of the numbered sub-folders (0, 1, 2 ...) of a mapper output, the one with the most registered images (None if empty)."""
    best, n_best = None, -1
    if not os.path.isdir(models_dir):
        return None
    for d in sorted(os.listdir(models_dir)):
        p = os.path.join(models_dir, d)
        if not (d.isdigit() and os.path.isdir(p)):
            continue
        n = _count_registered(p)
        if n > n_best:
            best, n_best = p, n
    return best


def _count_registered(folder):
    """Registered images of a model folder (text or binary)."""
    def count(txt):
        return len(_image_lines(txt)) // 2
    txt = os.path.join(folder, "images.txt")
    if os.path.isfile(txt):
        return count(txt)
    with tempfile.TemporaryDirectory() as tmp:
        run_colmap(["model_converter", "--input_path", folder, "--output_path", tmp, "--output_type", "TXT"])
        return count(os.path.join(tmp, "images.txt"))
