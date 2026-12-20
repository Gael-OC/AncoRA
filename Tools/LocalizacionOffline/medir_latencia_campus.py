"""Mide el coste por consulta en Mac con orden de mapas rotado y calentamiento previo."""
import argparse
import json
from pathlib import Path

import cv2

from campus_offline import Localizer
from evaluar_campus import prepare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--maps", type=Path, nargs="+", required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cv2.setNumThreads(2)
    with args.baseline.open() as source:
        queries = [json.loads(line)["query"] for line in source]
    pgm = [q for q in queries if "attempt" in q]
    still = [q for q in queries if q["group"] in {"fotos-1", "fotos-2"}]
    frames = [(q, prepare(q)) for q in pgm[1::3] + still[6::19]]
    engines = [(path.name, Localizer(path, 2)) for path in args.maps]
    for _, engine in engines:
        for _, (frame, K, bounds) in frames[:2]:
            engine.solve(frame, K, recover=True, bounds=bounds)
    with args.output.open("w") as out:
        for turn, (query, (frame, K, bounds)) in enumerate(frames):
            for i in range(len(engines)):
                name, engine = engines[(i+turn) % len(engines)]
                result = engine.solve(frame, K, recover=True, bounds=bounds)
                row = dict(map=name, group=query["group"], path=query["path"], result=result)
                out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
