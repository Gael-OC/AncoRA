"""Crea un candidato DEV con sectores elegidos, manteniendo el resto del mapa base."""
import argparse
import json
from pathlib import Path
import shutil

from campus_offline import sha
from colmap_campus import SECTORS


def stage(base, alternative, priority, output):
    reference = json.loads((base/"indice.json").read_text())
    other = json.loads((alternative/"indice.json").read_text())
    for field in ("version","width","height","top_k","dimension","onnx_sha256","centers"):
        if reference[field] != other[field]:
            raise ValueError(f"Índices incompatibles en {field}.")
    shared = ["xfeat.onnx","registro.json"]
    lateral = "TeologiaLateral.bin"
    if (base/lateral).exists() or (alternative/lateral).exists():
        shared.append(lateral)
    for name in shared:
        if not (base/name).is_file() or not (alternative/name).is_file() or sha(base/name) != sha(alternative/name):
            raise ValueError(f"Recursos compartidos distintos en {name}.")
    replacement = {s["id"]:s for s in other["sectors"]}
    reference["views"] = [v for v in reference["views"] if v["sector"] not in priority] + [
        v for v in other["views"] if v["sector"] in priority]
    files = [(base,name) for name in shared]
    for i,sector in enumerate(reference["sectors"]):
        name = sector["id"]
        root = alternative if name in priority else base
        if name in priority:
            sector = replacement[name]
            reference["sectors"][i] = sector
        if sha(root/(name+".bin")) != sector["sha256"]:
            raise ValueError(f"Paquete inválido de {name}.")
        files.append((root,name+".bin"))
    output.mkdir(parents=True,exist_ok=False)
    for root,name in files:
        shutil.copy2(root/name,output/name)
    (output/"indice.json").write_text(json.dumps(reference,separators=(",",":")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base","alternative","output"):
        parser.add_argument("--"+name,required=True,type=Path)
    parser.add_argument("--priority",required=True,nargs="+",choices=list(SECTORS.values()))
    args = parser.parse_args()
    stage(args.base,args.alternative,set(args.priority),args.output)


if __name__=="__main__":
    main()
