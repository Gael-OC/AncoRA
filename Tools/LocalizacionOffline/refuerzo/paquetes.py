"""Build phone packs from every reference view, November and December.

Usage: paquetes.py observar MODEL.onnx OBS.pkl [--final]
       paquetes.py armar OBS.pkl MODEL.onnx OUT_DIR --variant nov|media|multi|actual [--extra N] [--points N]

observar: XFeat (GPU) on every reference view and the 3D points each descriptor belongs to.
armar:  nov    = same recipe as the app's packs, November only
        media  = one descriptor per point, averaged over November and December
        multi  = November packs plus a second December descriptor for points that changed
        actual = the packs the app ships, untouched, plus the December descriptors (same XFeat only)
--final also uses the held-out photos; only for the packs that go into the app after measuring.
"""
import argparse
import json
import pickle
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
from scipy.spatial import cKDTree

import comun as c
from comun import co
from colmap_campus import OBSERVATION, image_records, pose, walk_catalog


class Views:
    def __init__(self, items):
        self.items = items

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        cv2.setNumThreads(1)
        item = self.items[i]
        if item["source"] == "nov":
            image = cv2.imread(str(c.MVS / "images" / item["name"]), cv2.IMREAD_GRAYSCALE)
            K = item["K"]
        else:
            image, K = c.load_query(item)
        return item, co.query_frame(image, K, include_bounds=True)


def renderer():
    """Depth buffer of the dense cloud seen from a camera, to reject hidden points."""
    import torch
    points = torch.from_numpy(c.cloud()).cuda()

    def visible(R, t, K, candidates, scale=.25):
        R, t, K = (torch.from_numpy(np.asarray(v, "f4")).cuda() for v in (R, t, K))
        width, height = int(640 * scale), int(480 * scale)

        def project(xyz):
            cam = xyz @ R.T + t
            uv = cam @ K.T
            u = torch.floor((uv[:, 0] / uv[:, 2] + .5) * scale).long()
            v = torch.floor((uv[:, 1] / uv[:, 2] + .5) * scale).long()
            inside = (cam[:, 2] > .5) & (u >= 0) & (u < width) & (v >= 0) & (v < height)
            return inside, v * width + u, cam[:, 2]

        inside, index, z = project(points)
        buffer = torch.full((width * height,), float("inf"), device="cuda")
        buffer.scatter_reduce_(0, index[inside], z[inside], "amin")
        buffer = -torch.nn.functional.max_pool2d(-buffer.view(1, 1, height, width), 3, 1, 1).view(-1)
        inside, index, z = project(candidates)
        keep = inside.clone()
        keep[inside] = z[inside] <= buffer[index[inside]] * 1.03 + .2
        return keep.cpu().numpy()

    return visible


