"""Replay whole Campus Offline sessions and JPEG manifests with a fixed map."""
import argparse
import importlib.util
import json
from pathlib import Path
import resource
import sys

import cv2
import numpy as np

from campus_offline import HEIGHT, WIDTH, Localizer, gray, query_frame, sha


def manifest(query_files, recordings):
    seen = set()
    for path in query_files:
        for query in json.loads(path.read_text()):
            image = (path.parent / query["path"]).resolve()
            digest = sha(image)
            if digest not in seen:
                seen.add(digest)
                yield dict(query, path=str(image), sha256=digest, group=path.stem)
    for directory in sorted(recordings.glob("*/eventos.jsonl")):
        for row in map(json.loads, directory.read_text().splitlines()):
            if row["tipo"] != "consulta":
                continue
            fx, fy, cx, cy = row["intrinsecos"]
            image = (directory.parent / row["consulta"]).resolve()
            yield dict(path=str(image), sha256=sha(image), group=directory.parent.name,
                       attempt=row["intento"], profile=row["encuadre"], bounds=row["limites_imagen"],
                       K=[[fx, 0, cx], [0, fy, cy], [0, 0, 1]])


def prepare(query):
    image = gray(Path(query["path"]))
    K = np.asarray(query["K"], dtype=float)
    if "bounds" not in query:
        return query_frame(image, K, include_bounds=True)
    x, y, w, h = query["bounds"]
    if image.shape != (HEIGHT, WIDTH) or not (0 <= x < x + w <= WIDTH and 0 <= y < y + h <= HEIGHT):
        raise ValueError(f"Consulta ARCore incompatible: {query['path']}")
    roi = image[y:y+h, x:x+w]
    if query["profile"] == "Curva para altas luces":
        lut = np.floor(.5 + 255 * (np.arange(256) / 255.) ** 1.35).astype("u1")
        roi[:] = cv2.LUT(roi, lut)
    elif query["profile"] == "Contraste local":
        roi[:] = cv2.createCLAHE(2., (8, 8)).apply(roi)
    return image, K, (x, y, w, h)


def prepare_zoom(query):
    image = gray(Path(query["path"]))
    K = np.asarray(query["K"], dtype=float)
    if "bounds" not in query:
        return query_frame(image, K, include_bounds=True, zoom=4/3)
    # An exported PGM has already been reframed. Its padding can still be excluded after the replay zoom.
    x, y, w, h = query["bounds"]
    zoomed, intrinsics, _ = query_frame(image, K, include_bounds=True, zoom=4/3)
    sx, sy = intrinsics[0, 0] / K[0, 0], intrinsics[1, 1] / K[1, 1]
    dx, dy = intrinsics[:2, 2] - [sx * K[0, 2], sy * K[1, 2]]
    left, right = max(0, round(sx*x+dx)), min(WIDTH, round(sx*(x+w)+dx))
    top, bottom = max(0, round(sy*y+dy)), min(HEIGHT, round(sy*(y+h)+dy))
    return zoomed, intrinsics, (left, top, right-left, bottom-top)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", type=Path, required=True)
    parser.add_argument("--queries", type=Path, nargs="+", required=True)
    parser.add_argument("--recordings", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--baseline-module", type=Path, help="Historical campus_offline.py, loaded with its original solver.")
    parser.add_argument("--retry-zoom-from", type=Path, help="Retry rejected frames in this result file with a centered 4/3 zoom.")
    args = parser.parse_args()
    if args.baseline_module and args.retry_zoom_from:
        parser.error("The centered zoom is available for the current solver.")
    solver = Localizer
    if args.baseline_module:
        spec = importlib.util.spec_from_file_location("campus_offline_baseline", args.baseline_module)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        solver = module.Localizer
    engine = solver(args.map)
    queries = list(manifest(args.queries, args.recordings))
    if args.retry_zoom_from:
        rejected = {(r["query"]["group"], r["query"]["path"]) for r in
                    map(json.loads, args.retry_zoom_from.read_text().splitlines()) if not r["accepted"]}
        queries = [q for q in queries if (q["group"], q["path"]) in rejected]
    with args.output.open("w") as output:
        for query in queries:
            image, K, bounds = (prepare_zoom if args.retry_zoom_from else prepare)(query)
            options = {} if args.baseline_module else {"bounds": bounds}
            result = engine.solve(image, K, recover=True, **options)
            if args.retry_zoom_from:
                result["fallback"] = True
            output.write(json.dumps(dict(result, query=query), ensure_ascii=False) + "\n")
    mib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (2**20 if sys.platform == "darwin" else 1024)
    print(f"{len(queries)} consultas, pico RSS del proceso {mib:.1f} MiB")


if __name__ == "__main__":
    main()
