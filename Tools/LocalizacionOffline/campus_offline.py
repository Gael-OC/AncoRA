"""Exportación y localización de fachadas XFeat sobre el COLMAP métrico de AncoRA."""
import argparse
import base64
from collections import Counter, defaultdict
import contextlib
import csv
import hashlib
import itertools
import json
from pathlib import Path
import shutil
import socket
import tempfile
import time

import cv2
import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

from colmap_campus import SECTORS, OBSERVATION, cameras, image_records, point_records, pose, walk_catalog
from exportar_onnx import XFEAT_REVISION
from geometria import estimate_pose

WIDTH, HEIGHT, TOP_K, DIM = 640, 480, 1800, 64
VERSION = 1
MATCHER = cv2.BFMatcher(cv2.NORM_L2)


@contextlib.contextmanager
def no_network():
    connect, connect_ex = socket.socket.connect, socket.socket.connect_ex
    def blocked(*args, **kwargs):
        raise RuntimeError("Estos comandos trabajan sin red.")
    socket.socket.connect = socket.socket.connect_ex = blocked
    try:
        yield
    finally:
        socket.socket.connect, socket.socket.connect_ex = connect, connect_ex


def sha(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def unit(x, axis=-1):
    return x / np.maximum(1e-12, np.linalg.norm(x, axis=axis, keepdims=True))


def encode(x):
    return base64.b64encode(np.rint(np.clip(x, -1, 1) * 127).astype("i1").tobytes()).decode()


def decode(x):
    return np.frombuffer(base64.b64decode(x), dtype="i1").astype("f4") / 127


class XFeat:
    def __init__(self, path, threads):
        import onnxruntime as ort
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
        self.input = self.session.get_inputs()[0]
        if self.input.shape != [1, 1, HEIGHT, WIDTH]:
            raise ValueError("Exportar XFeat a 640×480 con exportar_onnx.py")

    def __call__(self, image, bounds=None):
        gray = cv2.resize(image, (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA)
        f, points, rel = self.session.run(["descriptores", "puntos", "fiabilidad"],
                                          {self.input.name: gray[None, None].astype("f4") / 255})
        p = points[0, 0]
        y, x = np.where((p >= .05) & (p == cv2.dilate(p, np.ones((5, 5), "u1"))))
        if bounds is not None:
            left, top, right, bottom = camera_pixels(bounds)
            inside = (x >= left) & (x < right) & (y >= top) & (y < bottom)
            y, x = y[inside], x[inside]
        fx, fy = (x + .5) / 8 - .5, (y + .5) / 8 - .5
        rx, ry = np.clip(np.floor(fx + .5).astype(int), 0, WIDTH//8-1), np.clip(np.floor(fy + .5).astype(int), 0, HEIGHT//8-1)
        order = np.argsort(-(p[y, x] * rel[0, 0, ry, rx]), kind="stable")[:TOP_K]
        # Linear sampling with edge replication, identical to MobileLocalizer.
        fx = np.clip(fx[order], 0, WIDTH//8-1)
        fy = np.clip(fy[order], 0, HEIGHT//8-1)
        x0, y0 = fx.astype(int), fy.astype(int)
        x1, y1 = np.minimum(x0+1, WIDTH//8-1), np.minimum(y0+1, HEIGHT//8-1)
        dx, dy = (fx-x0)[:, None], (fy-y0)[:, None]
        d = f[0]
        top = (1-dx)*d[:, y0, x0].T + dx*d[:, y0, x1].T
        bottom = (1-dx)*d[:, y1, x0].T + dx*d[:, y1, x1].T
        return np.column_stack([x[order], y[order]]).astype("f4"), unit((top*(1-dy) + bottom*dy).astype("f4"))


def camera_pixels(bounds):
    # Discard padding and keep the 5x5 maximum test away from its artificial edges.
    x, y, width, height = bounds
    return (x + (2 if x > 0 else 0), y + (2 if y > 0 else 0),
            x + width - (2 if x + width < WIDTH else 0),
            y + height - (2 if y + height < HEIGHT else 0))


def vlad(desc, centers):
    cells = np.argmax(desc @ centers.T - .5 * np.sum(centers**2, axis=1), axis=1)
    agg = np.zeros_like(centers)
    np.add.at(agg, cells, desc - centers[cells])
    return unit(unit(agg).ravel())


def gray(path):
    im = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if im is None:
        raise ValueError(f"No se puede leer {path}")
    return im


def associate(cam, R, t, obs, points, keypoints):
    valid = np.fromiter((i in points for i in obs["id"]), dtype=bool, count=len(obs))
    ids = obs["id"][valid]
    if not len(ids) or not len(keypoints):
        return [], np.empty(0)
    xy = obs["xy"][valid] * [WIDTH / cam.width, HEIGHT / cam.height] - .5
    xyz = np.array([points[i] for i in ids])
    K, d = cam.calibration(WIDTH, HEIGHT)
    uv = cv2.projectPoints(xyz, cv2.Rodrigues(R)[0], t, K, d)[0].reshape(-1, 2)
    err = np.linalg.norm(uv - xy, axis=1)
    distance, ix = cKDTree(keypoints).query(uv, distance_upper_bound=2.6)
    good = np.flatnonzero((err <= 1.5) & np.isfinite(distance) & ((xyz @ R[2] + t[2]) > 0))
    used = set()
    results = []
    for i in good[np.argsort(distance[good], kind="stable")]:
        if ix[i] not in used:
            results.append((ids[i], ix[i]))
            used.add(ix[i])
    return results, err


def pick_points(observations, points, limit):
    bins = defaultdict(list)
    for id_, samples in observations.items():
        if len(samples) < 2:
            continue
        desc = np.asarray(samples)
        agreement = desc @ unit(desc.mean(axis=0))
        good = desc[agreement >= .72]
        if len(good) < 2:
            continue
        xyz = points[id_]
        cell = tuple(np.floor(np.asarray(xyz) / .45).astype(int))
        bins[cell].append((len(good), float(agreement.mean()), id_, xyz, unit(good.mean(axis=0))))
    for entries in bins.values():
        entries.sort(key=lambda q: (-q[0], -q[1], q[2]))
    spread = sorted(bins.values(), key=lambda entries: (-entries[0][0], -entries[0][1], entries[0][2]))
    rows = (row for level in itertools.zip_longest(*spread) for row in level if row is not None)
    return list(itertools.islice(rows, limit))


def export(args, lateral_origin=None):
    rows = walk_catalog(args.catalog, args.sectors)
    excluded = set(args.exclude_session)
    holdout = set()
    groups = defaultdict(list)
    for name, row in rows.items():
        groups[(row["sector"], row["sesion"])].append(name)
    for names in groups.values():
        if args.holdout_step and len(names) >= args.holdout_step:
            holdout.update(names[args.holdout_step//2::args.holdout_step])
    holdout.update(name for name in rows if rows[name]["sesion"] in excluded)
    hashes = {rows[name]["sha256"] for name in holdout if rows[name]["sha256"]}
    wanted = {name for name, row in rows.items() if name not in holdout and row["sha256"] not in hashes}
    if lateral_origin is not None:
        wanted = {name for name, header, _ in image_records(args.model / "images.bin", wanted, False)
                  if is_teologia_lateral(header, lateral_origin)}
    cams = cameras(args.model / "cameras.bin")
    records = list(image_records(args.model / "images.bin", wanted))
    counts = Counter()
    for _, _, raw in records:
        counts.update(int(i) for i in np.frombuffer(raw, OBSERVATION)["id"] if i >= 0)
    points = {id_: xyz for id_, xyz, err in point_records(args.model / "points3D.bin", {p for p, n in counts.items() if n >= 2})
              if err <= 3.5 and np.isfinite(xyz).all()}
    del counts
    extractor = XFeat(args.onnx, args.threads)
    views, samples = [], []
    per_sector = {name: defaultdict(list) for name in args.sectors}
    projection_errors = defaultdict(list)
    for number, (name, header, raw) in enumerate(records, 1):
        R, t, camera_id = pose(header)
        im = gray(args.photos / name)
        cam = cams[camera_id]
        if abs(im.shape[1] / im.shape[0] - cam.width / cam.height) > .012:
            raise ValueError(f"Orientación o recorte incompatible: {name}, {im.shape}")
        xy, desc = extractor(im)
        obs = np.frombuffer(raw, OBSERVATION)
        associations, errors = associate(cam, R, t, obs, points, xy)
        sector = rows[name]["sector"]
        projection_errors[camera_id].extend(np.percentile(errors, [50, 90]) if len(errors) else [])
        for point, index in associations:
            per_sector[sector][point].append(desc[index].copy())
        if len(associations) >= 16:
            views.append(dict(sector=sector, center=(-R.T @ t).tolist(), forward=R[2].tolist(), desc=desc.astype("f2")))
            samples.append(desc[::24])
        if number % 100 == 0 or number == len(records):
            print(f"{number}/{len(records)} referencias procesadas", flush=True)
    if not views:
        raise ValueError("Sin vistas con soporte 2D–3D.")
    cv2.setRNGSeed(20261214)
    _, _, centers = cv2.kmeans(np.concatenate(samples), 16, None,
                               (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_MAX_ITER, 32, 1e-4),
                               1, cv2.KMEANS_PP_CENTERS)
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    sectors = []
    for sector, observation in per_sector.items():
        data = pick_points(observation, points, args.points)
        if not data:
            raise ValueError(f"{sector}: ningún descriptor estable visible en dos vistas a pie.")
        xyz = np.array([row[3] for row in data], dtype="<f4")
        desc = np.array([row[4] for row in data])
        pack = np.empty(len(data), dtype=[("xyz", "<f4", 3), ("desc", "i1", DIM)])
        pack["xyz"], pack["desc"] = xyz, np.rint(desc * 127).astype("i1")
        path = out / f"{sector}.bin"
        pack.tofile(path)
        sectors.append(dict(id=sector, count=len(pack), center=np.median(xyz, axis=0).tolist(), sha256=sha(path)))
    for view in views:
        view["signature"] = encode(vlad(view.pop("desc").astype("f4"), centers))
    with (out / "indice.json").open("w") as f:
        json.dump(dict(version=VERSION, width=WIDTH, height=HEIGHT, top_k=TOP_K, dimension=DIM,
                       onnx_sha256=sha(args.onnx), revision=XFEAT_REVISION, model="ENU metres",
                       centers=centers.tolist(), sectors=sectors, views=views), f, separators=(",", ":"))
    shutil.copy2(args.onnx, out / "xfeat.onnx")
    shutil.copy2(args.alignment, out / "registro.json")
    report = dict(sectors=sectors, views=len(views), references=len(records), cameras={str(k): vars(v) for k, v in cams.items()},
                  projection_px={k: np.median(np.array(v).reshape(-1, 2), axis=0).tolist()
                                 for k, v in projection_errors.items()},
                  held_out=len(holdout))
    write_json(out.parent / (out.name + "-exportacion.json"), report)
    if holdout:
        queries = []
        for name, header, _ in image_records(args.model / "images.bin", holdout, observations=False):
            R, t, camera_id = pose(header)
            im = gray(args.photos / name)
            K, D = cams[camera_id].calibration(im.shape[1], im.shape[0])
            queries.append(dict(path=str((args.photos / name).resolve()), K=K.tolist(), distortion=D.tolist(),
                                expected=rows[name]["sector"], reference_center=(-R.T@t).tolist(),
                                reference_forward=R[2].tolist(), origin="retenida_del_catalogo"))
        write_json(out.parent / (out.name + "-consultas.json"), queries)
    print(json.dumps(report, ensure_ascii=False), flush=True)


def is_teologia_lateral(header, origin):
    R, t, _ = pose(header)
    # Exterior del costado con ventanas al pasillo de Ciencias Básicas y su esquina.
    normal = unit(np.array([-.839, .545]))
    offset = (-R.T @ t)[:2] - origin
    return (6 < offset @ normal < 30 and abs(offset @ [normal[1], -normal[0]]) < 19
            and R[2, :2] @ normal < -.27)


def reinforce(args):
    index = json.loads((args.map / "indice.json").read_text())
    teologia = next(s for s in index["sectors"] if s["id"] == "Teologia")
    with tempfile.TemporaryDirectory() as folder:
        variant = Path(folder) / "lateral"
        export(argparse.Namespace(model=args.model, photos=args.photos, catalog=args.catalog,
                                  onnx=args.map / "xfeat.onnx", alignment=args.map / "registro.json",
                                  output=variant, sectors=["Teologia"], points=12000, threads=args.threads,
                                  holdout_step=args.holdout_step, exclude_session=args.exclude_session),
               lateral_origin=np.asarray(teologia["center"][:2]))
        info = json.loads((variant / "indice.json").read_text())
        package = info["sectors"][0]
        report = json.loads((variant.parent / "lateral-exportacion.json").read_text())
        index["teologia_lateral"] = dict(count=package["count"], sha256=package["sha256"],
                                         references=report["references"])
        shutil.copytree(args.map, args.output)
        shutil.copy2(variant / "Teologia.bin", args.output / "TeologiaLateral.bin")
        with (args.output / "indice.json").open("w") as file:
            json.dump(index, file, separators=(",", ":"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def clock():
    return time.perf_counter() * 1000


def query_frame(image, K, crop=False, tone="original", *, include_bounds=False, zoom=1.):
    h, w = image.shape
    scale = zoom * (max if crop else min)(WIDTH / w, HEIGHT / h)
    sw, sh = round(w * scale), round(h * scale)
    x, y = int((WIDTH - sw) / 2), int((HEIGHT - sh) / 2)
    resized = cv2.resize(image, (sw, sh), interpolation=cv2.INTER_AREA)
    left, top = max(0, x), max(0, y)
    right, bottom = min(WIDTH, x + sw), min(HEIGHT, y + sh)
    resized = resized[top-y:bottom-y, left-x:right-x]
    if tone == "altas-luces":
        lut = np.rint(255 * (np.arange(256) / 255.) ** 1.35).astype("u1")
        resized = cv2.LUT(resized, lut)
    elif tone == "contraste":
        resized = cv2.createCLAHE(2., (8, 8)).apply(resized)
    resized = cv2.copyMakeBorder(resized, top, HEIGHT-bottom, left, WIDTH-right, cv2.BORDER_CONSTANT, value=114)
    K = K.copy()
    K[0] *= sw / w
    K[1] *= sh / h
    K[:2, 2] += [.5 * (sw / w - 1) + x, .5 * (sh / h - 1) + y]
    if include_bounds:
        return resized, K, (left, top, right-left, bottom-top)
    return resized, K


def descriptor_matches(neighbors, ratio, max_distance):
    unique = {}
    for pair in neighbors:
        if len(pair) < 2:
            continue
        m, n = pair
        if m.distance < ratio * n.distance and m.distance < max_distance:
            previous = unique.get(m.trainIdx)
            if previous is None or m.distance < previous.distance:
                unique[m.trainIdx] = m
    return list(unique.values())


def check_candidate(sector, center, xyz, xy, matches, K, method):
    world = xyz[[m.trainIdx for m in matches]]
    pixels = xy[[m.queryIdx for m in matches]]
    found = estimate_pose(world, pixels, K, threshold=3.0, min_inliers=24)
    if not found:
        return None
    used = found["indices"]
    area = cv2.contourArea(cv2.convexHull(pixels[used]))
    T = found["T_camera_map"]
    C = -T[:3, :3].T @ T[:3, 3]
    spread = np.max(np.ptp(world[used], axis=0))
    if area < WIDTH * HEIGHT * .025 or spread < 2.0 or np.linalg.norm(C - center) > 45:
        return None
    return dict(sector=sector, T=T, center=C, inliers=found["inliers"], coverage=area / (WIDTH * HEIGHT),
                pairs=len(matches), error=found["reprojection_median_px"], method=method)


class Localizer:
    def __init__(self, path, threads=2):
        self.path = path
        self.index = json.loads((path / "indice.json").read_text())
        self.sectors = {s["id"]: s for s in self.index["sectors"]}
        self.views = self.index["views"]
        self.signatures = unit(np.asarray([decode(v["signature"]) for v in self.views]))
        self.centers = np.asarray(self.index["centers"], "f4")
        model = path / "xfeat.onnx"
        if self.index["version"] != VERSION or sha(model) != self.index["onnx_sha256"]:
            raise ValueError("Versión de mapa o SHA-256 de XFeat incompatible.")
        self.extract = XFeat(model, threads)
        self.lateral = self.index.get("teologia_lateral")
        if self.lateral and sha(path / "TeologiaLateral.bin") != self.lateral["sha256"]:
            raise ValueError("El refuerzo de Teología no corresponde al índice.")

    def read_pack(self, filename, count):
        raw = np.fromfile(self.path / filename, dtype=[("xyz", "<f4", 3), ("desc", "i1", DIM)])
        if len(raw) != count:
            raise ValueError(f"Paquete incompleto: {filename}")
        return raw["xyz"], unit(raw["desc"].astype("f4"))

    def solve(self, image, K, D=None, gps=None, heading=None, recover=False, bounds=None):
        start = clock()
        xy, desc = self.extract(image, bounds) if bounds is not None else self.extract(image)
        h, w = image.shape
        K = K.copy()
        K[0] *= WIDTH / w
        K[1] *= HEIGHT / h
        # Queries provided in OpenCV pixel coordinates before resize.
        K[:2, 2] += [.5 * WIDTH / w - .5, .5 * HEIGHT / h - .5]
        if D is not None and np.any(D):
            xy = cv2.undistortPoints(xy.reshape(-1, 1, 2), K, D, P=K).reshape(-1, 2)
        extraction = clock()
        scores = self.signatures @ unit(vlad(desc, self.centers))
        ranked = {}
        for score, view in zip(scores, self.views):
            sector = view["sector"]
            if gps is not None:
                score -= .035 * min(1, np.linalg.norm(np.asarray(view["center"])[:2] - gps[:2]) / 60)
            if heading is not None:
                score += .02 * float(view["forward"] @ heading)
            ranked[sector] = max(score, ranked.get(sector, -1.))
        ranked = sorted(ranked, key=ranked.get, reverse=True)
        retrieval = clock()
        load_ms = match_ms = pose_ms = 0.
        poses = []
        expanded = []
        outcomes = []
        for sector in ranked:
            a = clock()
            s = self.sectors[sector]
            xyz, vectors = self.read_pack(sector + ".bin", s["count"])
            b = clock()
            pairs = MATCHER.knnMatch(desc, vectors, k=2) if len(vectors) >= 2 else []
            p = descriptor_matches(pairs, .83, .91)
            c = clock()
            found = check_candidate(sector, s["center"], xyz, xy, p, K, "general")
            if found:
                poses.append(found)
            elif recover and not poses:
                wider = descriptor_matches(pairs, .90, .99)
                if len(wider) > len(p):
                    alternative = check_candidate(sector, s["center"], xyz, xy, wider, K, "emparejamiento ampliado")
                    if alternative:
                        expanded.append(alternative)
            outcomes.append(dict(sector=sector, pairs=len(p), accepted=found is not None))
            d = clock()
            load_ms += b-a
            match_ms += c-b
            pose_ms += d-c
            # A strong second confirmation/negative check is reserved for ambiguous retrieval.
            if poses and poses[0]["inliers"] >= 48 and len(outcomes) >= 2:
                break
        if recover and not poses:
            if self.lateral and "Teologia" in ranked[:2]:
                a = clock()
                xyz, vectors = self.read_pack("TeologiaLateral.bin", self.lateral["count"])
                b = clock()
                pairs = MATCHER.knnMatch(desc, vectors, k=2)
                c = clock()
                for ratio, distance in ((.83, .91), (.90, .99)):
                    side = check_candidate("Teologia", self.sectors["Teologia"]["center"], xyz, xy,
                                           descriptor_matches(pairs, ratio, distance), K, "lateral de Teología")
                    if side:
                        expanded.append(side)
                        break
                load_ms += b-a
                match_ms += c-b
                pose_ms += clock()-c
            poses = expanded
        result = dict(candidate=ranked[0] if ranked else "", outcome=outcomes,
                      extract_ms=extraction-start, retrieval_ms=retrieval-extraction, load_ms=load_ms,
                      match_ms=match_ms, pose_ms=pose_ms, total_ms=clock()-start, confidence=0.,
                      reason="Soporte geométrico insuficiente", accepted=False)
        poses.sort(key=lambda p: p["inliers"], reverse=True)
        if not poses:
            return result
        best = poses[0]
        result.update(candidate=best["sector"], inliers=best["inliers"], pairs=best["pairs"],
                      confidence=min(1., best["inliers"]/60.) * best["inliers"]/best["pairs"],
                      coverage=best["coverage"], reprojection_px=best["error"], method=best["method"])
        for p in poses[1:]:
            relative = p["T"][:3, :3] @ best["T"][:3, :3].T
            if (p["inliers"] >= .72 * best["inliers"] and
                (np.linalg.norm(p["center"] - best["center"]) > 1.0 or Rotation.from_matrix(relative).magnitude() > .14)):
                result.update(reason="Poses candidatas incompatibles")
                return result
        T = best["T"]
        result.update(accepted=True, reason="", T_camera_map=T.tolist(), center=best["center"].tolist(),
                      forward=T[2, :3].tolist(), T_camera_map_row_major=T.ravel().tolist())
        return result


def query(args):
    localizer = Localizer(args.map, args.threads)
    queries = json.loads(args.queries.read_text())
    results = []
    for q in queries[:args.limit]:
        start = clock()
        path = Path(q["path"])
        if not path.is_absolute():
            path = args.queries.parent / path
        im = gray(path)
        K = np.array(q["K"], dtype=float)
        D = np.asarray(q.get("distortion", []), dtype=float)
        bounds = None
        if args.framing != "deformar":
            im, K, bounds = query_frame(im, K, crop=args.framing == "recorte", tone=args.tone, include_bounds=True)
        result = localizer.solve(im, K, D, gps=q.get("gps_enu"), heading=q.get("heading_enu"),
                                 recover=args.recover, bounds=bounds)
        result.update(path=q["path"], expected=q.get("expected", ""), origin=q.get("origin", "captura"),
                      permitted=q.get("permitted", []), intrinsics_source=q.get("intrinsics_source", "calibración facilitada"),
                      source="reproducida", end_to_end_ms=clock()-start)
        if result["accepted"] and "reference_center" in q:
            result["center_delta_m"] = float(np.linalg.norm(np.asarray(q["reference_center"])-result["center"]))
        results.append(result)
        print(f"{path.name}: {result['candidate']} · {result.get('inliers', 0)} · {result['total_ms']:.0f} ms · {result['reason']}", flush=True)
    write_json(args.output, dict(frames=results))


def capture_manifest(args):
    from PIL import Image, ImageOps
    labels = json.loads(args.labels.read_text()) if args.labels else {}
    catalog = set()
    if args.catalog:
        with args.catalog.open(newline="", encoding="utf-8-sig") as f:
            catalog = {row["sha256"] for row in csv.DictReader(f) if row.get("sha256")}
    queries, seen = [], set()
    for path in sorted(args.photos.glob("*")):
        if path.suffix.lower() not in {".jpg", ".jpeg"}:
            continue
        digest = sha(path)
        if digest in catalog:
            raise ValueError(f"La consulta {path.name} comparte hash con el catálogo.")
        if digest in seen:
            continue
        seen.add(digest)
        with Image.open(path) as photo:
            exif = photo.getexif().get_ifd(34665)
            value = exif.get(41989)
            mm = float(value or args.assume_focal_mm or 0.)
            if mm <= 0.:
                raise ValueError(f"Falta focal EXIF en {path.name}; facilita intrínsecos o --assume-focal-mm.")
            w, h = ImageOps.exif_transpose(photo).size
        focal = np.hypot(w, h) * mm / np.hypot(36, 24)
        view = labels.get(path.name, [])
        queries.append(dict(path=str(path.resolve()), sha256=digest, origin="captura_nueva_jpeg",
                            permitted=view, expected=view[0] if view else "",
                            intrinsics_source=f"{mm:g} mm equivalentes · {'EXIF' if value else 'supuesto'}",
                            K=[[focal, 0., (w-1)/2], [0., focal, (h-1)/2], [0., 0., 1.]]))
    if not queries:
        raise ValueError("No hay consultas JPEG.")
    write_json(args.output, queries)



def fixture(args):
    item = json.loads(args.queries.read_text())[args.index]
    path = args.queries.parent / item["path"]
    image = gray(path)
    K = np.asarray(item["K"], dtype=float)
    distortion = np.asarray(item.get("distortion", []), dtype=float)
    if np.any(distortion):
        image = cv2.undistort(image, K, distortion)
    h, w = image.shape
    sx, sy = WIDTH / w, HEIGHT / h
    intrinsics = np.array([K[0, 0]*sx, K[1, 1]*sy,
                           (K[0, 2]+.5)*sx-.5, (K[1, 2]+.5)*sy-.5], dtype="<f4")
    with args.output.open("wb") as out:
        out.write(intrinsics.tobytes())
        out.write(cv2.resize(image, (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA).tobytes())
    print(f"{args.index}: {item.get('expected', '—')} · {path.name}")



def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(required=True)
    e = sub.add_parser("exportar")
    for name in ("model", "photos", "catalog", "onnx", "alignment", "output"):
        e.add_argument(f"--{name}", required=True, type=Path)
    e.add_argument("--sectors", choices=SECTORS.values(), nargs="+", default=list(SECTORS.values()))
    e.add_argument("--points", default=15000, type=int)
    e.add_argument("--exclude-session", action="append", default=[])
    e.add_argument("--holdout-step", type=int, default=0)
    e.set_defaults(run=export)
    r = sub.add_parser("reforzar-teologia", help="Añade referencias del costado de Teología al mapa existente.")
    for name in ("map", "model", "photos", "catalog", "output"):
        r.add_argument(f"--{name}", required=True, type=Path)
    r.add_argument("--holdout-step", required=True, type=int,
                   help="Mismo paso de reserva utilizado al exportar el mapa base.")
    r.add_argument("--exclude-session", action="append", default=[])
    r.set_defaults(run=reinforce)
    q = sub.add_parser("localizar")
    for name in ("map", "queries", "output"):
        q.add_argument(f"--{name}", required=True, type=Path)
    q.add_argument("--limit", type=int, default=None)
    q.add_argument("--framing", choices=("deformar", "completo", "recorte"), default="deformar")
    q.add_argument("--tone", choices=("original", "altas-luces", "contraste"), default="original")
    q.add_argument("--recover", action="store_true", help="Usa las mismas recuperaciones geométricas que el APK.")
    q.set_defaults(run=query)
    f = sub.add_parser("consulta-android", help="Prepara la foto rectificada para el panel de prueba de Android.")
    f.add_argument("--queries", type=Path, required=True)
    f.add_argument("--index", type=int, required=True)
    f.add_argument("--output", type=Path, required=True)
    f.set_defaults(run=fixture)
    j = sub.add_parser("inventariar-jpeg", help="Prepara fotos nuevas con focal equivalente EXIF o supuesto explícito.")
    for name in ("photos", "output"):
        j.add_argument(f"--{name}", type=Path, required=True)
    j.add_argument("--labels", type=Path)
    j.add_argument("--catalog", type=Path)
    j.add_argument("--assume-focal-mm", type=float)
    j.set_defaults(run=capture_manifest)
    for command in (q, e, r, f, j):
        command.add_argument("--threads", type=int, default=2)
    args = p.parse_args()
    if args.run == query and args.framing == "deformar" and args.tone != "original":
        p.error("--tone requiere --framing completo o recorte")
    cv2.setNumThreads(args.threads)
    with no_network():
        args.run(args)


if __name__ == "__main__":
    main()
