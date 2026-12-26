"""Compare local features and matchers on the held-out photos, with the same reference photos for all.

Usage: alternativas.py METHOD OUT.pkl [--refs nov|todas] [--retrieval vlad|dino] [--limit N]

METHOD: xfeat-nn, xfeat-lighterglue, aliked-lightglue or disk-lightglue (one per process).
Unlike the app's flat packs, the query is matched against the few most similar reference photos; their
keypoints get 3D positions from depth, and a single PnP uses every correspondence.
"""
import argparse
import json
import pickle
import sys
import time
from multiprocessing import Pool
from types import SimpleNamespace

import cv2
import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset

import comun as c
import evaluar_gpu as ev
from colmap_campus import walk_catalog
from comun import co

sys.path.insert(0, str(c.PACKAGE / "codigo"))
sys.path.insert(0, str(c.WORK / "XFeat"))

TOP_VIEWS = 6
MAX_KEYPOINTS = 2048
WEIGHTS = str(c.PACKAGE / "entorno/pesos")
DEVICE = torch.device("cuda")


class Framed(Dataset):
    """Photos framed to 640x480 as the app does; November ones also bring their depth map."""

    def __init__(self, items, framings):
        self.items, self.framings = items, framings

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        cv2.setNumThreads(1)
        item = self.items[i]
        if item["source"] == "nov":
            image = cv2.imread(str(c.MVS / "images" / item["name"]), cv2.IMREAD_GRAYSCALE)
            K, depth = item["K"], c.read_depth(item["name"]).copy()
        else:
            image, K = c.load_query(item)
            depth = None
        frames = {key: co.query_frame(image, K, include_bounds=True, **options)
                  for key, options in self.framings.items()}
        return i, K, depth, frames


def loader(items, framings):
    return DataLoader(Framed(items, framings), batch_size=None, num_workers=12, collate_fn=lambda x: x)


class Features:
    def __init__(self, kind):
        self.kind = kind
        self.xfeat = ev.Extractor(c.APP_MAP / "xfeat.onnx")
        if kind != "xfeat":
            from ancora_mapa import extraer
            config = dict(extraer.DEFECTOS[kind], max_keypoints=MAX_KEYPOINTS)
            if kind == "aliked":
                config["detection_threshold"] = .02
            self.net = extraer.Extractor(kind, DEVICE, config, WEIGHTS)

    def __call__(self, image, bounds):
        """-> keypoints, descriptors, and the XFeat descriptors used for retrieval."""
        xy, desc = self.xfeat(image, bounds)
        if self.kind == "xfeat":
            return xy, desc, desc
        points, descriptors, _ = self.net(np.repeat(image[..., None], 3, axis=2))
        left, top, right, bottom = co.camera_pixels(bounds)
        inside = ((points[:, 0] >= left) & (points[:, 0] < right) &
                  (points[:, 1] >= top) & (points[:, 1] < bottom))
        return points[inside].astype("f4"), descriptors[inside].astype("f4"), desc


class Global:
    """Retrieval signature of a frame: the app's VLAD, or DINOv2."""

    def __init__(self, kind):
        self.kind = kind
        if kind == "vlad":
            index = json.loads((c.APP_MAP / "indice.json").read_text())
            self.centers = np.asarray(index["centers"], "f4")
        else:
            from ancora_mapa import retrieval
            self.net = retrieval
            self.vit = retrieval.cargar_dino("cuda", WEIGHTS)
            self.mean = torch.tensor([0.485, 0.456, 0.406], device=DEVICE).view(1, 3, 1, 1)
            self.std = torch.tensor([0.229, 0.224, 0.225], device=DEVICE).view(1, 3, 1, 1)

    def __call__(self, image, xfeat_desc):
        if self.kind == "vlad":
            return co.vlad(xfeat_desc, self.centers)
        small = cv2.resize(image, (448, 336), interpolation=cv2.INTER_AREA)
        x = torch.from_numpy(small).to(DEVICE).float()[None, None].expand(1, 3, -1, -1) / 255
        with torch.inference_mode():
            return self.net.descriptor_global(self.vit, (x - self.mean) / self.std)[0].float().cpu().numpy()


