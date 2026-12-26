"""Registra el SIFT ENU con el campus visual ENU mediante nivelado opcional, yaw + traslación (escala 1).

--up es la vertical real medida en el marco del mapa (paredes de la nube densa o gravedad de ARCore). La app
nivela las cajas con la gravedad del teléfono, así que un mapa inclinado las desplaza tanto más cuanto más lejos
está el edificio. El ICP solo gira alrededor de la vertical: la inclinación hay que corregirla antes."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree


def load_ply(path):
    with path.open("rb") as source:
        if source.readline().strip() != b"ply":
            raise ValueError("Se esperaba una nube PLY.")
        form = source.readline().split()[1]
        count = None
        props = []
        for line in source:
            row = line.split()
            if row[:2] == [b"element", b"vertex"]:
                count = int(row[2])
            if row[:1] == [b"property"]:
                props.append(row[1:])
            if row == [b"end_header"]:
                break
        if props[:3] != [[b"float", k] for k in (b"x", b"y", b"z")] or count is None:
            raise ValueError("Formato de vértice inesperado.")
        if form == b"ascii":
            return np.loadtxt(source, max_rows=count, usecols=(0, 1, 2))
        types = {b"float": "<f4", b"uchar": "u1"}
        if form != b"binary_little_endian":
            raise ValueError("Formato binario no soportado.")
        rows = np.fromfile(source, dtype=[(k.decode(), types[t]) for t, k in props], count=count)
        return np.column_stack([rows[k] for k in "xyz"]).astype(float)


def rotation(yaw):
    c, s = np.cos(yaw), np.sin(yaw)
    return np.array([[c, -s, 0.], [s, c, 0.], [0., 0., 1.]])


def level(up):
    """Smallest rotation that takes the measured map vertical to +z."""
    u = np.asarray(up, float)
    u = u / np.linalg.norm(u)
    axis = np.cross(u, [0., 0., 1.])
    s, c = np.linalg.norm(axis), u[2]
    if s < 1e-12:
        return np.eye(3)
    x, y, z = axis / s
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + s * K + (1 - c) * K @ K


def grid(points, step):
    return points[np.unique(np.floor(points / step).astype("i4"), axis=0, return_index=True)[1]]


def fit(source, target):
    source, target = grid(source, .45), grid(target, .30)
    tree = cKDTree(target)
    sample = source[np.random.default_rng(17).choice(len(source), min(4000, len(source)), replace=False)]

    def cost(t):
        return np.mean(np.minimum(tree.query(sample + t)[0], 2.) ** 2)

    z0 = round(np.median(target[:, 2]) - np.median(source[:, 2]))
    guesses = [np.array([x, y, z], float) for x in range(-4, 5, 2) for y in range(-4, 5, 2)
               for z in range(z0-8, z0+9, 2)]
    results = []
    for t in sorted(guesses, key=cost)[:4]:
        yaw = 0.
        for tolerance in (3., 2., 1.3, .85, .6):
            for _ in range(15):
                d, i = tree.query(source @ rotation(yaw).T + t)
                ok = d < tolerance
                if ok.sum() < 100:
                    break
                a, b = source[ok], target[i[ok]]
                am, bm = a.mean(axis=0), b.mean(axis=0)
                x, y = (a-am)[:, :2].T
                u, v = (b-bm)[:, :2].T
                yaw = np.arctan2(x @ v - y @ u, x @ u + y @ v)
                new = bm - rotation(yaw) @ am
                move = np.linalg.norm(new-t)
                t = new
                if move < 1e-4:
                    break
        dist = tree.query(source @ rotation(yaw).T + t)[0]
        results.append((np.mean(np.minimum(dist, 2.) ** 2), yaw, t, dist))
    return min(results, key=lambda value: value[0])[1:]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "target", "output"):
        p.add_argument(f"--{name}", type=Path, required=True)
    p.add_argument("--assets", type=Path, default=Path("Assets/AncoRA/Paseo"))
    p.add_argument("--up", type=float, nargs=3, default=(0., 0., 1.), metavar=("E", "N", "U"),
                   help="vertical real en el marco del mapa (por defecto, el eje U del modelo)")
    args = p.parse_args()
    R = level(args.up)
    source, target = load_ply(args.source) @ R.T, load_ply(args.target)
    sectors = {f.parent.name: np.asarray(json.loads(f.read_text())["campus"]["posicion"])[[0, 2, 1]]
               for f in args.assets.glob("*/edificio.json")}
    centers = np.array(list(sectors.values()))
    lo, hi = centers.min(axis=0)[:2]-23, centers.max(axis=0)[:2]+23

    def crop(x):
        valid = np.isfinite(x).all(axis=1) & (x[:, :2] >= lo).all(axis=1) & (x[:, :2] <= hi).all(axis=1)
        return x[valid]

    a, b = crop(source), crop(target)
    yaw, t, errors = fit(a, b)
    matrix = rotation(yaw)
    moved = grid(a, .45) @ matrix.T + t
    stats = {}
    for id_, center in sectors.items():
        near = np.linalg.norm(moved[:, :2]-center[:2], axis=1) < 17
        q = np.percentile(errors[near], [50, 90])
        stats[id_] = dict(median_m=q[0], p90_m=q[1], within_60cm=float(np.mean(errors[near] < .6)),
                          samples=int(near.sum()))
    enu_to_unity = np.eye(3)[[0, 2, 1]]
    result = dict(version=1, yaw_degrees=float(np.degrees(yaw)), translation_enu=t.tolist(),
                  map_to_campus_rotation=(enu_to_unity @ matrix @ R).ravel().tolist(),
                  map_to_campus_translation=(enu_to_unity @ t).tolist(),
                  scale=1., method="Nivelado, ICP yaw y traslación; la escala proviene del modelo métrico",
                  level_up_enu=(R.T @ [0., 0., 1.]).tolist(),
                  by_sector=stats)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
