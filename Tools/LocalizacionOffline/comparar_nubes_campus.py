"""Compara nubes ENU relacionadas y evalúa soporte por cara de las cajas Campus Offline."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from registrar_campus import load_ply


DIRECTIONS = ("oeste local", "este local", "base", "techo", "fondo local", "frente local")


def read_json(path):
    return json.loads(path.read_text())


def percentiles(values):
    if not len(values):
        return None
    return np.quantile(values, [.05, .5, .90, .95]).tolist()


def section_frames(boxes):
    for box in boxes:
        a = np.deg2rad(box["giro"])
        c, s = np.cos(a), np.sin(a)
        axes = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
        sections = box.get("secciones") or [dict(posicion=[0, 0, 0], tamano=box["tamano"])]
        for i, section in enumerate(sections):
            center = np.asarray(box["posicion"]) + axes @ section["posicion"]
            yield f'{box["id"]}-{i+1}', center, axes, np.asarray(section["tamano"]) / 2


def unique_voxels(points, step, min_points=1):
    # 21 bits per ENU axis, signed before packing into a 63-bit key.
    grid = np.floor(points / step).astype("i8")
    start = grid.min(axis=0)
    grid -= start
    if np.any(grid.max(axis=0) >= (1 << 21)):
        raise ValueError("Extensión excesiva para la resolución de las celdas.")
    keys = (grid[:, 0] << 42) | (grid[:, 1] << 21) | grid[:, 2]
    _, pick, count = np.unique(keys, return_index=True, return_counts=True)
    return points[pick[count >= min_points]], int(np.sum(count >= min_points))


def occupancy(points, step):
    # Global grid origin fixed at ENU (0,0,0).
    cells, counts = np.unique(np.floor(points / step).astype("i4"), axis=0, return_counts=True)
    offset = cells.astype("i8") + (1 << 20)
    if np.any((offset < 0) | (offset >= (1 << 21))):
        raise ValueError("Coordenadas fuera de la cuadrícula ENU.")
    ids = (offset[:, 0] << 42) | (offset[:, 1] << 21) | offset[:, 2]
    return {k: ids[counts >= k] for k in (1, 3, 10)}


def check_frame(source, target, rng):
    # Small-motion/scale diagnostic, initialized at identity and trimmed to common surfaces.
    xyz = source[rng.choice(len(source), min(25000, len(source)), replace=False)]
    tree = cKDTree(target)
    Q = np.eye(3)
    t = np.zeros(3)
    scale = 1.
    d0, _ = tree.query(xyz, workers=2)
    for _ in range(8):
        transformed = scale * (xyz @ Q.T) + t
        d, ids = tree.query(transformed, workers=2)
        use = d <= min(.35, np.quantile(d, .70))
        if np.count_nonzero(use) < 100:
            return dict(status="Sin correspondencias locales suficientes", initial_m=percentiles(d0))
        x, y = xyz[use], target[ids[use]]
        mx, my = x.mean(axis=0), y.mean(axis=0)
        X, Y = x-mx, y-my
        U, S, V = np.linalg.svd(Y.T @ X)
        orient = np.array([1., 1., np.linalg.det(U @ V)])
        Q = (U * orient) @ V
        scale = float(S @ orient / np.sum(X**2))
        t = my - scale * (Q @ mx)
    last = tree.query(scale * (xyz @ Q.T) + t, workers=2)[0]
    return dict(scale=scale, rotation_deg=float(np.rad2deg(np.arccos(np.clip((np.trace(Q)-1)/2, -1, 1)))),
                translation=t.tolist(), initial_m=percentiles(d0), fitted_m=percentiles(last))


def faces(local, half):
    result = {}
    for i, name in enumerate(DIRECTIONS):
        axis, sign = i//2, 1 if i % 2 else -1
        other = [j for j in range(3) if j != axis]
        interior = (np.abs(local[:, other]) < half[other] - .35).all(axis=1)
        residual = sign * local[:, axis] - half[axis]
        nearby = interior & (abs(residual) <= 1.5)
        near = nearby & (abs(residual) <= .35)
        w, h = np.ceil(2 * half[other] / .5).astype(int)
        uv = np.floor((local[near][:, other] + half[other]) / .5).astype(int)
        used = np.unique(uv[:, 0] * h + uv[:, 1])
        result[name] = dict(near_035=int(near.sum()), near_150=int(nearby.sum()),
                            occupied_05=len(used), cells=int(w*h), signed_m=percentiles(residual[nearby]))
    return result


def draw_clouds(out, sectors, samples, source_names):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = ["#5672a3", "#be6d30", "#178061", "#818181"]
    for key, _, _, half in sectors:
        fig, axes = plt.subplots(3, len(source_names), figsize=(13, 9), constrained_layout=True)
        for col, name in enumerate(source_names):
            xyz = samples[name][key]
            for row, (a, b) in enumerate(((0, 2), (0, 1), (2, 1))):
                ax = axes[row, col]
                ax.scatter(xyz[:, a], xyz[:, b], s=.55, alpha=.25, c=colors[col], rasterized=True)
                ax.plot(half[a]*np.array([-1, 1, 1, -1, -1]), half[b]*np.array([-1, -1, 1, 1, -1]),
                        lw=1, color="#432442")
                ax.set(xlim=(-half[a]-4, half[a]+4), ylim=(-half[b]-4, half[b]+4),
                       aspect="equal", xlabel=f"Local {'xyz'[a]} (m)", ylabel=f"Local {'xyz'[b]} (m)")
                if row == 0:
                    ax.set_title(name)
        fig.suptitle(f"{key} · marco local de la caja (puntos a ≤4 m de su envolvente)")
        fig.savefig(out / f"nube-{key}.png", dpi=130)
        plt.close(fig)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--clouds", type=Path, nargs=3, required=True)
    cli.add_argument("--drone", type=Path, required=True, help="Nube ENU del marco histórico del campus.")
    cli.add_argument("--registration", type=Path, required=True)
    cli.add_argument("--boxes", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    reg = read_json(args.registration)
    M = np.asarray(reg["map_to_campus_rotation"]).reshape(3, 3)
    t = np.asarray(reg["map_to_campus_translation"])
    if reg["scale"] != 1 or not np.isclose(np.linalg.det(M), -1):
        raise ValueError("Se esperaba el registro métrico ENU → Unity.")
    sectors = list(section_frames(read_json(args.boxes)["cajas"]))
    rng = np.random.default_rng(20261220)
    sampled, voxels, plots, summary, downsampled = {}, {}, {}, {}, {}
    sources = [*args.clouds, args.drone]
    for path in sources:
        name = path.stem
        orig = load_ply(path)
        finite = np.isfinite(orig).all(axis=1)
        cloud = orig[finite] if not finite.all() else orig
        # Keep geometric comparisons in SIFT ENU. Drone is already in the destination ENU.
        enu = (cloud[:, [0, 2, 1]] - t) @ M if path == args.drone else cloud
        summary[name] = dict(n=len(orig), finite=int(finite.sum()), bytes=path.stat().st_size,
                             bounds_enu=np.array([cloud.min(axis=0), cloud.max(axis=0)]).tolist(), boxes={})
        sampled[name] = enu[rng.choice(len(enu), min(250000, len(enu)), replace=False)]
        downsampled[name], _ = unique_voxels(enu, .10)
        voxels[name] = occupancy(enu, 1.)
        plots[name] = {}
        for key, center, axes, half in sectors:
            record = summary[name]["boxes"][key] = {}
            # Prune in ENU before computing all three oriented coordinates.
            map_center = (center - t) @ M
            radius = np.linalg.norm(half + 4.)
            mask = np.all(abs(enu - map_center) <= radius, axis=1)
            local = (enu[mask] @ M.T + t - center) @ axes
            local = local[np.all(abs(local) <= half + 4., axis=1)]
            record["nearby_n"] = len(local)
            record["inside_n"] = int(np.sum(np.all(abs(local) <= half, axis=1)))
            record["faces"] = faces(local, half)
            plots[name][key] = local[rng.choice(len(local), min(22000, len(local)), replace=False)]
        print(f"{name}: {len(enu):,} vértices · {len(downsampled[name]):,} celdas 10 cm", flush=True)
    pairs = {}
    for target, points in downsampled.items():
        tree = cKDTree(points)
        for source in sampled:
            if source == target:
                continue
            d = tree.query(sampled[source], workers=2)[0]
            coverage = {}
            campus = sampled[source] @ M.T + t
            for key, center, axes, half in sectors:
                selected = np.all(abs((campus-center) @ axes) <= half + 2., axis=1)
                coverage[key] = dict(n=int(selected.sum()), distance_m=percentiles(d[selected]),
                                     within_025=float(np.mean(d[selected] < .25)) if selected.any() else None)
            pairs[f"{source} → {target}"] = dict(n=len(d), distance_m=percentiles(d),
                within_025=float(np.mean(d < .25)), sectors=coverage,
                shared_1m={k: len(np.intersect1d(v, voxels[target][k], assume_unique=True))
                           for k, v in voxels[source].items()})
    sift = args.clouds[0].stem
    identity = {p.stem: check_frame(downsampled[sift], downsampled[p.stem], rng) for p in args.clouds[1:]}
    (out / "geometria.json").write_text(json.dumps(dict(clouds=summary, pairs=pairs, frames=identity,
        voxels={n:{k:len(v) for k,v in counts.items()} for n,counts in voxels.items()}), ensure_ascii=False, indent=2))
    draw_clouds(out, sectors, plots, [p.stem for p in sources])


if __name__ == "__main__":
    main()
