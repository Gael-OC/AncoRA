"""Localize the held-out photos and app frames exactly like the phone, with XFeat and matching on the GPU.

Usage: evaluar_gpu.py MAP_DIR OUT.pkl [--split prueba] [--distinct 0.15]
       evaluar_gpu.py --report A.pkl [B.pkl ...]

--distinct M makes the ratio test compare against the best neighbour more than M metres away, which a map
with several descriptors of one point needs (the phone would have to do the same).
"""
import argparse
import json
import pickle
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np

import comun as c
from comun import co

# The framings the app rotates through between attempts.
FRAMINGS = {"completo": {}, "recorte": dict(crop=True), "brillo": dict(tone="altas-luces"),
            "contraste": dict(tone="contraste"), "ampliado": dict(zoom=4 / 3)}


class Extractor(co.XFeat):
    def __init__(self, path):
        import onnxruntime as ort
        import torch  # noqa: F401  (loads the CUDA libraries onnxruntime needs)
        self.session = ort.InferenceSession(str(path), providers=["CUDAExecutionProvider"])
        if self.session.get_providers()[0] != "CUDAExecutionProvider":
            raise RuntimeError("ONNX Runtime no está usando la GPU")
        self.input = self.session.get_inputs()[0]


def frames(q):
    image, K = c.load_query(q)
    result = {}
    for key, options in FRAMINGS.items():
        framed, Kf, bounds = co.query_frame(image, K, include_bounds=True, **options)
        # Same conversion Localizer.solve applies to the K it receives.
        result[key] = (framed, Kf, bounds)
    return result


def retrieve_and_match(map_dir, items, neighbours):
    import torch
    from torch.utils.data import DataLoader, Dataset

    index = json.loads((map_dir / "indice.json").read_text())
    names = [s["id"] for s in index["sectors"]]
    packs = {n: np.fromfile(map_dir / f"{n}.bin", c.PACK) for n in names}
    if index.get("teologia_lateral"):
        packs["lateral"] = np.fromfile(map_dir / "TeologiaLateral.bin", c.PACK)
    tensors = {k: torch.nn.functional.normalize(torch.from_numpy(p["desc"].astype("f4")).cuda(), dim=1)
               for k, p in packs.items()}
    signatures = co.unit(np.asarray([co.decode(v["signature"]) for v in index["views"]]))
    centers = np.asarray(index["centers"], "f4")
    extract = Extractor(map_dir / "xfeat.onnx")

    class Frames(Dataset):
        def __len__(self):
            return len(items)

        def __getitem__(self, i):
            cv2.setNumThreads(1)
            return i, frames(items[i])

    rows = [None] * len(items)
    for i, framed in DataLoader(Frames(), batch_size=None, num_workers=12, collate_fn=lambda x: x):
        row = {}
        for key, (image, K, bounds) in framed.items():
            xy, desc = extract(image, bounds)
            scores = signatures @ co.unit(co.vlad(desc, centers))
            ranked = {}
            for score, view in zip(scores, index["views"]):
                ranked[view["sector"]] = max(score, ranked.get(view["sector"], -1.))
            query = torch.from_numpy(desc.copy()).cuda()
            found = {}
            for name, pack in tensors.items():
                similarity, best = torch.topk(query @ pack.T, neighbours, dim=1)
                distance = torch.sqrt(torch.clamp(2 - 2 * similarity, min=0))
                found[name] = (best.cpu().numpy().astype("i4"), distance.cpu().numpy().astype("f4"))
            row[key] = dict(xy=xy, K=K, ranked=sorted(ranked, key=ranked.get, reverse=True), matches=found)
        rows[i] = row
    return index, {k: p["xyz"].copy() for k, p in packs.items()}, rows


def init(index, clouds, distinct):
    global INDEX, CLOUDS, DISTINCT
    cv2.setNumThreads(1)
    cv2.setRNGSeed(20261225)
    INDEX, CLOUDS, DISTINCT = index, clouds, distinct


def neighbours_of(found, xyz):
    """(best, second) pairs in the form cv2's knnMatch returns them."""
    best, distance = found
    second = np.full(len(best), 1)
    if DISTINCT:
        apart = np.linalg.norm(xyz[best] - xyz[best[:, :1]], axis=2) > DISTINCT
        apart[:, -1] = True
        second = apart.argmax(axis=1)
    return [(SimpleNamespace(queryIdx=i, trainIdx=int(best[i, 0]), distance=float(distance[i, 0])),
             SimpleNamespace(queryIdx=i, trainIdx=int(best[i, second[i]]), distance=float(distance[i, second[i]])))
            for i in range(len(best))]


