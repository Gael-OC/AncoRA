"""Tests of `elegir` with synthetic metricas.json / pseudo.json (no COLMAP, no GPU)."""
import csv
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ancora_mapa import colmap_io, elegir  # noqa: E402


def metricas(run, pct=95.0, reproy=0.6, residuo=0.2, errs=(0.1, 0.2), estado="ok", n_cat=1000):
    pares = [{"a": 0, "b": 1, "nominal_m": 3.0, "medida_m": 3.0, "error_mm": 3.0, "error_pct": e, "rol": "comprobacion"} for e in errs]
    pares.append({"a": 4, "b": 5, "nominal_m": 3.0, "medida_m": 3.0, "error_mm": 1.0, "error_pct": 0.03, "rol": "ajuste"})
    return {"corrida": run, "estado": estado, "fotos_catalogo": n_cat,
            "registradas": {"mayor": int(pct * 10), "total": int(pct * 10), "pct_mayor": pct, "submodelos": {"0": int(pct * 10)},
                            "por_camara": {"15t": {"catalogo": 500, "registradas": 400}}},
            "reproyeccion_px": reproy, "puntos3d": 1000, "track_medio": 5.0,
            "escala": {"factor": 1.04, "n": 3, "residuo_rel_pct": residuo}, "pares": pares if errs else pares[-1:],
            "georef": {"n_imagenes_gps": 800, "residuo_h_mediana_m": 1.5, "similitud": {"escala": 1.0}}}


def pseudo(pct, med=0.05):
    return {"estado": "ok", "n_reservadas": 100, "n_ubicadas": int(pct), "pct_ubicadas": pct,
            "error_pos_m": {"mediana": med, "p90": 3 * med, "max": 10 * med}, "error_ang_grados": {"mediana": 0.1, "p90": 0.5, "max": 2}}


def write(folder, name, data):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, name), "w") as f:
        json.dump(data, f)


def write_txt_model(folder, n=4):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "cameras.txt"), "w") as f:
        f.write("# c\n1 SIMPLE_RADIAL 4000 3000 3000 2000 1500 0.0\n")
    with open(os.path.join(folder, "images.txt"), "w") as f:
        f.write("# i\n")
        for i in range(1, n + 1):
            f.write("%d 1 0 0 0 %d 0 0 1 15t/foto%d.jpg\n\n" % (i, i, i))
    with open(os.path.join(folder, "points3D.txt"), "w") as f:
        f.write("# p\n1 0 0 1 10 10 10 0.5 1 0\n")


def fake_convert(monkeypatch):
    calls = []

    def conv(src, dst, kind="BIN"):
        calls.append((os.path.basename(dst), kind))
        os.makedirs(dst if kind != "PLY" else os.path.dirname(dst), exist_ok=True)
        if kind == "PLY":
            open(dst, "w").write("ply\n")
    monkeypatch.setattr(colmap_io, "convert_model", conv)
    return calls


def build_runs(tmp_path):
    c = str(tmp_path / "corridas")
    # winner on score; also has marks
    write(c + "/sift-global", "metricas.json", metricas("sift-global", pct=90, errs=(0.3, 0.4)))
    write(c + "/sift-global", "pseudo.json", pseudo(90))
    write(c + "/sift-global", "marcas3d.json", {"marco": "enu", "marcas": {}})
    write_txt_model(c + "/sift-global/modelo-metrico")
    # better registered %, but NO comprobacion pairs -> may not win
    write(c + "/aliked-global", "metricas.json", metricas("aliked-global", pct=99, errs=(), estado="sin marcas suficientes"))
    write(c + "/aliked-global", "pseudo.json", pseudo(99, 0.01))
    write_txt_model(c + "/aliked-global/modelo-metrico")
    # run that never finished: empty folder
    os.makedirs(c + "/disk-global")
    # worse run with marks
    write(c + "/sift-incremental", "metricas.json", metricas("sift-incremental", pct=70, errs=(1.5, 1.8), residuo=0.9, reproy=1.5))
    # a stray file next to the runs must be ignored
    open(c + "/nota.txt", "w").write("x")
    return c