def observe(model, out, final, without=()):
    import torch
    from torch.utils.data import DataLoader
    from evaluar_gpu import Extractor

    extract = Extractor(model)
    points = c.model_points()
    catalog = walk_catalog(c.CATALOG, c.SECTORS)
    nov = [dict(v, source="nov", sector=catalog[v["name"]]["sector"]) for v in c.nov_views() if v["name"] in catalog]
    tracks = {}
    for name, header, raw in image_records(c.MODEL_NOV / "images.bin", {v["name"] for v in nov}):
        ids = np.frombuffer(raw, OBSERVATION)["id"]
        tracks[name] = (ids[ids >= 0], header)
    lateral_origin = np.asarray(next(s for s in json.loads((c.APP_MAP / "indice.json").read_text())["sectors"]
                                     if s["id"] == "Teologia")["center"][:2])

    records, views, samples = [], [], []

    def add(item, xy, desc, ids, xyz, R, t, K, radius, sector, lateral):
        uv = (xyz @ R.T + t) @ K.T
        uv = uv[:, :2] / uv[:, 2:]
        distance, nearest = cKDTree(xy).query(uv, distance_upper_bound=radius)
        used, found = set(), []
        for i in np.argsort(distance, kind="stable"):
            if not np.isfinite(distance[i]):
                break
            if nearest[i] not in used:
                used.add(nearest[i])
                found.append(i)
        records.append(dict(source=item["source"], group=item.get("group", "nov"), sector=sector, lateral=lateral,
                            ids=ids[found], desc=desc[nearest[found]].astype("f2")))
        return found

    def view_entry(sector, R, t, desc):
        views.append(dict(sector=sector, center=(-R.T @ t).tolist(), forward=R[2].tolist(), desc=desc.astype("f2"),
                          source="nov" if sector else "dec"))
        samples.append(desc[::24])

    loader = DataLoader(Views(nov), batch_size=None, num_workers=12, collate_fn=lambda x: x)
    for number, (item, (image, K, bounds)) in enumerate(loader, 1):
        xy, desc = extract(image, bounds)
        ids, header = tracks[item["name"]]
        ids = np.array([i for i in ids if int(i) in points])
        if len(ids) and len(xy):
            R, t = item["R"], item["t"]
            xyz = np.array([points[int(i)] for i in ids])
            front = (xyz @ R.T + t)[:, 2] > 0
            ids, xyz = ids[front], xyz[front]
            sector = item["sector"]
            lateral = sector == "Teologia" and c.co.is_teologia_lateral(header, lateral_origin)
            found = add(item, xy, desc, ids, xyz, R, t, K, 2.6, sector, lateral)
            if len(found) >= 16:
                views.append(dict(sector=sector, center=item["center"].tolist(), forward=R[2].tolist(),
                                  desc=desc.astype("f2"), source="nov"))
                samples.append(desc[::24])
        if number % 200 == 0:
            print("noviembre", number, "/", len(nov), flush=True)

    # December: every point seen at least twice in November, projected with occlusion from the dense cloud.
    count = defaultdict(int)
    where = defaultdict(set)
    for r in records:
        for i in r["ids"]:
            count[int(i)] += 1
            where[int(i)].add(r["sector"])
    candidates = np.array(sorted(i for i, n in count.items() if n >= 2))
    xyz_all = np.array([points[int(i)] for i in candidates])
    on_gpu = torch.from_numpy(xyz_all.astype("f4")).cuda()
    visible = renderer()
    dec = [dict(q, source="dec") for q in c.queries()
           if (final or q["split"] == "mapa") and q["group"] not in without]
    print(len(candidates), "puntos candidatos,", len(dec), "fotos de diciembre", flush=True)
    loader = DataLoader(Views(dec), batch_size=None, num_workers=12, collate_fn=lambda x: x)
    for number, (item, (image, K, bounds)) in enumerate(loader, 1):
        xy, desc = extract(image, bounds)
        if not len(xy):
            continue
        R, t = item["R"], item["t"]
        keep = visible(R, t, K, on_gpu)
        found = add(item, xy, desc, candidates[keep], xyz_all[keep], R, t, K, 3.0, None, False)
        per = defaultdict(int)
        for i in records[-1]["ids"]:
            for sector in where[int(i)]:
                per[sector] += 1
        for sector, n in per.items():
            if n >= 40:
                views.append(dict(sector=sector, center=item["center"].tolist(), forward=R[2].tolist(),
                                  desc=desc.astype("f2"), source="dec"))
        samples.append(desc[::24])
        if number % 100 == 0:
            print("diciembre", number, "/", len(dec), flush=True)
    xyz = {int(i): points[int(i)] for i in candidates}
    Path(out).write_bytes(pickle.dumps(dict(records=records, views=views, xyz=xyz,
                                            samples=np.concatenate(samples).astype("f4")), protocol=4))
    print("observaciones listas", flush=True)


def stable(samples):
    """Mean of the descriptors that agree with each other, as the original exporter does."""
    desc = np.asarray(samples, "f4")
    agreement = desc @ co.unit(desc.mean(axis=0))
    good = desc[agreement >= .72]
    return None if len(good) < 2 else co.unit(good.mean(axis=0))


def make_pack(rows):
    pack = np.empty(len(rows), c.PACK)
    pack["xyz"] = np.array([r[0] for r in rows], "f4")
    pack["desc"] = np.rint(np.array([r[1] for r in rows]) * 127).astype("i1")
    return pack


