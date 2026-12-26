#!/usr/bin/env python3
"""Measure what each part of the DEV app costs on the phone (see Assets/.../CampusPerfLab.cs).

  preparar  builds perf-lab.json and the recorded camera pictures from a walk folder
  enviar    pushes them to the phone; the next time the DEV app is opened it measures on its own
  bajar     copies the results back
  tabla     summarises one run, or compares two (before and after)
"""
import argparse
import csv
import json
import statistics
import subprocess
import sys
from pathlib import Path

import numpy as np

PACKAGE = "com.ancora.ucnar.paseo.dev"
FILES = f"/sdcard/Android/data/{PACKAGE}/files"
Y1950, Y1980, Y2000, TODAY = 0, 1, 2, 3


def step(name, **changes):
    base = dict(name=name, epoch=Y2000, align=True, localize=True, light=True, shadows=True, ui=True, record=False,
                train=False, smoke=True, moving=False, filter=True, depth=True, occlusion=0, scale=1.0, warmup=12.0, seconds=40.0)
    base.update(changes)
    return base


def breakdown():
    """One thing switched off at a time. The reference runs first and last to show how much the heat moved it."""
    return [
        step("base"),
        step("base_caminando", moving=True),
        step("sin_modelos", epoch=TODAY),
        step("sin_localizacion", localize=False),
        step("sin_luz", light=False),
        step("sin_sombras", shadows=False),
        step("con_oclusion", occlusion=1),
        step("sin_interfaz", ui=False),
        step("sin_filtro", filter=False),
        step("sin_textura_profundidad", depth=False),
        step("grabando", record=True),
        step("epoca_1950", epoch=Y1950),
        step("epoca_1950_con_tren", epoch=Y1950, train=True),
        step("tren_sin_humo", epoch=Y1950, train=True, smoke=False),
        step("buscando", align=False),
        step("solo_camara", align=False, localize=False, light=False, ui=False, filter=False, occlusion=0, epoch=TODAY),
        step("base_final"),
    ]


def endurance():
    """Ten minutes of the walk as the visitor gets it."""
    return [step("aguante_10_min", warmup=15.0, seconds=600.0)]


def smoke():
    """Every step for a few seconds, to see that the lab itself works."""
    return [dict(s, warmup=2.0, seconds=5.0) for s in breakdown()]


PLANS = {"desglose": breakdown, "aguante": endurance, "prueba": smoke}


def rows(matrix):
    return [float(v) for v in np.asarray(matrix).reshape(16)]


def campus_camera(entry):
    campus = np.array(entry["campus_world"]).reshape(4, 4)
    camera = np.array(entry["camara_world"]).reshape(4, 4)
    return np.linalg.inv(campus) @ camera


def prepare(args):
    walk, out = Path(args.recorrido), Path(args.salida)
    (out / "perf-lab").mkdir(parents=True, exist_ok=True)
    queries = []
    for line in (walk / "eventos.jsonl").read_text().splitlines():
        event = json.loads(line)
        if event["tipo"] != "consulta" or not event.get("consulta"):
            continue
        pgm = (walk / event["consulta"]).read_bytes()
        header = pgm.split(None, 4)
        if header[0] != b"P5" or (int(header[1]), int(header[2])) != (640, 480):
            sys.exit(f"Consulta inesperada: {event['consulta']}")
        name = Path(event["consulta"]).stem + ".raw"
        (out / "perf-lab" / name).write_bytes(pgm[-640 * 480:])
        framing = event.get("encuadre", "")
        query = dict(file=name, k=event["intrinsecos"], bounds=event["limites_imagen"],
                     profile=1 if "brill" in framing.lower() else 2 if "Contraste" in framing else 0)
        if event.get("alineado"):
            query["camera"] = rows(campus_camera(event))
        queries.append(query)
    view = json.loads((walk / "fotos" / args.foto / "vista.json").read_text())
    if not view["alineado"]:
        sys.exit("La foto de referencia debe estar alineada.")
    brightness = args.brillo if args.brillo else (1.0 if args.plan == "aguante" else 0.6)
    plan = dict(brightness=brightness, unplugged=not args.enchufado, verify=args.verificar, view=rows(campus_camera(view)),
                steps=PLANS[args.plan](), queries=queries)
    (out / "perf-lab.json").write_text(json.dumps(plan))
    total = sum(s["warmup"] + s["seconds"] for s in plan["steps"])
    print(f"{len(plan['steps'])} pasos, {len(queries)} consultas, {total / 60:.0f} min -> {out}")


def adb(args, *command):
    base = ["adb"] + (["-s", args.serial] if args.serial else [])
    return subprocess.run(base + list(command), check=True, capture_output=True, text=True).stdout


def send(args):
    out = Path(args.salida)
    adb(args, "shell", "mkdir", "-p", f"{FILES}/perf-lab")
    adb(args, "push", str(out / "perf-lab") + "/.", f"{FILES}/perf-lab/")
    adb(args, "push", str(out / "perf-lab.json"), f"{FILES}/perf-lab.json")
    print("Listo: la próxima vez que se abra la app DEV medirá sola.")


def fetch(args):
    Path(args.destino).mkdir(parents=True, exist_ok=True)
    print(adb(args, "pull", f"{FILES}/perf-lab-resultados/.", args.destino))


def number(value):
    try:
        return float(value)
    except ValueError:
        return float("nan")