def solve(frame):
    """Mirror of campus_offline.Localizer.solve with recover=True, from precomputed matches."""
    xy, K = frame["xy"], frame["K"]
    sectors = {s["id"]: s for s in INDEX["sectors"]}
    poses, expanded, tried = [], [], 0
    for sector in frame["ranked"]:
        xyz = CLOUDS[sector]
        pairs = neighbours_of(frame["matches"][sector], xyz)
        strict = co.descriptor_matches(pairs, .83, .91)
        found = co.check_candidate(sector, sectors[sector]["center"], xyz, xy, strict, K, "general")
        tried += 1
        if found:
            poses.append(found)
        elif not poses:
            wider = co.descriptor_matches(pairs, .90, .99)
            if len(wider) > len(strict):
                other = co.check_candidate(sector, sectors[sector]["center"], xyz, xy, wider, K, "ampliado")
                if other:
                    expanded.append(other)
        if poses and poses[0]["inliers"] >= 48 and tried >= 2:
            break
    if not poses:
        if "lateral" in CLOUDS and "Teologia" in frame["ranked"][:2]:
            xyz = CLOUDS["lateral"]
            pairs = neighbours_of(frame["matches"]["lateral"], xyz)
            for ratio, limit in ((.83, .91), (.90, .99)):
                side = co.check_candidate("Teologia", sectors["Teologia"]["center"], xyz, xy,
                                          co.descriptor_matches(pairs, ratio, limit), K, "lateral")
                if side:
                    expanded.append(side)
                    break
        poses = expanded
    if not poses:
        return None
    poses.sort(key=lambda p: p["inliers"], reverse=True)
    best = poses[0]
    for p in poses[1:]:
        turn = p["T"][:3, :3] @ best["T"][:3, :3].T
        angle = np.arccos(np.clip((np.trace(turn) - 1) / 2, -1, 1))
        if p["inliers"] >= .72 * best["inliers"] and (np.linalg.norm(p["center"] - best["center"]) > 1 or angle > .14):
            return None
    return dict(sector=best["sector"], T=best["T"], inliers=best["inliers"])


def work(row):
    return {key: solve(frame) for key, frame in row.items()}


def boxes():
    """Corners of every building box in map metres."""
    registration = json.loads((c.WORK / "codigo/registro-app.json").read_text())
    M = np.array(registration["map_to_campus_rotation"]).reshape(3, 3)
    offset = np.array(registration["map_to_campus_translation"])
    result = {}
    for box in json.loads((c.WORK / "codigo/cajas-calibradas.json").read_text())["cajas"]:
        a = np.radians(box["giro"])
        turn = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
        signs = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)])
        campus = box["posicion"] + (signs * np.array(box["tamano"]) / 2) @ turn.T
        result[box["id"]] = (campus - offset) @ np.linalg.inv(M).T
    return result, M.T @ np.array([0, 1, 0.])


def level(T, up):
    """Tilt an estimate to the true vertical keeping the camera centre, as the app does with ARCore gravity."""
    R = T[:3, :3]
    center = -R.T @ T[:3, 3]
    have = up["estimated"]
    axis = np.cross(have, up["true"])
    s, cosine = np.linalg.norm(axis), float(have @ up["true"])
    A = cv2.Rodrigues(axis / s * np.arctan2(s, cosine))[0] if s > 1e-9 else np.eye(3)
    out = np.eye(4)
    out[:3, :3] = A @ R
    out[:3, 3] = -out[:3, :3] @ center
    return out