def build(obs_path, model, out, variant, extra, limit):
    data = pickle.loads(Path(obs_path).read_bytes())
    xyz = data["xyz"]
    index = json.loads((c.APP_MAP / "indice.json").read_text())
    keys = c.SECTORS + ["lateral"]
    nov = {k: defaultdict(list) for k in keys}
    membership = defaultdict(set)
    for r in data["records"]:
        if r["source"] != "nov":
            continue
        for key in [r["sector"]] + (["lateral"] if r["lateral"] else []):
            for i, d in zip(r["ids"], r["desc"]):
                nov[key][int(i)].append(d)
                membership[int(i)].add(key)
    dec = defaultdict(list)
    for r in data["records"]:
        if r["source"] == "dec":
            for i, d in zip(r["ids"], r["desc"]):
                dec[int(i)].append(d)

    packs = {}
    ids_all = np.array(sorted(xyz))
    tree = cKDTree(np.array([xyz[int(i)] for i in ids_all]))
    for key in keys:
        size = limit or (12000 if key == "lateral" else 15000)
        if variant == "media":
            merged = {i: s + dec.get(i, []) for i, s in nov[key].items()}
            chosen = co.pick_points(merged, xyz, size)
            packs[key] = make_pack([(row[3], row[4]) for row in chosen])
            continue
        if variant == "actual":
            name = "TeologiaLateral" if key == "lateral" else key
            base = np.fromfile(c.APP_MAP / f"{name}.bin", c.PACK)
            distance, nearest = tree.query(base["xyz"].astype("f8"), distance_upper_bound=.002)
            chosen_ids = ids_all[nearest[np.isfinite(distance)]]
            base_desc = co.unit(base["desc"][np.isfinite(distance)].astype("f4"), 1)
            print(key, "puntos de la app identificados:", len(chosen_ids), "de", len(base), flush=True)
        else:
            rows = co.pick_points(nov[key], xyz, size)
            base = make_pack([(row[3], row[4]) for row in rows])
            chosen_ids = [row[2] for row in rows]
            base_desc = [row[4] for row in rows]
        if variant == "nov":
            packs[key] = base
            continue
        more = []
        for i, old in zip(chosen_ids, base_desc):
            samples = dec.get(int(i), [])
            if len(samples) < 2:
                continue
            new = stable(samples)
            if new is not None and float(new @ old) < .93:
                more.append((len(samples), float(new @ old), int(i), new))
        more.sort(key=lambda m: (-m[0], m[1]))
        cap = min(extra, (15000 if key == "lateral" else 30000) - len(base))
        added = make_pack([(xyz[m[2]], m[3]) for m in more[:cap]]) if more[:cap] else np.empty(0, c.PACK)
        packs[key] = np.concatenate([base, added])
        print(key, "base", len(base), "agregados", len(added), "de", len(more), flush=True)

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    original = co.sha(Path(model)) == index["onnx_sha256"]
    if variant == "actual" and not original:
        raise ValueError("La variante 'actual' solo vale con el XFeat de la app.")
    if original:
        centers = np.asarray(index["centers"], "f4")
    else:
        cv2.setRNGSeed(20261225)
        _, _, centers = cv2.kmeans(data["samples"], 16, None,
                                   (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_MAX_ITER, 32, 1e-4), 1,
                                   cv2.KMEANS_PP_CENTERS)
    wanted = {"nov"} if variant == "nov" else {"nov", "dec"}
    if variant == "actual":
        wanted = {"dec"}
    views = list(index["views"]) if variant == "actual" else []
    for view in data["views"]:
        if view["source"] not in wanted or view["sector"] is None:
            continue
        # One view per place and direction: repeated burst photos add nothing to the ranking.
        center, forward = np.array(view["center"]), np.array(view["forward"])
        if any(v["sector"] == view["sector"] and np.linalg.norm(center - v["center"]) < .7 and
               forward @ v["forward"] > .99 for v in views):
            continue
        views.append(dict(sector=view["sector"], center=view["center"], forward=view["forward"],
                          signature=co.encode(co.vlad(view["desc"].astype("f4"), centers))))
    sectors = []
    for sector in c.SECTORS:
        pack = packs[sector]
        pack.tofile(out / f"{sector}.bin")
        sectors.append(dict(id=sector, count=len(pack), center=np.median(pack["xyz"], axis=0).tolist(),
                            sha256=co.sha(out / f"{sector}.bin")))
    packs["lateral"].tofile(out / "TeologiaLateral.bin")
    result = dict(index, onnx_sha256=co.sha(Path(model)), centers=np.asarray(centers).tolist(), sectors=sectors,
                  views=views, teologia_lateral=dict(count=len(packs["lateral"]),
                                                     sha256=co.sha(out / "TeologiaLateral.bin"),
                                                     references=index["teologia_lateral"]["references"]))
    (out / "indice.json").write_text(json.dumps(result, separators=(",", ":")))
    (out / "xfeat.onnx").write_bytes(Path(model).read_bytes())
    print(variant, "listo:", {s["id"]: s["count"] for s in sectors}, "lateral", len(packs["lateral"]),
          "vistas", len(views), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("observar", "armar"))
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--final", action="store_true")
    parser.add_argument("--sin", nargs="*", default=[], help="December groups left out, to measure an unseen day")
    parser.add_argument("--variant", default="multi", choices=("nov", "media", "multi", "actual"))
    parser.add_argument("--extra", type=int, default=8000)
    parser.add_argument("--points", type=int, default=0)
    a = parser.parse_args()
    if a.command == "observar":
        observe(Path(a.paths[0]), a.paths[1], a.final, a.sin)
    else:
        build(a.paths[0], a.paths[1], a.paths[2], a.variant, a.extra, a.points)