def test_ranking_and_export(tmp_path, monkeypatch):
    calls = fake_convert(monkeypatch)
    c = build_runs(tmp_path)
    cfg = {"elegir": {}, "origen_enu": {"lat0": -29.96, "lon0": -71.35}}
    cfgp = tmp_path / "campus.json"
    cfgp.write_text(json.dumps(cfg))
    final = str(tmp_path / "final")
    assert elegir.main(["correr", "--corridas", c, "--salida", final, "--config", str(cfgp)]) == 0
    rk = json.load(open(tmp_path / "ranking.json"))
    assert rk["elegida"] == "sift-global"
    tabla = {r["corrida"]: r for r in rk["tabla"]}
    assert set(tabla) == {"sift-global", "aliked-global", "disk-global", "sift-incremental"}
    assert tabla["aliked-global"]["puntaje"] > tabla["sift-global"]["puntaje"] - 20      # it scores well ...
    assert tabla["aliked-global"]["elegible"] is False and tabla["aliked-global"]["marcas_suficientes"] is False  # ... but cannot win
    assert tabla["disk-global"]["tiene_modelo"] is False and tabla["disk-global"]["estado"] == "sin resultados"
    assert abs(tabla["sift-global"]["error_comprobacion_pct"] - 0.35) < 1e-9
    assert "puntaje" in rk["formula"] and rk["advertencias"]
    for name in ("LEEME-final.txt", "camaras.csv", "metricas.json", "pseudo.json", "marcas3d.json", "ranking.json"):
        assert os.path.isfile(os.path.join(final, name)), name
    assert os.path.isfile(os.path.join(final, "modelo-metrico", "images.txt"))
    assert ("modelo-metrico", "BIN") in calls and ("puntos.ply", "PLY") in calls
    rows = list(csv.DictReader(open(os.path.join(final, "camaras.csv"))))
    assert len(rows) == 4 and rows[0]["camara"] == "15t" and float(rows[0]["x"]) == -1.0      # centre = -R^T t with t = (1, 0, 0)
    assert list(rows[0])[:2] == ["imagen", "camara"] and "qw" in rows[0]
    txt = open(os.path.join(final, "LEEME-final.txt"), encoding="utf-8").read()
    assert "sift-global" in txt and "ENU" in txt and "-29.96" in txt and "aliked-global" in txt


def test_unica_corrida_sin_marcas_gana(tmp_path, monkeypatch):
    fake_convert(monkeypatch)
    c = str(tmp_path / "corridas")
    write(c + "/aliked-global", "metricas.json", metricas("aliked-global", errs=(), estado="sin marcas suficientes"))
    write_txt_model(c + "/aliked-global/modelo-metrico")
    os.makedirs(c + "/sift-global")
    rk = elegir.elegir(c, str(tmp_path / "final"))
    assert rk["elegida"] == "aliked-global" and rk["advertencias"]
    assert "sin verificar" in open(tmp_path / "final" / "LEEME-final.txt", encoding="utf-8").read()


def test_nada_que_elegir(tmp_path):
    for c in (str(tmp_path / "no-existe"), str(tmp_path / "vacia")):
        os.makedirs(str(tmp_path / "vacia"), exist_ok=True)
        rk = elegir.elegir(c, str(tmp_path / "final"))
        assert rk["elegida"] is None and rk["tabla"] == []
        assert "No hay corrida elegida" in open(tmp_path / "final" / "LEEME-final.txt", encoding="utf-8").read()


def test_pesos_configurables(tmp_path, monkeypatch):
    fake_convert(monkeypatch)
    c = str(tmp_path / "corridas")
    write(c + "/a", "metricas.json", metricas("a", pct=95, errs=(1.9, 1.9)))      # more photos, worse marks
    write(c + "/b", "metricas.json", metricas("b", pct=60, errs=(0.05, 0.05)))
    write_txt_model(c + "/a/modelo-metrico")
    write_txt_model(c + "/b/modelo-metrico")
    assert elegir.elegir(c, str(tmp_path / "f1"))["elegida"] == "b"
    cfgp = tmp_path / "campus.json"
    cfgp.write_text(json.dumps({"elegir": {"pesos": {"registradas_mayor": 50, "error_comprobacion": 0.1}}}))
    assert elegir.elegir(c, str(tmp_path / "f2"), str(cfgp))["elegida"] == "a"


def test_metricas_rotas_no_fallan(tmp_path, monkeypatch):
    fake_convert(monkeypatch)
    c = str(tmp_path / "corridas")
    os.makedirs(c + "/x")
    open(c + "/x/metricas.json", "w").write("{no es json")
    write(c + "/y", "metricas.json", {"corrida": "y"})                             # almost no keys
    write(c + "/z", "metricas.json", {"estado": "modelo ilegible: boom"})
    rk = elegir.elegir(c, str(tmp_path / "final"))
    assert rk["elegida"] is None and len(rk["tabla"]) == 3
