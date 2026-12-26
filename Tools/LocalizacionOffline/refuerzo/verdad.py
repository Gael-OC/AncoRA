"""Reference poses for the December photos and app frames from dense RoMa matches against November depth.

Usage: verdad.py --shard I/N     (run the N shards in parallel; --tag NAME keeps a later batch in its own files)
       verdad.py --merge         (join them and compare with the SIFT registration)

SIFT registration fails under low sun and invents a focal length for small app frames. Here every query is
matched densely to November photos, matched pixels are lifted to 3D with their depth, and PnP uses the
phone's own intrinsics for app frames (a focal prior plus one distortion term for photos).
"""
import argparse
import json
import sys
import time

import cv2
import numpy as np
from scipy.optimize import least_squares

import comun as c

NEIGHBOURS = 8
NEAR = 4


def registered():
    state = json.loads((c.SFM / "estado.json").read_text())
    poses = json.loads((c.PREVIOUS / "sfm/poses.json").read_text())
    for batch in state["batches"]:
        poses.update(json.loads((c.SFM / f"poses-{batch}.json").read_text()))
    return state["queries"], poses


def needs_check(q, poses):
    """App frames, the low-sun day and every weak SIFT pose; strong photo poses are kept as they are."""
    p = poses.get(q["name"])
    return q["group"] in c.APP_FRAMES + c.NEW or q["group"] == "d22" or not p or p["inliers"] < 300


def done():
    result = {}
    for path in sorted(c.WORK.glob("verdad-[0-9]*.json")):
        result.update(json.loads(path.read_text()))
    return result


def focal_priors(queries, poses):
    groups = {}
    for q in queries:
        p = poses.get(q["name"])
        if p and p["inliers"] >= 200 and "K" not in q:
            groups.setdefault((q["group"], max(q["w"], q["h"])), []).append(p["params"][0])
    return {k: float(np.median(v)) for k, v in groups.items()}


def retrieval(queries, views, shard):
    """Most similar November photos (DINOv2), plus the closest ones by the rough SIFT pose when there is one."""
    import torch
    sys.path.insert(0, str(c.PACKAGE / "codigo"))
    from ancora_mapa import retrieval as net
    import h5py
    with h5py.File(c.PACKAGE / "resultados-a5000/trabajo/globales.h5") as h5:
        names = list(h5["nombres"].asstr()[()])
        base = np.array(h5["desc"], dtype="f4")
    rows = {n: i for i, n in enumerate(names)}
    keep = [v["name"] for v in views if not v["name"].startswith("dron") and v["name"] in rows]
    base = base[[rows[n] for n in keep]]
    vit = net.cargar_dino("cuda", str(c.PACKAGE / "entorno/pesos"))
    mean = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
    std = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)
    result = {}
    for q in queries:
        a = net._cargar_pequena(str(c.IMAGES / q["name"]), 448)
        x = (torch.from_numpy(a.copy()).permute(2, 0, 1)[None].float() / 255 - mean) / std
        with torch.inference_mode():
            d = net.descriptor_global(vit, x.cuda())[0].float().cpu().numpy()
        result[q["name"]] = [keep[i] for i in np.argsort(-(base @ d))[:NEIGHBOURS]]
    del vit
    torch.cuda.empty_cache()
    return result


def load_roma():
    import torch
    from romatch import roma_outdoor
    sys.path.insert(0, str(c.PACKAGE / "codigo"))
    from ancora_mapa import pesos
    folder = str(c.PACKAGE / "entorno/pesos")
    device = torch.device("cuda")
    return roma_outdoor(device, weights=pesos.cargar_estado("roma_outdoor.pth", folder),
                        dinov2_weights=pesos.cargar_estado("dinov2_vitl14_pretrain.pth", folder),
                        coarse_res=560, upsample_res=864, amp_dtype=torch.float16, use_custom_corr=False)


def project(x, xyz, cx, cy, fixed_f):
    rvec, t = x[:3], x[3:6]
    f, k = (fixed_f, 0.0) if fixed_f else (x[6], x[7])
    cam = xyz @ cv2.Rodrigues(rvec)[0].T + t
    uv = cam[:, :2] / cam[:, 2:]
    uv = uv * (1 + k * (uv ** 2).sum(1, keepdims=True))
    return uv * f + [cx, cy], cam[:, 2]


