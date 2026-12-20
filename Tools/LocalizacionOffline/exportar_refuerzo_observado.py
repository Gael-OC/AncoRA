"""Refuerza el índice Campus DEV con observaciones corroboradas, en el ENU SIFT ya existente."""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
from pathlib import Path
import shutil

import cv2
import numpy as np
from scipy.spatial import cKDTree

from campus_offline import DIM, HEIGHT, WIDTH, Localizer, encode, gray, query_frame, sha, unit, vlad, write_json
from colmap_campus import OBSERVATION, image_records, point_records
from comparar_nubes_campus import section_frames

PACK = np.dtype([("xyz", "<f4", 3), ("desc", "i1", DIM)])


def observations(model, reference_names):
    tracks = {}
    counts = Counter()
    for name, _, raw in image_records(model / "images.bin", reference_names):
        ids = np.frombuffer(raw, OBSERVATION)["id"]
        tracks[name] = np.unique(ids[ids >= 0])
        counts.update(map(int, tracks[name]))
    pts = {i: p for i,p,error in point_records(model / "points3D.bin", {i for i,n in counts.items() if n >= 2})
           if error <= 3.5 and np.isfinite(p).all()}
    return tracks, pts


def load_frames(path):
    result = []
    with path.open() as stream:
        for row in map(json.loads, stream):
            view = row["query"]
            if not row["accepted"] or row["reprojection_px"] > 1.8 or row["coverage"] < .035:
                continue
            if row["candidate"] not in view.get("permitted", ()):
                continue
            result.append(row)
    return result


def query_frame_data(row):
    raw = gray(Path(row["query"]["path"]))
    image = cv2.resize(raw, tuple(row["size"]), interpolation=cv2.INTER_AREA)
    K = np.array(row["K"])
    enhanced, intrinsics, bounds = query_frame(image, K, include_bounds=True)
    return enhanced, intrinsics, bounds, np.array(row["distortion"])


def sector_surface(points, sector, section, M, translation):
    campus = points @ M.T + translation
    close = np.zeros(len(campus), dtype=bool)
    for center, axes, half in section[sector]:
        coordinates = (campus-center) @ axes
        residual = np.abs(coordinates)-half
        # Conservative volume plus the recesses of the visible walls. Preserve all original context in the pack.
        close |= np.all(residual < .90, axis=1) & (np.max(residual[:, [0,2]], axis=1) > -1.25)
    return close


def assign(row, tracks, points, features, K, distortion, section, M, translation):
    ids = Counter(i for ref in row["references"] for i in tracks[ref] if i in points)
    exact = {t["id"]: t for t in row["tracks"]}
    wanted = [i for i,n in ids.items() if n >= 2]
    wanted.extend(i for i in exact if ids[i] < 2 and i in points)
    if not wanted or not len(features):
        return []
    xyz = np.array([points[i] for i in wanted])
    T = np.array(row["T_camera_map"])
    R, t = T[:3,:3], T[:3,3]
    projected = cv2.projectPoints(xyz, cv2.Rodrigues(R)[0], t, K, distortion)[0].reshape(-1,2)
    old = np.array(row["K"])
    scale = np.array([K[0,0]/old[0,0],K[1,1]/old[1,1]])
    offset = K[:2,2]-old[:2,2]*scale
    exact_mask = np.array([i in exact for i in wanted])
    projected[exact_mask] = np.array([exact[i]["xy"] for i in wanted if i in exact]).reshape(-1,2)*scale+offset
    radius, feature_i = cKDTree(features).query(projected)
    good = (radius <= np.where(exact_mask, 2.0, 1.65)) & (xyz @ R[2]+t[2] > 0)
    good &= sector_surface(xyz, row["candidate"], section, M, translation)
    result, used = [], set()
    for i in np.argsort(radius + .5*~exact_mask,kind="stable"):
        if good[i] and feature_i[i] not in used:
            used.add(feature_i[i])
            result.append((wanted[i], feature_i[i], bool(exact_mask[i])))
    return result


def consensus(samples):
    if len(samples) < 2:
        return None
    desc = np.array([s[2] for s in samples])
    similarity = desc @ desc.T
    best = int(np.argmax(np.sum(similarity >= .82, axis=1)))
    consistent = np.flatnonzero(similarity[best] >= .82)
    if len(consistent) < 2:
        return None
    # Require a spatial baseline between the two best evidence views, apart from descriptor agreement.
    if not any(np.linalg.norm(samples[i][0]-samples[j][0]) >= .65 or samples[i][1] @ samples[j][1] <= .996
               for i,j in combinations(consistent,2)):
        return None
    selected = [samples[i] for i in consistent]
    direct = sum(s[3] for s in selected)
    if direct == 0 and len(selected) < 3:
        return None
    return len(selected), direct, unit(desc[consistent].mean(axis=0))


