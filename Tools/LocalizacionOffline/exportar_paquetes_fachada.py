"""Variante experimental DEV que verifica PnP con los puntos cercanos a cada fachada."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np

from comparar_nubes_campus import section_frames
from exportar_refuerzo_observado import PACK, output_variant, sector_surface


def select(raw, sector, sections, matrix, offset, context):
    preferred = sector_surface(raw["xyz"], sector, sections, matrix, offset)
    context_count = min(round(preferred.sum()*context), int((~preferred).sum()))
    # Retain a deterministic quota of the existing context in the exporter's original ranking.
    retained = preferred.copy()
    retained[np.flatnonzero(~preferred)[:context_count]] = True
    return raw[retained], int(preferred.sum()), context_count


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("map", "boxes", "output"):
        cli.add_argument("--"+name, required=True, type=Path)
    cli.add_argument("--context", default=.30, type=float, help="Puntos del entorno por cada punto de fachada.")
    args = cli.parse_args()
    if not 0 <= args.context <= 1:
        cli.error("--context debe estar entre 0 y 1.")
    index = json.loads((args.map/"indice.json").read_text())
    registration = json.loads((args.map/"registro.json").read_text())
    matrix = np.array(registration["map_to_campus_rotation"]).reshape(3,3)
    offset = np.asarray(registration["map_to_campus_translation"])
    sections = defaultdict(list)
    for name, center, basis, half in section_frames(json.loads(args.boxes.read_text())["cajas"]):
        sections[name.rsplit("-",1)[0]].append((center,basis,half))
    packs = {}
    for item in index["sectors"]:
        sector = item["id"]
        raw = np.fromfile(args.map/(sector+".bin"), dtype=PACK)
        pack, near, context = select(raw,sector,sections,matrix,offset,args.context)
        if near < 24:
            raise ValueError(f"Fachada insuficiente en {sector}.")
        packs[sector] = pack
        print(f"{sector}: {near} fachada + {context} entorno de {len(raw)}")
    output_variant(args.map,args.output,[],packs)


if __name__ == "__main__":
    main()
