"""Busca bandas de fachada en el marco de las cajas DEV; estima planos de nube, no cotas físicas."""
import argparse
import json
from pathlib import Path

import numpy as np

from comparar_nubes_campus import section_frames


def fusion(path):
    fields = []
    count = None
    with path.open("rb") as stream:
        if stream.readline().strip() != b"ply" or stream.readline().split()[:2] != [b"format", b"binary_little_endian"]:
            raise ValueError("Se esperaba PLY fusionado COLMAP binario.")
        for line in stream:
            parts = line.split()
            if parts[:2] == [b"element", b"vertex"]:
                count = int(parts[2])
            elif parts[:1] == [b"property"]:
                kind, field = parts[1:]
                fields.append((field.decode(), {b"float": "<f4", b"uchar": "u1"}[kind]))
            elif parts == [b"end_header"]:
                offset = stream.tell()
                break
        else:
            raise ValueError("Cabecera PLY incompleta.")
    if count is None or not {"x", "y", "z", "nx", "ny", "nz"} <= {p[0] for p in fields}:
        raise ValueError("Faltan normales y coordenadas de la fusión.")
    return np.memmap(path, dtype=np.dtype(fields), mode="r", offset=offset, shape=(count,))


def extract_planes(cloud, M, offset, frames):
    faces = {n: {k: [] for k in ("+x","-x","+z","-z")} for n, *_ in frames}
    for start in range(0,len(cloud),400000):
        block = cloud[start:start+400000]
        raw = np.column_stack([block[a] for a in "xyz"])
        normals = np.column_stack([block["n"+a] for a in "xyz"])
        for name,center,axes,half in frames:
            axes_enu = M.T @ axes
            enu = (center-offset) @ M
            limit = np.abs(axes_enu) @ (half + 2.)
            near = np.all(np.abs(raw-enu) <= limit,axis=1)
            if not near.any():
                continue
            xyz = (raw[near]-enu) @ axes_enu
            n = normals[near] @ axes_enu
            vertical = np.abs(xyz[:,1]) <= half[1]-.7
            for key in ("-x", "+x", "-z", "+z"):
                axis = "xyz".index(key[1])
                perpendicular = 2-axis
                direction = 1 if key[0] == "+" else -1
                candidates = (vertical & (np.abs(xyz[:,perpendicular]) <= half[perpendicular]+.05)
                              & (np.abs(xyz[:,axis]*direction-half[axis]) <= 1.6)
                              & (np.abs(n[:,axis]) >= .87))
                coords = xyz[candidates]
                if len(coords):
                    faces[name][key].append(coords)
    return {n: {face: np.concatenate(items) if items else np.empty((0,3)) for face,items in planes.items()}
            for n,planes in faces.items()}


def modes(values):
    edges = np.linspace(-1.6,1.6,65)
    counts, edges = np.histogram(values,bins=edges)
    peaks = []
    for _ in range(3):
        idx = int(np.argmax(counts))
        if counts[idx] < 6:
            break
        mid = .5*(edges[idx]+edges[idx+1])
        within = np.abs(values-mid) < .10
        peaks.append([float(np.median(values[within])),int(np.sum(within))])
        counts[max(0,idx-4):idx+5] = 0
    return peaks


def summarize(planes, frames):
    result = {}
    for name, _, _, half in frames:
        faces = result[name] = {}
        for side, xyz in planes[name].items():
            axis = "xyz".index(side[1])
            along = 2-axis
            sign = 1 if side[0] == "+" else -1
            data = xyz[:,axis]*sign-half[axis]
            strips = []
            for low in np.arange(-half[along],half[along],1.):
                keep = (xyz[:,along]>=low)&(xyz[:,along]<low+1)
                strips.append([float(low+.5), modes(data[keep])])
            faces[side] = dict(points=len(data), peaks_m=modes(data), strips=strips)
    return result


def draw(out, datasets, frames):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rng = np.random.default_rng(20261220)
    for name,_,_,half in frames:
        fig, axs = plt.subplots(2,len(datasets),figsize=(11,6),layout="constrained",sharex=True,sharey=True)
        for i,(dataset,planes) in enumerate(datasets.items()):
            front = planes[name]["+z"]
            selected = front[rng.choice(len(front),min(18000,len(front)),replace=False)]
            for j,(low,high) in enumerate(((-half[1],0),(0,half[1]))):
                x = selected[(selected[:,1]>=low)&(selected[:,1]<=high)]
                ax = axs[j,i]
                ax.scatter(x[:,0],x[:,2]-half[2],s=1,color="#23566f",alpha=.16)
                ax.axhline(0,color="#b04b32",lw=1)
                ax.set_title(f"{dataset} · mitad {'superior' if j else 'inferior'}")
                ax.set(xlabel="X local (m)",ylabel="Exterior del frente (m)",ylim=(-1.6,1.6),xlim=(-half[0],half[0]))
        fig.suptitle(name + " · puntos con normal de fachada")
        fig.savefig(out/f"{name}-bandas.png",dpi=135)
        plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dense",required=True,type=Path,nargs=2)
    for name in ("boxes","registration","output"):
        parser.add_argument("--"+name,required=True,type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    reg = json.loads(args.registration.read_text())
    M = np.array(reg["map_to_campus_rotation"]).reshape(3,3)
    offset = np.array(reg["map_to_campus_translation"])
    frames = list(section_frames(json.loads(args.boxes.read_text())["cajas"]))
    datasets = {}
    for path in args.dense:
        datasets[path.stem] = extract_planes(fusion(path), M, offset, frames)
        print(path.stem, "lista", flush=True)
    (args.output/"bandas.json").write_text(json.dumps({n:summarize(p,frames) for n,p in datasets.items()},indent=2))
    draw(args.output,datasets,frames)


if __name__=="__main__":
    main()
