"""Dibuja cajas y puntos de control con poses COLMAP o candidatas PnP."""
import argparse
from collections import defaultdict
import csv
from itertools import product
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageOps

from campus_offline import HEIGHT, WIDTH, gray
from colmap_campus import SECTORS, cameras, image_records, pose
from comparar_nubes_campus import section_frames
from evaluar_campus import prepare, prepare_zoom
from ensayar_encuadres import variants

EDGES = [(a, b) for a in range(8) for b in range(a+1, 8) if (a ^ b).bit_count() == 1]
COLOR = {"Teologia": "#ffe15a", "EIC": "#ff8b45", "CienciasBasicas": "#68e8ed", "X1": "#aaff80"}


def base_offsets(boxes):
    return {f'{box["id"]}-{i}': s["desnivelBaseX"] for box in boxes
            for i,s in enumerate(box.get("secciones", ()),1) if s.get("desnivelBaseX")}


def shaped_vertices(local, half, offset):
    if offset is None:
        return local
    adjusted = local.copy()
    across = (local[:,0]+half[0])/(2*half[0])
    towards_base = (half[1]-local[:,1])/(2*half[1])
    adjusted[:,1] += ((1-across)*offset[0]+across*offset[1])*towards_base
    return adjusted


def rgb(path, size=None):
    with Image.open(path) as raw:
        im = ImageOps.exif_transpose(raw).convert("RGB")
    if size:
        im.thumbnail(size)
    return im


def visible_edges(xyz, camera):
    segments = set()
    for bit in (1,2,4):
        for mask in (0,bit):
            indices = [i for i in range(8) if i & bit == mask]
            face = xyz[indices]
            middle = face.mean(axis=0)
            normal = np.cross(face[1]-face[0],face[2]-face[0])
            if normal @ (middle-xyz.mean(axis=0)) < 0:
                normal = -normal
            if normal @ (camera-middle) > 0:
                segments.update((a,b) for a,b in EDGES if a in indices and b in indices)
    return sorted(segments)


def lines(T, K, D, xyz, shape, front_only=False):
    camera = xyz @ T[:3, :3].T + T[:3, 3]
    visible, segments = 0, []
    drawn = visible_edges(xyz,-T[:3,:3].T @ T[:3,3]) if front_only else EDGES
    for a, b in drawn:
        p, q = camera[[a, b]].copy()
        if max(p[2], q[2]) <= .15:
            continue
        if p[2] < .15:
            p += (.15-p[2]) / (q[2]-p[2]) * (q-p)
        if q[2] < .15:
            q += (.15-q[2]) / (p[2]-q[2]) * (p-q)
        pixels = cv2.projectPoints(np.array([p, q]), np.zeros(3), np.zeros(3), K, D)[0].reshape(2, 2)
        points = np.clip(np.rint(pixels), -1000000, 1000000).astype(int)
        inside, start, end = cv2.clipLine((0, 0, *shape), tuple(points[0]), tuple(points[1]))
        if inside:
            segments.append((start, end))
            visible += 1
    return visible, segments


def draw(image, label, T, K, D, boxes, control=None, front_only=False):
    pen = ImageDraw.Draw(image)
    figure = {}
    for key, xyz in boxes.items():
        n, segments = lines(T, K, D, xyz, image.size, front_only=front_only)
        if n:
            building = key.rsplit("-", 1)[0]
            for start, end in segments:
                pen.line([start, end], width=5, fill="#17121b")
                pen.line([start, end], width=2, fill=COLOR[building])
        figure[key] = n
    if control:
        xy, text = control
        x, y = xy
        pen.ellipse((x-5, y-5, x+5, y+5), outline="white", width=2)
        pen.text((max(2, min(x+9, image.width-160)), max(22, y+4)), text, fill="white", stroke_width=2, stroke_fill="black")
    pen.rectangle((0, 0, image.width, 21), fill="#17121b")
    pen.text((5, 4), label, fill="white")
    return figure