def error_of(estimate, q, corners, map_up, building):
    """How far the box of the building being looked at moves (the nearest one if none fills the picture)."""
    if building not in corners:
        centre = -q["R"].T @ q["t"]
        building = min(corners, key=lambda n: np.linalg.norm(corners[n].mean(axis=0) - centre))
    T_true = np.eye(4)
    T_true[:3, :3], T_true[:3, 3] = q["R"], q["t"]
    # ARCore gives the direction of "up" in the camera; the estimate is tilted to agree with it.
    up_camera = q["R"] @ map_up
    T = estimate["T"]
    up_estimated = T[:3, :3] @ map_up
    center = -T[:3, :3].T @ T[:3, 3]
    axis = np.cross(up_estimated, up_camera)
    s, cosine = np.linalg.norm(axis), float(up_estimated @ up_camera)
    A = cv2.Rodrigues(axis / s * np.arctan2(s, cosine))[0] if s > 1e-9 else np.eye(3)
    R = A @ T[:3, :3]
    points = corners[building]
    a = points @ R.T + (-R @ center)
    b = points @ T_true[:3, :3].T + T_true[:3, 3]
    return float(np.median(np.linalg.norm(a - b, axis=1)))


def looking_at(q, corners):
    """Building that fills most of the picture, from the true pose."""
    best, area = "ninguno", 0.
    for name, points in corners.items():
        low, high = points.min(axis=0), points.max(axis=0)
        grid = np.stack(np.meshgrid(*[np.linspace(a, b, 9) for a, b in zip(low, high)]), -1).reshape(-1, 3)
        cam = grid @ q["R"].T + q["t"]
        uv = cam[cam[:, 2] > 1] @ q["K"].T
        uv = uv[:, :2] / uv[:, 2:]
        uv = uv[(uv[:, 0] >= 0) & (uv[:, 0] < 2 * q["K"][0, 2]) & (uv[:, 1] >= 0) & (uv[:, 1] < 2 * q["K"][1, 2])]
        if len(uv) >= 6:
            hull = cv2.contourArea(cv2.convexHull((uv / (2 * q["K"][:2, 2])).astype("f4")))
            if hull > area:
                best, area = name, hull
    return best


def evaluate(map_dir, out, split, distinct, group):
    items = [q for q in c.queries() if q["split"] == split and (not group or q["group"] == group)]
    corners, map_up = boxes()
    index, clouds, rows = retrieve_and_match(Path(map_dir), items, 8 if distinct else 2)
    with Pool(16, initializer=init, initargs=(index, clouds, distinct)) as pool:
        solved = pool.map(work, rows, chunksize=2)
    result = []
    for q, estimates in zip(items, solved):
        building = looking_at(q, corners)
        errors = {k: None if e is None else error_of(e, q, corners, map_up, building) for k, e in estimates.items()}
        result.append(dict(name=q["name"], group=q["group"], building=building, errors=errors,
                           inliers={k: 0 if e is None else e["inliers"] for k, e in estimates.items()}))
    Path(out).write_bytes(pickle.dumps(result))
    print(len(result), "evaluadas", flush=True)
    report([out])


def summary(rows):
    n = len(rows)
    full = [r["errors"]["completo"] for r in rows]
    good_full = sum(e is not None and e <= 1 for e in full)
    bad_full = sum(e is not None and e > 1 for e in full)
    good = sum(any(e is not None and e <= 1 for e in r["errors"].values()) for r in rows)
    bad = sum(e is not None and e > 1 for r in rows for e in r["errors"].values())
    solved = sum(e is not None for r in rows for e in r["errors"].values())
    right = [e for r in rows for e in r["errors"].values() if e is not None and e <= 1]
    return (f"n={n:4d} | 1er intento bien {100 * good_full / n:5.1f}% mal {100 * bad_full / n:4.1f}% | "
            f"algún encuadre bien {100 * good / n:5.1f}% | respuestas >1 m {100 * bad / max(1, solved):4.1f}% | "
            f"error mediano {np.median(right) if right else float('nan'):.2f} m")


def report(paths):
    for path in paths:
        rows = pickle.loads(Path(path).read_bytes())
        print(f"== {Path(path).stem}")
        print(f"  {'TOTAL':22s} {summary(rows)}")
        for key in ("group", "building"):
            parts = defaultdict(list)
            for r in rows:
                parts[r[key]].append(r)
            for name in sorted(parts):
                print(f"  {name:22s} {summary(parts[name])}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("args", nargs="+")
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--split", default="prueba")
    parser.add_argument("--distinct", type=float, default=0.0)
    parser.add_argument("--group", default="", help="only the queries of one batch")
    options = parser.parse_args()
    if options.report:
        report(options.args)
    else:
        evaluate(options.args[0], options.args[1], options.split, options.distinct, options.group)
