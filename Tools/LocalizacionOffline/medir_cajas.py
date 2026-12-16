"""Mide controles físicos en ENU desde las cámaras COLMAP, sin una pose del APK."""
import argparse
from itertools import combinations
import json
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import least_squares

from colmap_campus import cameras, image_records, pose


def measure(observations, poses, calibrations):
    views = []
    for row in observations:
        R, t, camera_id = poses[row["imagen"]]
        K, D = calibrations[camera_id].calibration(*row["tamano"])
        uv = np.asarray(row["px"], dtype=float)
        direction = R.T @ np.r_[cv2.undistortPoints(uv.reshape(1, 1, 2), K, D).ravel(), 1.]
        views.append((R, t, K, D, uv, direction / np.linalg.norm(direction), -R.T @ t))
    if len(views) < 2:
        raise ValueError("Se requieren dos o más vistas registradas de la misma esquina.")
    if len({row["imagen"] for row in observations}) != len(views):
        raise ValueError("Una foto aparece más de una vez en el control.")
    parallax = max(np.degrees(np.arccos(np.clip(a[5] @ b[5], -1., 1.))) for a, b in combinations(views, 2))
    if parallax < 3:
        raise ValueError(f"Paralaje insuficiente: {parallax:.1f}°.")
    projectors = [np.eye(3) - np.outer(row[5], row[5]) for row in views]
    seed = np.linalg.lstsq(np.vstack(projectors), np.concatenate([p @ view[6] for p, view in zip(projectors, views)]),
                           rcond=None)[0]

    def residuals(xyz):
        return np.concatenate([
            cv2.projectPoints(xyz.reshape(1, 3), cv2.Rodrigues(R)[0], t, K, D)[0].ravel() - uv
            for R, t, K, D, uv, _, _ in views
        ])

    fit = least_squares(residuals, seed)
    errors = np.linalg.norm(fit.fun.reshape(-1, 2), axis=1)
    if not fit.success or max(errors) > 4 or any((R @ fit.x + t)[2] <= 0 for R, t, *_ in views):
        raise ValueError(f"Controles incompatibles; residuo máximo {max(errors):.1f} px.")
    return fit.x, errors, parallax


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("model", "controls", "registration", "output"):
        parser.add_argument(f"--{key}", type=Path, required=True)
    args = parser.parse_args()
    controls = json.loads(args.controls.read_text())
    names = {o["imagen"] for c in controls for o in c["observaciones"]}
    poses = {name: pose(header) for name, header, _ in image_records(args.model / "images.bin", names, False)}
    if names - poses.keys():
        raise ValueError(f"Vistas sin pose COLMAP: {sorted(names - poses.keys())}")
    cams = cameras(args.model / "cameras.bin")
    registration = json.loads(args.registration.read_text())
    A = np.array(registration["map_to_campus_rotation"]).reshape(3, 3)
    t = np.array(registration["map_to_campus_translation"])
    result = []
    for control in controls:
        enu, errors, parallax = measure(control["observaciones"], poses, cams)
        result.append(dict(edificio=control["edificio"], control=control["control"], enu_m=enu.tolist(),
                           escena_m=(A @ enu + t).tolist(), error_px=errors.tolist(), paralaje_grados=float(parallax)))
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