def registered(args, boxes, out, axes, offset):
    refs = {}
    with args.catalog.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["edificio"] in SECTORS and row["clase"] in {"cerca", "intermedio", "lejos", "mano"}:
                refs[row["imagen"]] = row
    cams = cameras(args.model / "cameras.bin")
    controls = {}
    if args.controls:
        for control in json.loads(args.controls.read_text()):
            for obs in control["observaciones"]:
                controls[obs["imagen"]] = obs
    sectors = list(section_frames(json.loads(args.boxes.read_text())["cajas"]))
    groups = defaultdict(list)
    for name, header, _ in image_records(args.model / "images.bin", refs, observations=False):
        path = args.photos / name
        if not path.is_file():
            continue
        R, t, camid = pose(header)
        key = SECTORS[refs[name]["edificio"]]
        center = (-R.T @ t) @ axes.T + offset
        _, c, local_axes, _ = next(b for b in sectors if b[0].startswith(key+"-"))
        delta = (center-c) @ local_axes
        theta = np.arctan2(delta[2], delta[0])
        quadrant = int(np.floor((theta + np.pi/4) / (np.pi/2))) % 4
        T = np.eye(4)
        T[:3, :3], T[:3, 3] = R, t
        groups[key, quadrant].append((name, T, camid, float(np.linalg.norm(delta[[0, 2]]))))
    records, selected = [], set()
    for (sector, quadrant), rows in sorted(groups.items()):
        # Two ranges per principal direction, with manual controls always retained.
        rows.sort(key=lambda r: r[3])
        picks = [rows[int(q*(len(rows)-1))] for q in (.2, .75)] + [r for r in rows if r[0] in controls]
        for name, T, camid, distance in picks:
            if name in selected:
                continue
            selected.add(name)
            im = rgb(args.photos / name, (800, 600))
            K, D = cams[camid].calibration(*im.size)
            text = f"{sector} · COLMAP · sector {quadrant} · {distance:.0f} m al centro (mapa)"
            marker = None
            if name in controls:
                obs = controls[name]
                marker = (np.asarray(obs["px"]) * im.size / np.asarray(obs["tamano"]), "Parapeto marcado")
            edges = draw(im, text, T, K, D, {k:v for k,v in boxes.items() if k.startswith(sector+"-")}, marker)
            target = f"ref-{sector}-{quadrant}-{len(records):02}.jpg"
            im.save(out / target, quality=88)
            records.append(dict(file=target, reference=name, sector=sector, quadrant=quadrant,
                                camera=camid, distance_to_center_m=distance, projected_edges=edges))
    return records


def candidates(paths, boxes, out):
    records = []
    for path in paths:
        for line in path.read_text().splitlines():
            row = json.loads(line)
            q = row["query"]
            if "id" not in q and not q.get("permitted") and "attempt" not in q:
                continue
            if row.get("profile"):
                frames = dict(variants(q, gray(Path(q["path"])), optical=True))
                im, K, _ = frames[row["profile"]]
            else:
                im, K, _ = (prepare_zoom if row.get("fallback") else prepare)(q)
            image = Image.fromarray(im).convert("RGB")
            decision = f'{row["candidate"]} · {row["inliers"]} apoyos' if row["accepted"] else row["reason"]
            id_ = q.get("id") or (f'{q["group"][16:35]}-{q["attempt"]}' if "attempt" in q else Path(q["path"]).stem)
            profile = row.get("profile", "completo")
            file = f'{path.stem}-{id_}-{profile}.jpg'
            if row["accepted"]:
                edges = draw(image, f"{id_} · {decision} · K de consulta", np.asarray(row["T_camera_map"]), K,
                             None, {k:v for k,v in boxes.items() if k.startswith(row["candidate"]+"-")})
            else:
                ImageDraw.Draw(image).text((5, 5), f"{id_} · {decision}", fill="white", stroke_width=2, stroke_fill="black")
                edges = {}
            image.save(out / file, quality=85)
            records.append(dict(file=file, candidate=row["candidate"], accepted=row["accepted"],
                                projected_edges=edges, path=q["path"]))
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("boxes", "registration", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--catalog", type=Path)
    parser.add_argument("--photos", type=Path)
    parser.add_argument("--controls", type=Path)
    parser.add_argument("--results", type=Path, nargs="*", default=[])
    args = parser.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    reg = json.loads(args.registration.read_text())
    axes = np.array(reg["map_to_campus_rotation"]).reshape(3, 3)
    offset = np.array(reg["map_to_campus_translation"])
    signs = np.array(list(product([-1, 1], repeat=3)))
    preset = json.loads(args.boxes.read_text())["cajas"]
    base = base_offsets(preset)
    boxes = {key: (shaped_vertices(signs*half,half,base.get(key)) @ frame.T + center - offset) @ axes
             for key, center, frame, half in section_frames(preset)}
    refs = registered(args, boxes, out, axes, offset) if args.model else []
    queries = candidates(args.results, boxes, out)
    (out / "proyecciones.json").write_text(json.dumps(dict(registered=refs, queries=queries), indent=2, ensure_ascii=False))
    print(f"{len(refs)} referencias COLMAP y {len(queries)} consultas.")


if __name__ == "__main__":
    main()