def matcher(method):
    kind = method.split("-")[1]
    size = torch.tensor([[640., 480.]], device=DEVICE)
    if kind == "nn":
        def match(a, b):
            similarity = a[1] @ b[1].T
            value, index = similarity.topk(2, dim=1)
            mutual = similarity.argmax(dim=0)[index[:, 0]] == torch.arange(len(a[1]), device=DEVICE)
            distance = torch.sqrt(torch.clamp(2 - 2 * value, min=0))
            query = torch.nonzero(mutual & (distance[:, 0] < .9 * distance[:, 1])).flatten()
            return query, index[query, 0], value[query, 0]
        return match
    if kind == "lighterglue":
        from modules.lighterglue import LighterGlue
        net = LighterGlue(str(c.WORK / "XFeat/weights/xfeat-lighterglue.pt")).eval().net
        net.conf.filter_threshold = .1
    else:
        from ancora_mapa import emparejar
        net = emparejar.cargar_lightglue(method.split("-")[0], DEVICE, emparejar.DEFECTOS, WEIGHTS)

    def match(a, b):
        data = {f"image{i}": {"keypoints": s[0][None], "descriptors": s[1][None], "image_size": size}
                for i, s in enumerate((a, b))}
        with torch.inference_mode():
            out = net(data)
        pairs = out["matches"][0]
        return pairs[:, 0], pairs[:, 1], out["scores"][0].float()

    return match


def renderer():
    """Depth of the dense cloud seen by a 640x480 frame, at half size."""
    points = torch.from_numpy(c.cloud()).to(DEVICE)

    def render(R, t, K):
        R, t, K = (torch.from_numpy(np.asarray(v, "f4")).to(DEVICE) for v in (R, t, K))
        cam = points @ R.T + t
        cam = cam[cam[:, 2] > .5]
        uv = cam @ K.T
        u = torch.floor((uv[:, 0] / uv[:, 2] + .5) / 2).long()
        v = torch.floor((uv[:, 1] / uv[:, 2] + .5) / 2).long()
        inside = (u >= 0) & (u < 320) & (v >= 0) & (v < 240)
        buffer = torch.full((320 * 240,), 1e9, device=DEVICE)
        buffer.scatter_reduce_(0, v[inside] * 320 + u[inside], cam[inside, 2], "amin")
        buffer = -torch.nn.functional.max_pool2d(-buffer.view(1, 1, 240, 320), 3, 1, 1)[0, 0]
        return torch.where(buffer > 500, torch.zeros_like(buffer), buffer).cpu().numpy()

    return render


