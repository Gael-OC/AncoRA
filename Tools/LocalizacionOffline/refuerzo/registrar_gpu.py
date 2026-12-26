"""Register new field photos and app recordings into the November SIFT model, on the GPU (runs on the server).

Usage: registrar_gpu.py --group d22 --photos DIR [--recording DIR ...]

Existing poses and points are never modified: image_registrator only adds cameras for new images.
The script can be run again for another batch; it continues from the last registered model.
"""
import argparse
import glob
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

HOME = Path.home()
PACKAGE = HOME / "ancora-mapa-campus-2026-11-13"
PREVIOUS = HOME / "ancora-refuerzo-2026-12-22"
WORK = HOME / "ancora-refuerzo-2026-12-25"
SFM = WORK / "sfm"
IMAGES = WORK / "imagenes"
COLMAP = PACKAGE / "entorno/mapa/bin/colmap"
LONG_SIDE = 3200
# Focal length over long side for the Xiaomi 15T main camera (calibrated in the November model).
FOCAL_15T = 0.6576


def colmap(step, *args):
    log = SFM / f"{step}.log"
    print("colmap", step, flush=True)
    with log.open("w") as out:
        subprocess.run([str(COLMAP), step, *map(str, args)], check=True, stdout=out, stderr=subprocess.STDOUT)


def prepare_photo(item):
    source, name = item
    with Image.open(source) as photo:
        exif = photo.getexif()
        model = str(exif.get(272, ""))
        f35 = exif.get_ifd(34665).get(41989)
        image = ImageOps.exif_transpose(photo).convert("RGB")
    original = image.size
    scale = min(1.0, LONG_SIDE / max(image.size))
    if scale < 1:
        image = image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)
    image.save(IMAGES / name, quality=95)
    return dict(name=name, w=image.width, h=image.height, model=model, f35=f35, source=str(source),
                original=list(original))


def photo_entries(group, folder):
    files = sorted(p for p in Path(folder).rglob("*") if p.suffix.lower() in (".jpg", ".jpeg"))
    items = [(p, f"{group}__{p.stem}.jpg") for p in files]
    with ProcessPoolExecutor(16) as pool:
        entries = list(pool.map(prepare_photo, items, chunksize=2))
    for entry in entries:
        entry["group"] = group
    return entries


def recording_entries(group, number, folder):
    """Frames the app actually analysed (640x480 gray), with the intrinsics the phone reported."""
    folder = Path(folder)
    calls = {}
    for line in (folder / "eventos.jsonl").read_text().splitlines():
        event = json.loads(line)
        if event.get("tipo") == "consulta" and event.get("intrinsecos"):
            calls[int(event["intento"])] = event
    entries = []
    for path in sorted(folder.glob("consultas/*.pgm")):
        attempt = int(path.stem)
        if attempt not in calls:
            continue
        name = f"{group}rec{number}__{path.stem}.jpg"
        Image.open(path).convert("RGB").save(IMAGES / name, quality=98)
        entries.append(dict(name=name, w=640, h=480, group=f"{group}rec", session=f"{group}rec{number}",
                            attempt=attempt, K=calls[attempt]["intrinsecos"], source=str(path)))
    return entries


def camera_params(q):
    w, h = q["w"], q["h"]
    if "K" in q:
        fx, fy, cx, cy = q["K"]
        return f"{(fx + fy) / 2},{cx + .5},{cy + .5},0"
    if q.get("f35") and "15T" not in q.get("model", ""):
        focal = np.hypot(w, h) * float(q["f35"]) / np.hypot(36, 24)
    else:
        focal = FOCAL_15T * max(w, h)
    return f"{focal},{w / 2},{h / 2},0"