def summarise(folder):
    folder = Path(folder)
    steps = {}
    with open(folder / "muestras.csv") as handle:
        for row in csv.DictReader(handle):
            if row["calentando"] == "0":
                steps.setdefault(row["nombre"], []).append(row)
    threads = {}
    if (folder / "hilos.csv").exists():
        with open(folder / "hilos.csv") as handle:
            for row in csv.DictReader(handle):
                threads.setdefault(row["nombre"], {}).setdefault(row["hilo"], []).append(number(row["cpu_pct"]))
    result = {}
    for name, samples in steps.items():
        column = lambda key: [number(r[key]) for r in samples if r.get(key, "") not in ("", "NaN")]
        mean = lambda key: statistics.fmean(column(key)) if column(key) else float("nan")
        amps = [abs(v) for v in column("corriente_ua")]
        # Android documents microamps; some phones report milliamps.
        unit = 1e-6 if amps and statistics.median(amps) > 20000 else 1e-3
        volts = mean("voltaje_mv") / 1000
        # The attempt columns count from the start of the step: the last row has the totals.
        last = samples[-1]
        attempts = int(number(last["intentos"]))
        seconds = number(last["t"]) - number(samples[0]["t"]) + 1.1
        frame_max = sorted(column("cuadro_max_ms"))
        top = sorted(((statistics.fmean(v), k) for k, v in threads.get(name, {}).items()), reverse=True)[:4]
        result[name] = dict(
            vatios=statistics.fmean(amps) * unit * volts if amps else float("nan"),
            enchufado=max(column("enchufado") or [0]),
            fps=mean("fps"),
            cuadro_p95=frame_max[int(.95 * (len(frame_max) - 1))] if frame_max else float("nan"),
            cpu_ms=mean("cpu_cuadro_ms"), gpu_ms=mean("gpu_cuadro_ms"), cpu_pct=mean("cpu_proceso_pct"),
            bateria_ini=column("bateria_c")[0], bateria_fin=column("bateria_c")[-1],
            estado=max(column("estado_termico")), margen=mean("margen_termico"),
            cur7=mean("cur7") / 1000, mb=mean("pss_mb"), seguimiento=mean("seguimiento"), mallas=mean("mallas_visibles"),
            intentos=attempts, por_min=attempts * 60 / seconds, intento_s=number(last["intento_ms"]) / 1000,
            emparejar_s=number(last["emparejar_ms"]) / 1000, aceptados=int(number(last["aceptados"])),
            hilos=", ".join(f"{k} {v:.0f}%" for v, k in top))
    return result


def table(args):
    before = summarise(args.resultados)
    after = summarise(args.despues) if args.despues else None
    if any(r["enchufado"] for r in before.values()):
        print("AVISO: hubo muestras con el cable conectado; la potencia no sirve.\n")
    if after is None:
        reference = before.get("base", {}).get("vatios")
        print("| Paso | W | Δ W | fps | peor cuadro p95 (ms) | CPU % | GPU ms | batería °C | estado | intento s | MB | mallas | ARCore |")
        print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for name, r in before.items():
            delta = f"{r['vatios'] - reference:+.2f}" if reference else "—"
            print(f"| {name} | {r['vatios']:.2f} | {delta} | {r['fps']:.0f} | {r['cuadro_p95']:.0f} | {r['cpu_pct']:.0f} "
                  f"| {r['gpu_ms']:.1f} | {r['bateria_ini']:.1f}→{r['bateria_fin']:.1f} | {r['estado']:.0f} "
                  f"| {r['intento_s']:.1f} | {r['mb']:.0f} | {r['mallas']:.0f} | {r['seguimiento']:.0%} |")
        print()
        for name, r in before.items():
            print(f"- {name}: {r['hilos']}")
    else:
        print("| Paso | W antes → después | fps | CPU % | GPU ms | intento s | consultas/min | °C al final | estado |")
        print("|---|---|---|---|---|---|---|---|---|")
        for name, r in before.items():
            a = after.get(name)
            if not a:
                continue
            pair = lambda key, fmt: f"{r[key]:{fmt}} → {a[key]:{fmt}}"
            print(f"| {name} | {pair('vatios', '.2f')} | {pair('fps', '.0f')} | {pair('cpu_pct', '.0f')} "
                  f"| {pair('gpu_ms', '.1f')} | {pair('intento_s', '.1f')} | {pair('por_min', '.0f')} | {pair('bateria_fin', '.1f')} "
                  f"| {pair('estado', '.0f')} |")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("preparar")
    p.add_argument("recorrido")
    p.add_argument("--foto", default="00089")
    p.add_argument("--plan", choices=list(PLANS), default="desglose")
    p.add_argument("--salida", default="Builds/Optimizacion/lab")
    p.add_argument("--brillo", type=float)
    p.add_argument("--enchufado", action="store_true", help="solo para probar el laboratorio: la potencia no sirve")
    p.add_argument("--verificar", action="store_true",
                   help="no mide: pasa las consultas por el motor y guarda verificacion.jsonl")
    p = commands.add_parser("enviar")
    p.add_argument("--salida", default="Builds/Optimizacion/lab")
    p.add_argument("--serial")
    p = commands.add_parser("bajar")
    p.add_argument("destino")
    p.add_argument("--serial")
    p = commands.add_parser("tabla")
    p.add_argument("resultados")
    p.add_argument("despues", nargs="?")
    args = parser.parse_args()
    {"preparar": prepare, "enviar": send, "bajar": fetch, "tabla": table}[args.command](args)


if __name__ == "__main__":
    main()
