"""Registra fotos existentes sobre puntos COLMAP fijos para ensayar referencias de Campus DEV."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

import cv2
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

from campus_offline import Localizer, gray, query_frame, unit, vlad
from colmap_campus import OBSERVATION, SECTORS, cameras, image_records, point_records, pose, walk_catalog

SIFT = cv2.SIFT_create(nfeatures=2200, contrastThreshold=.018)
MATCH = cv2.BFMatcher(cv2.NORM_L2)


def camera_matrix(R, t):
    matrix = np.eye(4)
    matrix[:3, :3], matrix[:3, 3] = R, t.ravel()
    return matrix


def select_training(root, gap):
    last = None
    for path in sorted(root.rglob("*.jpg")):
        stamp = re.search(r"IMG_\d{8}_(\d{2})(\d{2})(\d{2})$", path.stem)
        if not stamp or not path.stat().st_size:
            continue
        h, m, s = map(int, stamp.groups())
        second = h*3600 + m*60 + s
        if last is not None and second-last < gap:
            continue
        with Image.open(path) as image:
            exif = image.getexif()
            if image.size != (4096, 2304) or exif.get(272) != "Xiaomi 15T" or exif.get(274, 1) != 1:
                continue
        last = second
        yield dict(path=str(path.resolve()), group="15T-originales-17", time_s=second)


def references(model, catalog, index):
    walk = walk_catalog(catalog, SECTORS.values())
    cams = cameras(model / "cameras.bin")
    views = index["views"]
    tree = cKDTree(np.array([v["center"] for v in views]))
    data, counts = {}, Counter()
    for name, header, raw in image_records(model / "images.bin", walk):
        R, t, camera = pose(header)
        center = -R.T @ t
        distance, i = tree.query(center)
        if distance > 1e-5 or walk[name]["sector"] != views[i]["sector"]:
            continue
        obs = np.frombuffer(raw, OBSERVATION)
        data[i] = (name, cams[camera], obs)
        counts.update(map(int, obs["id"][obs["id"] >= 0]))
    xyz = {id_: p for id_, p, error in point_records(model / "points3D.bin", {k for k,v in counts.items() if v >= 2})
           if error <= 3.5 and np.isfinite(p).all()}
    print(f"{len(data)} referencias enlazadas a VLAD; {len(xyz)} puntos observados al menos dos veces", flush=True)
    return data, xyz


def ref_features(photo, camera, observations, xyz):
    image = gray(photo)
    points, desc = SIFT.detectAndCompute(image, None)
    wh = np.array(image.shape[::-1])
    if not points:
        return None
    ids = observations["id"]
    usable = np.fromiter((int(i) in xyz for i in ids), dtype=bool, count=len(ids))
    if not usable.any():
        return None
    coords = observations["xy"][usable] * wh / [camera.width, camera.height] - .5
    distance, nearest = cKDTree(coords).query([k.pt for k in points])
    linked = np.full(len(points), -1, "i8")
    keep = distance <= 1.8
    linked[keep] = ids[usable][nearest[keep]]
    return desc, linked


def rank_refs(scores, views, ref_data, limit):
    sectors = Counter()
    chosen = []
    for i in np.argsort(-scores, kind="stable"):
        if i not in ref_data:
            continue
        view = views[i]
        name = view["sector"]
        if sectors[name] >= max(6, limit//2):
            continue
        if any(other["sector"] == name and np.dot(view["forward"], other["forward"]) > .992 and
               np.linalg.norm(np.subtract(view["center"], other["center"])) < 1.5 for other in chosen):
            continue
        chosen.append(view)
        sectors[name] += 1
        yield int(i)
        if len(chosen) == limit:
            break


def match_reference(query, ref):
    descriptors, ids = ref
    if descriptors is None or len(descriptors) < 2:
        return []
    nearest = MATCH.knnMatch(query, descriptors, k=2)
    unique = {}
    for best, other in nearest:
        id_ = int(ids[best.trainIdx])
        if id_ < 0 or best.distance >= .78 * other.distance:
            continue
        loss = best.distance / other.distance
        if id_ not in unique or loss < unique[id_][1]:
            unique[id_] = (best.queryIdx, loss)
    return [(p, i, loss) for p, (i,loss) in unique.items()]


def estimate(rows, query_xy, xyz, K, distortion, minimum, shape):
    if len(rows) < minimum:
        return None
    world = np.array([xyz[id_] for id_, _, _ in rows], dtype="f8")
    pixels = query_xy[[i for _, i, _ in rows]]
    success, r, t, initial = cv2.solvePnPRansac(world, pixels, K, distortion, iterationsCount=650,
        reprojectionError=3.1, confidence=.999, flags=cv2.SOLVEPNP_EPNP)
    if not success or len(initial) < minimum:
        return None
    r, t = cv2.solvePnPRefineLM(world[initial.ravel()], pixels[initial.ravel()], K, distortion, r, t)
    R = cv2.Rodrigues(r)[0]
    reprojected = cv2.projectPoints(world, r, t, K, distortion)[0].reshape(-1, 2)
    errors = np.linalg.norm(reprojected-pixels, axis=1)
    indices = np.flatnonzero((errors <= 3.) & (world @ R[2] + t[2, 0] > 0))
    if len(indices) < minimum:
        return None
    area = cv2.contourArea(cv2.convexHull(pixels[indices].astype("f4"))) / np.prod(shape)
    if area < .025 or np.max(np.ptp(world[indices],axis=0)) < 2:
        return None
    return dict(T=camera_matrix(R, t), center=-R.T @ t.ravel(), inliers=[rows[i] for i in indices],
                error=float(np.median(errors[indices])), coverage=float(area))


def pose_distance(first, second):
    R = first["T"][:3,:3] @ second["T"][:3,:3].T
    return (np.linalg.norm(first["center"]-second["center"]),
            np.rad2deg(Rotation.from_matrix(R).magnitude()))


def agreement(first, other):
    distance, degrees = pose_distance(first, other)
    return distance <= .85 and degrees <= 3.


def pooled(rows):
    by_id, pixels = {}, set()
    for id_, i, loss in sorted(rows, key=lambda v:v[2]):
        if id_ not in by_id and i not in pixels:
            by_id[id_] = (id_, i, loss)
            pixels.add(i)
    return list(by_id.values())


def fused(solutions, views, query_xy, xyz, K, distortion, shape):
    ranked = sorted(solutions, key=lambda s:(-len(s["inliers"]), s["error"]))
    for seed in ranked:
        v = views[seed["ref"]]
        agreeing = [s for s in ranked if views[s["ref"]]["sector"] == v["sector"] and agreement(seed,s)]
        separated = [s for s in agreeing if np.linalg.norm(np.subtract(v["center"],views[s["ref"]]["center"])) >= 1.5
                     or np.dot(v["forward"], views[s["ref"]]["forward"]) <= .976]
        if not separated:
            continue
        # Do not use a pose with a similarly supported second interpretation.
        if any(len(s["inliers"]) >= .85*len(seed["inliers"]) and not agreement(seed,s)
               and views[s["ref"]]["sector"] != v["sector"] for s in ranked):
            continue
        fit = estimate(pooled(x for s in agreeing for x in s["inliers"]), query_xy, xyz, K, distortion, 24, shape)
        if fit and all(agreement(fit, s) for s in agreeing[:2]):
            return fit, v["sector"], agreeing
    return None


def frame_intrinsics(query, original_shape, shape, phone_camera):
    h, w = original_shape
    sx, sy = shape[1]/w, shape[0]/h
    if "K" in query:
        K = np.array(query["K"], "f8")
        D = np.asarray(query.get("distortion", np.zeros(4)), "f8")
        # ARCore PGM and approximate JPEG intrinsics retain their own source.
        source = query.get("intrinsics_source", "intrínsecos de consulta")
    else:
        reference, D = phone_camera.calibration(w, round(w*phone_camera.height/phone_camera.width))
        reference[1, 2] += (h-round(w*phone_camera.height/phone_camera.width))*.5
        K = reference
        source = "15T COLMAP 4:3 → recorte central 16:9 supuesto"
    resize = np.array([sx, sy])
    K[:2] *= resize[:, None]
    K[:2,2] += .5*(resize-1)
    return K, D, source


def run(args):
    cv2.setNumThreads(2)
    engine = Localizer(args.map, 2)
    views = engine.views
    photos = args.photos
    data, xyz = references(args.model, args.catalog, engine.index)
    known_camera = cameras(args.model / "cameras.bin")[args.camera_id]
    cache = {}
    selection = []
    if args.training:
        selection.extend(select_training(args.training, args.seconds))
    for manifest in args.queries or []:
        selection.extend(dict(r, group=manifest.stem) for r in json.loads(manifest.read_text()))
    if not selection:
        raise ValueError("Sin fotos de consulta.")
    seen = set()
    with args.output.open("w") as output:
        for n, q in enumerate(selection, 1):
            name = q["path"]
            if name in seen:
                continue
            seen.add(name)
            raw = gray(Path(name))
            target_w = min(1056, raw.shape[1])
            image = cv2.resize(raw, (target_w, round(raw.shape[0]*target_w/raw.shape[1])), interpolation=cv2.INTER_AREA)
            K, D, source = frame_intrinsics(q, raw.shape, image.shape, known_camera)
            full, _, bounds = query_frame(image, K, include_bounds=True)
            _, descr = engine.extract(full,bounds)
            scores = engine.signatures @ unit(vlad(descr,engine.centers))
            keypoints, sd = SIFT.detectAndCompute(image, None)
            query_xy = np.array([k.pt for k in keypoints], "f8")
            solutions = []
            if sd is not None:
                for i in rank_refs(scores, views, data, args.references):
                    reference, camera, obs = data[i]
                    if i not in cache:
                        cache[i] = ref_features(photos / reference, camera, obs, xyz)
                    if cache[i] is None:
                        continue
                    rows = match_reference(sd, cache[i])
                    fit = estimate(rows, query_xy, xyz, K, D, 12, image.shape)
                    if fit is not None and np.linalg.norm(fit["center"]-views[i]["center"]) <= 24:
                        solutions.append(dict(fit,ref=i))
            result = fused(solutions, views, query_xy, xyz, K, D, image.shape)
            record = dict(query=q, accepted=bool(result), proposals=len(solutions), intrinsics_source=source)
            if result:
                fit, sector, support = result
                record.update(candidate=sector, center=fit["center"].tolist(), T_camera_map=fit["T"].tolist(),
                    T_camera_map_row_major=fit["T"].ravel().tolist(), inliers=len(fit["inliers"]),
                    reprojection_px=fit["error"], coverage=fit["coverage"], K=K.tolist(), distortion=D.tolist(),
                    size=list(image.shape[::-1]), references=[data[s["ref"]][0] for s in support],
                    tracks=[dict(id=id_, xyz=xyz[id_], xy=query_xy[i].tolist()) for id_,i,_ in fit["inliers"]])
            output.write(json.dumps(record, ensure_ascii=False) + "\n")
            if n % 10 == 0 or n == len(selection):
                print(f"{n}/{len(selection)} · caché {len(cache)} referencias", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for item in ("map", "model", "catalog", "photos", "output"):
        parser.add_argument("--" + item, required=True, type=Path)
    parser.add_argument("--training", type=Path)
    parser.add_argument("--seconds", type=int, default=4)
    parser.add_argument("--camera-id", type=int, default=1)
    parser.add_argument("--references", type=int, default=26)
    parser.add_argument("--queries", nargs="+", type=Path)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