def solve(xyz, xy, f0, cx, cy, fixed, long_side):
    threshold = max(2.5, long_side * .0035)
    K = np.array([[f0, 0, cx], [0, f0, cy], [0, 0, 1.]])
    ok, rvec, tvec, inliers = cv2.solvePnPRansac(xyz, xy, K, None, iterationsCount=4000,
                                                 reprojectionError=threshold * (1 if fixed else 2.5),
                                                 confidence=.9999, flags=cv2.SOLVEPNP_EPNP)
    if not ok or inliers is None or len(inliers) < 30:
        return None
    x = np.r_[rvec.ravel(), tvec.ravel()] if fixed else np.r_[rvec.ravel(), tvec.ravel(), f0, 0.]
    keep = inliers.ravel()
    fixed_f = f0 if fixed else None
    rng = np.random.default_rng(1)
    for _ in range(3):
        sample = keep if len(keep) <= 2500 else rng.choice(keep, 2500, replace=False)

        def residual(x):
            uv, z = project(x, xyz[sample], cx, cy, fixed_f)
            r = ((uv - xy[sample]) / threshold).ravel()
            if fixed:
                return r
            # Weak priors: facades are nearly planar, where focal length and depth trade off.
            weight = np.sqrt(len(sample)) / 4
            return np.r_[r, weight * (x[6] - f0) / (.03 * f0), weight * x[7] / .05]

        x = least_squares(residual, x, loss="soft_l1", x_scale="jac", max_nfev=60).x
        uv, z = project(x, xyz, cx, cy, fixed_f)
        keep = np.flatnonzero((np.linalg.norm(uv - xy, axis=1) < threshold) & (z > 0))
        if len(keep) < 30:
            return None
    f, k = (f0, 0.) if fixed else (x[6], x[7])
    return dict(R=cv2.Rodrigues(x[:3])[0], t=x[3:6], f=float(f), k=float(k), keep=keep)


def run(shard, total, tag):
    import torch
    from PIL import Image
    cv2.setNumThreads(4)
    torch.set_num_threads(4)
    queries, poses = registered()
    priors = focal_priors(queries, poses)
    views = c.nov_views()
    by_name = {v["name"]: v for v in views}
    ground = [v for v in views if not v["name"].startswith("dron")]
    centers = np.array([v["center"] for v in ground])
    forwards = np.array([v["R"][2] for v in ground])
    finished = done()
    mine = [q for q in queries if needs_check(q, poses) and q["name"] not in finished][shard::total]
    print(len(mine), "por revisar en esta tanda", flush=True)
    similar = retrieval(mine, views, shard)
    matcher = load_roma()
    part = c.WORK / f"verdad-{shard}{tag}.json"
    depths, pictures, result = {}, {}, {}
    started = time.time()
    for number, q in enumerate(mine, 1):
        name = q["name"]
        refs = list(similar[name])
        p = poses.get(name)
        if p and p["inliers"] >= 60:
            R = np.array(p["R"])
            distance = np.linalg.norm(centers - np.array(p["center"]), axis=1)
            distance[forwards @ R[2] < np.cos(np.radians(35))] = 1e9
            refs += [ground[i]["name"] for i in np.argsort(distance)[:NEAR] if distance[i] < 15]
        # The photos near the rough pose first: they usually settle it on their own.
        refs = list(dict.fromkeys(refs[NEIGHBOURS:] + refs[:NEIGHBOURS]))
        image = Image.open(c.IMAGES / name).convert("RGB")
        width, height = image.size
        fixed = "K" in q
        if fixed:
            fx, fy, cx, cy = q["K"]
            f0 = (fx + fy) / 2
        else:
            f0 = priors.get((q["group"], max(width, height))) or .6576 * max(width, height)
            cx, cy = (width - 1) / 2, (height - 1) / 2
        xyz, xy, owner = [], [], []
        found, points, pixels, owners = None, None, None, None
        for index, ref in enumerate(refs):
            v = by_name[ref]
            if ref not in depths:
                depths[ref] = c.read_depth(ref)
                pictures[ref] = Image.open(c.MVS / "images" / ref).convert("RGB")
            with torch.inference_mode():
                warp, certainty = matcher.match(image, pictures[ref], device=torch.device("cuda"))
                matches, confidence = matcher.sample(warp, certainty, num=4000)
                a, b = matcher.to_pixel_coordinates(matches, height, width, v["height"], v["width"])
            sure = confidence.cpu().numpy() > .3
            a = a.float().cpu().numpy()[sure] - .5
            b = b.float().cpu().numpy()[sure] - .5
            depth = depths[ref]
            u = np.clip(np.rint(b[:, 0]).astype(int), 0, depth.shape[1] - 1)
            w = np.clip(np.rint(b[:, 1]).astype(int), 0, depth.shape[0] - 1)
            z = depth[w, u]
            ok = z > 0
            a, b, z = a[ok], b[ok], z[ok]
            K = v["K"]
            cam = np.column_stack([(b[:, 0] - K[0, 2]) / K[0, 0] * z, (b[:, 1] - K[1, 2]) / K[1, 1] * z, z])
            xyz.append((cam - v["t"]) @ v["R"])
            xy.append(a)
            owner.append(np.full(len(a), index))
            if index % 4 != 3 and index != len(refs) - 1:
                continue
            points, pixels, owners = np.concatenate(xyz), np.concatenate(xy).astype("f8"), np.concatenate(owner)
            found = solve(points, pixels, f0, cx, cy, fixed, max(width, height)) if len(points) >= 30 else None
            if found:
                per = np.bincount(owners[found["keep"]], minlength=len(refs))
                enough = 3 * (150 if max(width, height) <= 640 else 400)
                if len(found["keep"]) >= enough and len(found["keep"]) >= .15 * len(points) and (per >= 100).sum() >= 2:
                    break
        if found:
            per = np.bincount(owners[found["keep"]], minlength=len(refs))
            R, t = found["R"], found["t"]
            result[name] = dict(R=R.tolist(), t=t.tolist(), center=(-R.T @ t).tolist(), f=found["f"], k=found["k"],
                                cx=float(cx), cy=float(cy), inliers=int(len(found["keep"])),
                                ratio=float(len(found["keep"]) / len(points)), refs=int((per >= 100).sum()))
        if number % 25 == 0:
            part.write_text(json.dumps(result))
            print(f"{number}/{len(mine)} {(time.time() - started) / number:.2f} s por imagen", flush=True)
            if len(depths) > 1200:
                depths.clear()
                pictures.clear()
    part.write_text(json.dumps(result))
    print("fin", len(result), "de", len(mine), flush=True)


