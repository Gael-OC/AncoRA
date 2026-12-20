"""Tabla de aciertos, rechazos y desacuerdos de pose por grupo de captura."""
import argparse
from collections import Counter, OrderedDict, defaultdict
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

SECTORS = dict(T="Teologia", C="CienciasBasicas", E="EIC", X="X1")
WALK_LABELS = {
    "133505": "E E E XCT XCT TC TXC X EX T CT C X TEX TC - X - C TE XE TEX",
    "135709": "C C C T T X XE C TE T XE X X E E X TXC E E E -",
}


def load(path):
    with path.open() as source:
        return list(map(json.loads, source))


def key(row):
    q = row["query"]
    return q["group"], q["path"]


def labels(q, field):
    if q.get("id"):
        tag = field[q["id"]]
        return (None if tag["estado"] == "incierto" else tag["permitidos"]), tag["condicion"]
    if q["group"] == "fotos-1":
        return q["permitted"], "mixta" if len(q["permitted"]) > 1 else "una fachada"
    for group, labels_ in WALK_LABELS.items():
        if group in q["group"]:
            code = labels_.split()[q["attempt"]-1]
            return [SECTORS[c] for c in code if c != "-"], q["profile"]
    if q["group"].startswith("negativas"):
        return [], "control"
    return None, "sin etiqueta"


def quantiles(numbers):
    return np.round(np.quantile(numbers, [.5, .9]), 3).tolist() if len(numbers) else []


def score(rows, field):
    groups = defaultdict(Counter)
    failed = []
    for row in rows:
        if "accepted" not in row:
            raise ValueError("Resultado sin veredicto.")
        q = row["query"]
        allowed, kind = labels(q, field)
        primary = allowed[0] if allowed else "indeterminado" if allowed is None else "negativo"
        verdict = ("rechazo" if not row["accepted"] else "sin_etiqueta" if allowed is None
                   else "acierto" if row["candidate"] in allowed else "falso")
        shape = q.get("orientation", q.get("profile", ""))
        groups["global"][verdict] += 1
        groups[q["group"]][verdict] += 1
        groups[q["group"] + " / " + primary][verdict] += 1
        groups["principal / " + primary][verdict] += 1
        groups["condición / " + kind][verdict] += 1
        if shape:
            groups["orientación/perfil / " + shape][verdict] += 1
        if verdict == "falso":
            failed.append(dict(id=q.get("id"), query=q["path"], group=q["group"], candidate=row["candidate"],
                               allowed=allowed, inliers=row["inliers"], profile=row.get("profile", "completo")))
    return dict(groups=groups, wrong=failed, solver_ms=quantiles([r["total_ms"] for r in rows]))


def retry(base, attempts, order):
    by_image = defaultdict(dict)
    for row in attempts:
        by_image[key(row)][row.get("profile", "zoom")] = row
    results, number = [], Counter()
    latency = []
    for row in base:
        if row["accepted"]:
            results.append(row)
            continue
        spent = row["total_ms"]
        for i, name in enumerate((n for n in order if n in by_image[key(row)]), 2):
            alt = by_image[key(row)][name]
            spent += alt["total_ms"]
            if alt["accepted"]:
                results.append(alt)
                number[i] += 1
                latency.append(spent)
                break
        else:
            results.append(row)
    return results, dict(rescues_on_attempt=number, solver_only_rescues_ms=quantiles(latency))


def compare_poses(left, right):
    overlap = {key(r): r for r in right if r["accepted"]}
    pairs = []
    for row in left:
        if not row["accepted"] or key(row) not in overlap:
            continue
        alt = overlap[key(row)]
        Ta, Tb = (np.array(p["T_camera_map"]) for p in (row, alt))
        dist = float(np.linalg.norm(np.array(row["center"])-alt["center"]))
        angle = float(np.rad2deg(Rotation.from_matrix(Ta[:3,:3] @ Tb[:3,:3].T).magnitude()))
        pairs.append(dict(id=row["query"].get("id"), group=row["query"]["group"], path=row["query"]["path"],
                          center_delta_m=dist, angle_deg=angle, same_sector=row["candidate"] == alt["candidate"]))
    return dict(n=len(pairs), center_delta_m=quantiles([p["center_delta_m"] for p in pairs]),
                angle_deg=quantiles([p["angle_deg"] for p in pairs]),
                largest=sorted(pairs, key=lambda p:p["center_delta_m"], reverse=True)[:10])


def cache_budget(rows):
    """Simulate pack loads with Python's tested sector order, omitting sensor hints."""
    estimates = {}
    for size in (2, 3, 4, 5):
        cache = OrderedDict()
        misses = requests = peak = 0
        previous = ""
        for row in rows:
            group = row["query"]["group"]
            if group != previous:
                cache.clear()
                previous = group
            outcomes = row["outcome"]
            sectors = [o["sector"] for o in outcomes]
            if not any(o["accepted"] for o in outcomes) and "Teologia" in sectors[:2]:
                sectors.append("TeologiaLateral")
            for sector in sectors:
                requests += 1
                if sector in cache:
                    cache.move_to_end(sector)
                    continue
                misses += 1
                points = 12000 if sector == "TeologiaLateral" else 15000
                if len(cache) >= size:
                    cache.popitem(last=False)
                # Java float[] xyz plus native CV_32F descriptors; transient bytes and objects excluded.
                cache[sector] = points * (3 + 64) * 4
                peak = max(peak, sum(cache.values()))
        estimates[size] = dict(requests=requests, loads=misses, peak_descriptor_and_xyz_bytes=peak)
    return estimates