def descriptors(names, root):
    """DINOv2 global descriptors on the GPU, same network the November mapping used."""
    import torch
    from torch.utils.data import DataLoader, Dataset
    sys.path.insert(0, str(PACKAGE / "codigo"))
    from ancora_mapa import retrieval

    mean = torch.tensor([0.485, 0.456, 0.406]).view(3, 1, 1)
    std = torch.tensor([0.229, 0.224, 0.225]).view(3, 1, 1)

    class Photos(Dataset):
        def __len__(self):
            return len(names)

        def __getitem__(self, i):
            a = retrieval._cargar_pequena(str(root / names[i]), 448)
            return (torch.from_numpy(a.copy()).permute(2, 0, 1).float() / 255 - mean) / std

    vit = retrieval.cargar_dino("cuda", str(PACKAGE / "entorno/pesos"))
    result = []
    loader = DataLoader(Photos(), batch_size=None, num_workers=8, prefetch_factor=4)
    for x in loader:
        with torch.inference_mode():
            result.append(retrieval.descriptor_global(vit, x[None].cuda())[0].float().cpu().numpy())
    return np.stack(result)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--group", required=True)
    parser.add_argument("--photos", type=Path)
    parser.add_argument("--recording", action="append", default=[])
    args = parser.parse_args()
    SFM.mkdir(parents=True, exist_ok=True)
    IMAGES.mkdir(exist_ok=True)
    state_file = SFM / "estado.json"
    if state_file.exists():
        state = json.loads(state_file.read_text())
    else:
        state = dict(queries=json.loads((PREVIOUS / "codigo/consultas.json").read_text()),
                     model=str(PREVIOUS / "sfm/registrado"), batches=[])
    database = SFM / "database.db"
    if not database.exists():
        shutil.copy2(PREVIOUS / "sfm/database.db", database)

    new = photo_entries(args.group, args.photos) if args.photos else []
    for number, folder in enumerate(args.recording, 1):
        new += recording_entries(args.group, number, folder)
    with sqlite3.connect(database) as db:
        known = {n for (n,) in db.execute("SELECT name FROM images")}
    new = [q for q in new if q["name"] not in known]
    print(len(new), "imágenes nuevas", flush=True)

    groups = {}
    for q in new:
        groups.setdefault((q["group"], q.get("session", ""), q["w"], q["h"], camera_params(q)), []).append(q["name"])
    for number, (key, names) in enumerate(sorted(groups.items(), key=str)):
        listing = SFM / f"lista-{args.group}-{number}.txt"
        listing.write_text("\n".join(names) + "\n")
        colmap("feature_extractor", "--database_path", database, "--image_path", IMAGES,
               "--image_list_path", listing, "--ImageReader.camera_model", "SIMPLE_RADIAL",
               "--ImageReader.single_camera", 1, "--ImageReader.camera_params", key[4],
               "--FeatureExtraction.use_gpu", 1, "--FeatureExtraction.max_image_size", LONG_SIDE,
               "--SiftExtraction.max_num_features", 12000)

    # Retrieval: November photos (stored descriptors) plus every earlier query already in the model.
    import h5py
    with h5py.File(PACKAGE / "resultados-a5000/trabajo/globales.h5") as h5:
        names = list(h5["nombres"].asstr()[()])
        base = np.array(h5["desc"], dtype="f4")
    with sqlite3.connect(database) as db:
        known = {n for (n,) in db.execute("SELECT name FROM images")}
    keep = [i for i, n in enumerate(names) if n in known and not n.startswith("dron1028/")]
    names, base = [names[i] for i in keep], base[keep]
    registered = json.loads((PREVIOUS / "sfm/poses.json").read_text())
    for batch in state["batches"]:
        registered.update(json.loads((SFM / f"poses-{batch}.json").read_text()))
    older = sorted(n for n, p in registered.items() if p["inliers"] >= 80)
    older_desc = descriptors(older, IMAGES)
    new_names = [q["name"] for q in new]
    new_desc = descriptors(new_names, IMAGES)
    lines = []
    for i, name in enumerate(new_names):
        for j in np.argsort(-(base @ new_desc[i]))[:40]:
            lines.append(f"{name} {names[j]}")
        for j in np.argsort(-(older_desc @ new_desc[i]))[:30]:
            lines.append(f"{name} {older[j]}")
        for other in new_names[i + 1:i + 9]:
            lines.append(f"{name} {other}")
    pairs = SFM / f"pares-{args.group}.txt"
    pairs.write_text("\n".join(lines) + "\n")
    print(len(lines), "pares", flush=True)
    colmap("matches_importer", "--database_path", database, "--match_list_path", pairs, "--match_type", "pairs",
           "--FeatureMatching.use_gpu", 1, "--FeatureMatching.guided_matching", 0)

    out = SFM / f"modelo-{args.group}"
    out.mkdir(exist_ok=True)
    colmap("image_registrator", "--database_path", database, "--input_path", state["model"], "--output_path", out,
           "--Mapper.num_threads", 16, "--Mapper.structure_less_registration_fallback", 0,
           "--Mapper.abs_pose_min_num_inliers", 40)

    sys.path.insert(0, str(PREVIOUS / "codigo"))
    from colmap_campus import cameras, image_records, pose
    wanted = set(new_names)
    cams = cameras(out / "cameras.bin")
    result = {}
    for name, header, raw in image_records(out / "images.bin", wanted):
        R, t, camera = pose(header)
        obs = np.frombuffer(raw, np.dtype([("xy", "<f8", 2), ("id", "<i8")]))
        c = cams[camera]
        result[name] = dict(R=R.tolist(), t=t.tolist(), center=(-R.T @ t).tolist(), model=c.model,
                            width=c.width, height=c.height, params=list(c.params),
                            inliers=int((obs["id"] >= 0).sum()))
    (SFM / f"poses-{args.group}.json").write_text(json.dumps(result))
    state["queries"] += new
    state["model"] = str(out)
    state["batches"].append(args.group)
    state_file.write_text(json.dumps(state))
    good = sum(p["inliers"] >= 80 for p in result.values())
    print(f"registradas {len(result)} de {len(wanted)}; con 80 o más puntos: {good}", flush=True)


if __name__ == "__main__":
    main()