def enrich(base, observed, points, limit):
    original = {tuple(v): i for i,v in enumerate(base["xyz"])}
    package = base.copy()
    novel = []
    updated = 0
    for id_, samples in observed.items():
        reliable = consensus(samples)
        if reliable is None:
            continue
        count, direct, descriptor = reliable
        xyz = np.asarray(points[id_], "<f4")
        previous = original.get(tuple(xyz))
        if previous is None:
            novel.append((count, direct, id_, xyz, descriptor))
        elif updated >= limit:
            continue
        else:
            old = unit(package["desc"][previous].astype("f4"))
            similarity = old @ descriptor
            if .69 <= similarity <= .995:
                package["desc"][previous] = np.rint(unit(old+descriptor)*127).astype("i1")
                updated += 1
    cells = defaultdict(list)
    for item in novel:
        cells[tuple(np.floor(item[3]/.45).astype(int))].append(item)
    accepted = []
    for _, entries in sorted(cells.items()):
        entries.sort(key=lambda r:(-r[1],-r[0],r[2]))
        accepted.append(entries[0])
    additions = sorted(accepted,key=lambda r:(-r[1],-r[0],r[2]))[:limit]
    extra = np.empty(len(additions),dtype=PACK)
    for i, (_,_,_,xyz,descriptor) in enumerate(additions):
        extra[i] = (xyz,np.rint(descriptor*127).astype("i1"))
    return np.concatenate([package,extra]),dict(landmarks=len(observed),updated=updated,
                                               eligible_novel=len(novel),added=len(extra))


def output_variant(base, target, views, packages):
    target.mkdir(parents=True,exist_ok=False)
    index = json.loads((base/"indice.json").read_text())
    index["views"].extend(views)
    for sector in index["sectors"]:
        id_ = sector["id"]
        out = target/(id_+".bin")
        if packages:
            packages[id_].tofile(out)
            sector.update(count=len(packages[id_]),sha256=sha(out))
        else:
            shutil.copy2(base/out.name,out)
    for file in ("registro.json","xfeat.onnx","TeologiaLateral.bin"):
        if (base/file).is_file():
            shutil.copy2(base/file,target/file)
    (target/"indice.json").write_text(json.dumps(index,separators=(",",":")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("map","model","registered","boxes","output"):
        parser.add_argument("--"+name,required=True,type=Path)
    parser.add_argument("--limit",type=int,default=1200)
    args = parser.parse_args()
    cv2.setNumThreads(2)
    rows = load_frames(args.registered)
    tracks, points = observations(args.model, {r for row in rows for r in row["references"]})
    engine = Localizer(args.map,2)
    reg = json.loads((args.map/"registro.json").read_text())
    M = np.array(reg["map_to_campus_rotation"]).reshape(3,3)
    offset = np.array(reg["map_to_campus_translation"])
    section = defaultdict(list)
    for name,center,axes,half in section_frames(json.loads(args.boxes.read_text())["cajas"]):
        section[name.rsplit("-",1)[0]].append((center,axes,half))
    candidates = defaultdict(lambda:defaultdict(list))
    views = []
    for row in rows:
        sector = row["candidate"]
        image,K,bounds,D = query_frame_data(row)
        xy,d = engine.extract(image,bounds)
        records = assign(row,tracks,points,xy,K,D,section,M,offset)
        center, forward = np.array(row["center"]), np.array(row["T_camera_map"])[2,:3]
        for id_,i,direct in records:
            candidates[sector][id_].append((center,forward,d[i],direct))
        if len(records) >= 18 and not any(v["sector"] == sector and np.linalg.norm(center-v["center"]) < .7 and
                forward @ v["forward"] > .995 for v in views):
            views.append(dict(sector=sector,center=center.tolist(),forward=forward.tolist(),
                              signature=encode(vlad(d,engine.centers))))
    packages, summary = {}, {}
    for sector in engine.sectors:
        raw = np.fromfile(args.map/(sector+".bin"),dtype=PACK)
        packages[sector], summary[sector] = enrich(raw,candidates[sector],points,args.limit)
        summary[sector]["added_views"] = sum(v["sector"]==sector for v in views)
    print(summary,flush=True)
    args.output.mkdir(parents=True,exist_ok=True)
    output_variant(args.map,args.output/"vistas",views,None)
    output_variant(args.map,args.output/"paquetes",[],packages)
    output_variant(args.map,args.output/"combinado",views,packages)
    write_json(args.output/"refuerzo.json",dict(frames=len(rows),by_sector=summary,
                                                source_map_sha256=sha(args.map/"indice.json")))


if __name__ == "__main__":
    main()