def android(root, registration, base):
    reg = json.loads(registration.read_text())
    M = np.eye(4)
    M[:3, :3] = np.array(reg["map_to_campus_rotation"]).reshape(3, 3)
    M[:3, 3] = reg["map_to_campus_translation"]
    Y = np.diag([1, -1, 1, 1])
    summary = {}
    for path in sorted(root.glob("*/eventos.jsonl")):
        logs = load(path)
        queries = {r["intento"]:r for r in logs if r["tipo"] == "consulta"}
        observed = [r for r in logs if r["tipo"] == "resultado"]
        starts = [r for r in observed if r["resultado"]["accepted"]]
        applied = [r for r in observed if r["aplicado"]]
        shifts, tilts, prev = [], [], None
        for row in base:
            if row["query"]["group"] != path.parent.name or not row["accepted"]:
                continue
            q = queries[row["query"]["attempt"]]
            W = np.array(q["camara_world"]).reshape(4, 4)
            T = np.array(row["T_camera_map"])
            candidate = W @ np.linalg.inv(M @ np.linalg.inv(T) @ Y)
            tilt = np.degrees(np.arccos(np.clip(candidate[1, 1], -1, 1)))
            tilts.append(float(tilt))
            if prev:
                shift = np.linalg.norm((candidate @ np.linalg.inv(prev[1]) @ W[:, 3]-W[:, 3])[:3])
                shifts.append([prev[0] == row["candidate"], float(shift)])
            prev = row["candidate"], candidate
        summary[path.parent.name] = dict(
            device=logs[0]["dispositivo"], build=logs[0]["app"],
            paths=Counter(p.suffix for p in path.parent.rglob("*") if p.is_file()),
            queries=len(queries), results=len(observed), applied=len(applied), candidates=len(starts),
            first_candidate_s=starts[0]["segundos"]-queries[min(queries)]["segundos"] if starts else None,
            first_applied_s=applied[0]["segundos"]-queries[min(queries)]["segundos"] if applied else None,
            boundaries=[(r["tipo"], r["segundos"]) for r in logs if r["tipo"].startswith("seguimiento")],
            desktop_root_delta_m=quantiles([m for _,m in shifts]),
            desktop_same_sector_delta_m=quantiles([m for same,m in shifts if same]),
            desktop_tilt_deg=quantiles(tilts), desktop_tilt_gt5=sum(t>5 for t in tilts),
            stage_ms={k:quantiles([r["resultado"][k] for r in observed])
                      for k in ("total_ms","extract_ms","retrieval_ms","load_ms","match_ms","pose_ms")})
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for item in ("evidence", "labels", "recordings", "registration"):
        parser.add_argument("--"+item, type=Path, required=True)
    args = parser.parse_args()
    o = args.evidence
    tag = json.loads(args.labels.read_text())["etiquetas"]
    base = load(o / "base.jsonl")
    field = load(o / "campo17-base.jsonl")
    alt = load(o / "encuadres.jsonl")
    movie = load(o / "campo17-encuadres.jsonl")
    optical = load(o / "campo17-optica.jsonl")
    zoom = load(o / "base-zoom.jsonl")
    series = {n:load(o / f"{n}.jsonl") for n in ("mapa-v1", "mapa-10000")}
    series.update(base=base, campo17=field)
    for name in ("mapa-24000", "mapa-24000-indice-fijo"):
        path = o / (name+".jsonl")
        if path.is_file():
            rows = load(path)
            series[name+"-historico"] = [r for r in rows if "id" not in r["query"]]
            series[name+"-campo17"] = [r for r in rows if "id" in r["query"]]
            if name == "mapa-24000-indice-fijo":
                matched = {key(r) for r in rows}
                series["base-subconjunto-indice-fijo"] = [r for r in base+field if key(r) in matched]
    retry_stats = {}
    orders = {"base-zoom": (base, zoom, ["zoom"]),
              "orden-actual": (base, alt, ["recorte","luces","contraste","zoom"]),
              "adelantar-zoom": (base, alt, ["recorte","zoom","luces","contraste"]),
              "campo17-orden-actual": (field, movie, ["recorte","luces","contraste","zoom"]),
              "campo17-adelantar-zoom": (field, movie, ["recorte","zoom","luces","contraste"]),
              "campo17-ejes-antes-de-tono": (field, movie+optical, ["recorte","redimension-ejes","zoom","luces","contraste"])}
    for name, (orig, attempts, order) in orders.items():
        series[name], retry_stats[name] = retry(orig, attempts, order)
    scores = {name:score(rows, tag) for name, rows in series.items()}
    results = dict(scores=scores, retry=retry_stats,
                   alternative_profiles={n:score(rows, tag) for n,rows in {
                       **{f"histórico-{profile}":[r for r in alt if r["profile"]==profile] for profile in {r["profile"] for r in alt}},
                       **{f"17-{profile}":[r for r in movie+optical if r["profile"]==profile]
                          for profile in {r["profile"] for r in movie+optical}}}.items()},
                   pose_deltas={n:compare_poses(base, series[n]) for n in ("mapa-v1","mapa-10000")},
                   simulated_cache=cache_budget([r for r in base if "attempt" in r["query"]]),
                   android=android(args.recordings, args.registration, base))
    (o / "resumen.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
    for name, data in scores.items():
        print(name, dict(data["groups"]["global"]), retry_stats.get(name, ""))


if __name__ == "__main__":
    main()