def trusted(v, width):
    return v["inliers"] >= (150 if width <= 640 else 400) and v["ratio"] >= .08 and v["refs"] >= 2


def merge():
    queries, poses = registered()
    result = done()
    difference, counts = {}, {}
    for q in queries:
        v = result.get(q["name"])
        if not needs_check(q, poses):
            p = poses[q["name"]]
            f, cx, cy, k = p["params"]
            result[q["name"]] = dict(R=p["R"], t=p["t"], center=p["center"], f=f, k=k, cx=cx - .5, cy=cy - .5,
                                     inliers=p["inliers"], trusted=True, source="sift")
            n = counts.setdefault(q["group"], [0, 0, 0])
            counts[q["group"]] = [n[0] + 1, n[1] + 1, n[2] + 1]
            continue
        n = counts.setdefault(q["group"], [0, 0, 0])
        n[0] += 1
        p = poses.get(q["name"])
        n[1] += bool(p and p["inliers"] >= 80)
        if not v:
            continue
        v["trusted"] = trusted(v, max(q["w"], q["h"]))
        n[2] += v["trusted"]
        if v["trusted"] and p and p["inliers"] >= 300:
            difference.setdefault(q["group"], []).append(
                float(np.linalg.norm(np.array(v["center"]) - np.array(p["center"]))))
    (c.WORK / "verdad.json").write_text(json.dumps(result))
    print("grupo: total, con pose SIFT, con pose RoMa")
    for group, n in sorted(counts.items()):
        d = difference.get(group)
        extra = f" | diferencia con SIFT fuerte: mediana {np.median(d):.2f} m, p90 {np.percentile(d, 90):.2f} m" if d else ""
        print(f"  {group:8s} {n[0]:4d} {n[1]:4d} {n[2]:4d}{extra}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--shard", default="0/1")
    parser.add_argument("--merge", action="store_true")
    parser.add_argument("--tag", default="b")
    options = parser.parse_args()
    if options.merge:
        merge()
    else:
        run(*map(int, options.shard.split("/")), options.tag)