def build_references(items, features, signature):
    render = renderer()
    views = []
    for number, (i, K, depth, frames) in enumerate(loader(items, {"completo": {}}), 1):
        item = items[i]
        image, Kf, bounds = frames["completo"]
        xy, desc, xfeat_desc = features(image, bounds)
        if len(xy) < 30:
            continue
        rays = np.column_stack([xy, np.ones(len(xy))]) @ np.linalg.inv(Kf).T
        if depth is None:
            shallow = render(item["R"], item["t"], Kf)
            u = np.clip(((xy[:, 0] + .5) // 2).astype(int), 0, 319)
            v = np.clip(((xy[:, 1] + .5) // 2).astype(int), 0, 239)
            z = shallow[v, u]
        else:
            source = rays @ K.T
            u = np.clip(np.rint(source[:, 0]).astype(int), 0, depth.shape[1] - 1)
            v = np.clip(np.rint(source[:, 1]).astype(int), 0, depth.shape[0] - 1)
            z = depth[v, u]
        keep = z > 0
        if keep.sum() < 30:
            continue
        world = (rays[keep] * z[keep, None] - item["t"]) @ item["R"]
        views.append(dict(xy=xy[keep], desc=desc[keep].astype("f2"), xyz=world.astype("f4"),
                          center=np.asarray(item["center"]), forward=item["R"][2],
                          signature=signature(image, xfeat_desc)))
        if number % 500 == 0:
            print("referencias", number, "/", len(items), flush=True)
    return views


def best_views(scores, views):
    chosen = []
    for i in np.argsort(-scores):
        v = views[i]
        # Burst photos of one spot add nothing.
        if not any(np.linalg.norm(v["center"] - views[j]["center"]) < 1 and v["forward"] @ views[j]["forward"] > .98
                   for j in chosen):
            chosen.append(i)
        if len(chosen) == TOP_VIEWS:
            break
    return chosen


def correspond(queries, views, features, signature, match):
    signatures = co.unit(np.stack([v["signature"] for v in views]))
    jobs = []
    matching = 0.0
    for number, (i, _, _, frames) in enumerate(loader(queries, ev.FRAMINGS), 1):
        for key, (image, Kf, bounds) in frames.items():
            xy, desc, xfeat_desc = features(image, bounds)
            if len(xy) < 24:
                jobs.append((i, key, np.empty((0, 2), "f4"), np.empty((0, 3), "f4"), Kf))
                continue
            chosen = best_views(signatures @ co.unit(signature(image, xfeat_desc)), views)
            a = (torch.from_numpy(np.ascontiguousarray(xy)).to(DEVICE),
                 torch.from_numpy(np.ascontiguousarray(desc)).to(DEVICE))
            score = np.full(len(xy), -1.0)
            world = np.zeros((len(xy), 3), "f4")
            started = time.time()
            for j in chosen:
                v = views[j]
                b = (torch.from_numpy(v["xy"]).to(DEVICE), torch.from_numpy(v["desc"]).to(DEVICE).float())
                q, r, s = match(a, b)
                q, r, s = q.cpu().numpy(), r.cpu().numpy(), s.cpu().numpy()
                better = s > score[q]
                score[q[better]] = s[better]
                world[q[better]] = v["xyz"][r[better]]
            matching += time.time() - started
            found = score >= 0
            jobs.append((i, key, xy[found], world[found], Kf))
        if number % 100 == 0:
            print("consultas", number, "/", len(queries), flush=True)
    print(f"emparejado: {1000 * matching / max(1, len(jobs)):.0f} ms por encuadre en esta GPU", flush=True)
    return jobs


def solve(job):
    i, key, pixels, world, K = job
    cv2.setRNGSeed(20261225)
    if len(pixels) < 24:
        return i, key, None
    matches = [SimpleNamespace(queryIdx=n, trainIdx=n) for n in range(len(pixels))]
    found = co.check_candidate("vista", np.median(world, axis=0), world, pixels, matches, K, "vista")
    return i, key, None if not found else dict(T=found["T"], inliers=found["inliers"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("method", choices=("xfeat-nn", "xfeat-lighterglue", "aliked-lightglue", "disk-lightglue"))
    parser.add_argument("out")
    parser.add_argument("--refs", default="todas", choices=("nov", "todas"))
    parser.add_argument("--retrieval", default="vlad", choices=("vlad", "dino"))
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    catalog = walk_catalog(c.CATALOG, c.SECTORS)
    everything = c.queries()
    items = [dict(v, source="nov") for v in c.nov_views() if v["name"] in catalog]
    if args.refs == "todas":
        items += [dict(q, source="dec") for q in everything if q["split"] == "mapa"]
    queries = [dict(q, source="dec") for q in everything if q["split"] == "prueba"]
    if args.limit:
        items, queries = items[::max(1, len(items) // (args.limit * 10))], queries[:args.limit]

    features = Features(args.method.split("-")[0])
    signature = Global(args.retrieval)
    match = matcher(args.method)
    views = build_references(items, features, signature)
    print(len(views), "referencias listas", flush=True)
    jobs = correspond(queries, views, features, signature, match)

    with Pool(16, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
        solved = pool.map(solve, jobs, chunksize=4)
    corners, map_up = ev.boxes()
    estimates = {}
    for i, key, estimate in solved:
        estimates.setdefault(i, {})[key] = estimate
    result = []
    for i, q in enumerate(queries):
        building = ev.looking_at(q, corners)
        errors = {k: None if e is None else ev.error_of(e, q, corners, map_up, building)
                  for k, e in estimates[i].items()}
        result.append(dict(name=q["name"], group=q["group"], building=building, errors=errors,
                           inliers={k: 0 if e is None else e["inliers"] for k, e in estimates[i].items()}))
    with open(args.out, "wb") as target:
        pickle.dump(result, target)
    ev.report([args.out])


if __name__ == "__main__":
    main()
