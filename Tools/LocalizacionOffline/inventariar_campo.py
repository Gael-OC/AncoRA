"""Inventario local, deduplicación y hojas de contacto previas a la evaluación."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
import subprocess

from PIL import Image, ImageDraw, ImageOps
import numpy as np

from campus_offline import sha, write_json

PHOTOS = {".jpg", ".jpeg", ".png"}


def fingerprint(image):
    gray = np.asarray(image.convert("L").resize((9, 8), Image.Resampling.LANCZOS))
    return int.from_bytes(np.packbits(gray[:, 1:] > gray[:, :-1]).tobytes(), "big")


def photo(path):
    with Image.open(path) as raw:
        exif = raw.getexif()
        camera = exif.get_ifd(34665)
        image = ImageOps.exif_transpose(raw)
        thumb = np.asarray(image.convert("L").resize((160, 120)), dtype="u1")
        mm = camera.get(41989)
        time = camera.get(36867) or exif.get(306)
        if not time:
            match = re.search(r"(20\d{6})[_-](\d{6})", path.stem)
            time = " ".join(match.groups()) if match else ""
        return dict(path=str(path.resolve()), bytes=path.stat().st_size, sha256=sha(path),
                    source_size=raw.size, size=image.size, orientation=exif.get(274, 1),
                    device=exif.get(272), timestamp=time, equivalent_mm=float(mm) if mm else None,
                    dark=float((thumb < 8).mean()), bright=float((thumb > 245).mean()),
                    dhash=fingerprint(image))


def video(path, out, step):
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=codec_name,width,height,r_frame_rate:stream_side_data=rotation:format=duration",
        "-of", "json", str(path)], text=True)
    info = json.loads(raw)
    target = out / "videos" / path.stem
    target.mkdir(parents=True, exist_ok=True)
    log = subprocess.run([
        "ffmpeg", "-nostdin", "-hide_banner", "-y", "-i", str(path),
        "-vf", f"select='isnan(prev_selected_t)+gte(t-prev_selected_t,{step})',showinfo,scale='min(1280,iw)':-2",
        "-fps_mode", "vfr", "-q:v", "3", str(target / "%04d.jpg")],
        check=True, capture_output=True, text=True).stderr
    timestamps = re.findall(r"\bn:\s*\d+\s+pts:\s*-?\d+\s+pts_time:([\d.e+-]+)", log)
    rows = []
    for number, time in enumerate(timestamps, 1):
        row = photo(target / f"{number:04}.jpg")
        rows.append(dict(row, time_s=float(time), video=path.stem))
    return dict(path=str(path.resolve()), bytes=path.stat().st_size, sha256=sha(path),
                streams=info["streams"], duration_s=float(info["format"]["duration"])), rows


def sheet(out, name, rows):
    for start in range(0, len(rows), 24):
        batch = rows[start:start+24]
        canvas = Image.new("RGB", (1080, 162 * ((len(batch)+5)//6)), "#1b2126")
        draw = ImageDraw.Draw(canvas)
        for i, row in enumerate(batch):
            x, y = (i % 6) * 180, (i // 6) * 162
            with Image.open(row["path"]) as im:
                image = ImageOps.exif_transpose(im).convert("RGB")
            image.thumbnail((174, 132))
            canvas.paste(image, (x+(180-image.width)//2, y))
            suffix = f' · {row["time_s"]:g}s' if "time_s" in row else ""
            draw.text((x+3, y+134), row["id"] + suffix, fill="white")
        canvas.save(out / f"{name}-{start//24+1:02}.jpg", quality=87)


def query_manifest(rows, labels, assumed_mm):
    queries = []
    for row in rows:
        w, h = row["size"]
        mm = row["equivalent_mm"] or assumed_mm
        f = np.hypot(w, h) * mm / np.hypot(36, 24)
        label = labels.get(row["id"], {})
        permitted = label.get("permitidos", [])
        queries.append(dict(path=row["path"], group=row["group"], id=row["id"],
                            sha256=row["sha256"], permitted=permitted,
                            expected=permitted[0] if permitted else "",
                            label=label, K=[[f, 0, (w-1)/2], [0, f, (h-1)/2], [0, 0, 1]],
                            intrinsics_source=f'{mm:g} mm eq. ({("EXIF" if row["equivalent_mm"] else "supuesto")})',
                            orientation="vertical" if h > w else "horizontal",
                            device=row["device"], time_s=row.get("time_s")))
    return queries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, action="append", required=True,
                        help="Carpeta de fotos, se recorre de forma recursiva.")
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--references", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--labels", type=Path)
    parser.add_argument("--max-per-group", type=int, default=32)
    parser.add_argument("--video-step", type=float, default=6)
    parser.add_argument("--assume-focal-mm", type=float, default=23.)
    args = parser.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    with args.catalog.open(newline="", encoding="utf-8-sig") as stream:
        catalog = {r["sha256"] for r in csv.DictReader(stream) if r.get("sha256")}
    refs = []
    if args.references:
        for path in sorted(args.references.rglob("*")):
            if path.suffix.lower() in PHOTOS:
                with Image.open(path) as im:
                    refs.append((fingerprint(ImageOps.exif_transpose(im)), path.name))

    photos, videos, excluded = [], [], []
    for root in args.root:
        for path in sorted(root.rglob("*")):
            if path.suffix.lower() in PHOTOS:
                try:
                    row = photo(path)
                except OSError as error:
                    excluded.append(dict(path=str(path), reason=str(error)))
                    continue
                parent = path.relative_to(root).parts[:-1]
                photos.append(dict(row, group="/".join((root.name, *parent))))
            elif path.suffix.lower() in {".mp4", ".mov"}:
                metadata, rows = video(path, out, args.video_step)
                videos.append(metadata)
                photos.extend(dict(row, group=f"{root.name}/{path.parent.name}/video-{path.stem}") for row in rows)

    groups, by_sha = defaultdict(list), defaultdict(list)
    for row in photos:
        groups[row["group"]].append(row)
        by_sha[row["sha256"]].append(row["path"])
        row["catalog"] = row["sha256"] in catalog
        row["reference_dhash_le3"] = sorted(name for h, name in refs if (h ^ row["dhash"]).bit_count() <= 3)
    labels = json.loads(args.labels.read_text())["etiquetas"] if args.labels else {}
    selected = []
    for n, (group, rows) in enumerate(sorted(groups.items()), 1):
        rows.sort(key=lambda r: (r.get("time_s", -1), r["timestamp"], r["path"]))
        diverse = []
        for i, row in enumerate(rows, 1):
            row["id"] = f"G{n:02}-{i:03}"
            row["near_in_group"] = [r["id"] for r in diverse if (r["dhash"] ^ row["dhash"]).bit_count() <= 3]
            if row["catalog"] or row["reference_dhash_le3"] or row["near_in_group"] or any(
                    prior["sha256"] == row["sha256"] for prior in diverse):
                continue
            diverse.append(row)
        spaced = []
        for row in diverse:
            # Keep one still in each simultaneous burst within a device/route.
            if not row.get("timestamp") or not spaced or row["timestamp"] != spaced[-1]["timestamp"]:
                spaced.append(row)
        positions = np.linspace(0, len(spaced)-1, min(len(spaced), args.max_per_group)).round().astype(int)
        sample = [spaced[i] for i in positions]
        selected.extend(sample)
        sheet(out, f"G{n:02}", sample)
        print(f"{n:02} {group}: {len(rows)} imágenes · {len(diverse)} diversas · {len(sample)} seleccionadas")
    write_json(out / "inventario.json", dict(
        photos=photos, videos=videos, failed=excluded, matched_catalog=sum(r["catalog"] for r in photos),
        duplicates=[paths for paths in by_sha.values() if len(paths) > 1],
        selected=[r["id"] for r in selected], group_counts=dict(Counter(r["group"] for r in photos))))
    # A manifest per capture group keeps the legacy replay grouping and timing intact.
    for group in groups:
        sample = [r for r in selected if r["group"] == group]
        if sample:
            write_json(out / f'consultas-{sample[0]["id"].split("-")[0]}.json',
                       query_manifest(sample, labels, args.assume_focal_mm))


if __name__ == "__main__":
    main()
