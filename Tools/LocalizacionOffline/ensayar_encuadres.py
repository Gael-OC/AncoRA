"""Ensaya encuadres alternativos en la misma imagen; una candidata no equivale a un anclaje."""
import argparse
import json
from pathlib import Path
import resource
import sys

import cv2
import numpy as np

from campus_offline import HEIGHT, WIDTH, Localizer, gray, query_frame


def variants(query, image, optical=False):
    K = np.asarray(query["K"], dtype=float)
    if "bounds" in query:
        x, y, w, h = query["bounds"]
        if image.shape != (HEIGHT, WIDTH) or not (0 <= x < x+w <= WIDTH and 0 <= y < y+h <= HEIGHT):
            raise ValueError("Consulta ARCore incompatible.")
        K[:2, 2] -= [x, y]
        image = image[y:y+h, x:x+w]
    h, w = image.shape
    full = min(WIDTH/w, HEIGHT/h)
    crop = max(WIDTH/w, HEIGHT/h)
    if not np.isclose(full, crop):
        yield "recorte", query_frame(image, K, crop=True, include_bounds=True)
    if not np.isclose(full*4/3, crop):
        yield "zoom", query_frame(image, K, zoom=4/3, include_bounds=True)
    yield "luces", query_frame(image, K, crop=True, tone="altas-luces", include_bounds=True)
    yield "contraste", query_frame(image, K, tone="contraste", include_bounds=True)
    if optical and w / h >= 1.5:
        # Reference extraction resizes each axis independently, including 16:9 cameras.
        stretched = cv2.resize(image, (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA)
        stretched_k = K.copy()
        scale = np.array([WIDTH/w, HEIGHT/h])
        stretched_k[:2] *= scale[:, None]
        stretched_k[:2, 2] += .5 * (scale - 1)
        yield "redimension-ejes", (stretched, stretched_k, (0, 0, WIDTH, HEIGHT))
        yield "zoom2", query_frame(image, K, zoom=2., include_bounds=True)
        if "bounds" not in query:
            frame, framed_k, bounds = query_frame(image, K, include_bounds=True)
            for factor in (.87, 1.14):
                changed = framed_k.copy()
                changed[0, 0] *= factor
                changed[1, 1] *= factor
                yield f"focal-{factor:g}", (frame, changed, bounds)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--map", type=Path, required=True)
    cli.add_argument("--baseline", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--threads", type=int, default=2)
    cli.add_argument("--optical", action="store_true", help="Añade variantes de óptica solo a tomas panorámicas.")
    cli.add_argument("--only-optical", action="store_true", help="Omite las cuatro variantes del flujo actual.")
    args = cli.parse_args()
    cv2.setNumThreads(args.threads)
    engine = Localizer(args.map, args.threads)
    with args.baseline.open() as baseline, args.output.open("w") as output:
        for row in map(json.loads, baseline):
            if row["accepted"]:
                continue
            q = row["query"]
            image = gray(Path(q["path"]))
            for profile, (frame, K, bounds) in variants(q, image, args.optical or args.only_optical):
                if args.only_optical and profile in {"recorte", "zoom", "luces", "contraste"}:
                    continue
                result = engine.solve(frame, K, recover=True, bounds=bounds)
                result.update(profile=profile, query=q)
                output.write(json.dumps(result, ensure_ascii=False) + "\n")
    mib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (2**20 if sys.platform == "darwin" else 1024)
    print(f"Pico RSS del proceso {mib:.1f} MiB")


if __name__ == "__main__":
    main()
