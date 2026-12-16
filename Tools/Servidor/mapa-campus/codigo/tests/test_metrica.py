import json
import os
import shutil
import sys

import numpy as np
import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
from ancora_mapa import colmap_io, metrica  # noqa: E402
import synth_colmap as sc  # noqa: E402

CONTROL = os.path.join(HERE, "..", "..", "control", "marcas.json")
COLMAP_MAC = ("/private/tmp/claude-501/-Users-gael-Documents-GitHub-AncoRA/b59f7575-27d5-4b88-81cb-1d5409ebb8fc/"
              "scratchpad/colmap-mac/bin/colmap")
if not os.environ.get("ANCORA_COLMAP") and not shutil.which("colmap") and os.path.isfile(COLMAP_MAC):
    os.environ["ANCORA_COLMAP"] = COLMAP_MAC
HAVE_COLMAP = bool(os.environ.get("ANCORA_COLMAP") or shutil.which("colmap"))


def _run(tmp_path, ds, **kw):
    out = str(tmp_path / "corridas" / "prueba")
    return metrica.evaluate(ds["modelo"], ds["detecciones"], CONTROL, ds["catalogo"], out, corrida="prueba",
                            sin_modelo_metrico=kw.pop("sin_modelo_metrico", True), **kw), out


def _pair(m, a, b):
    return next(p for p in m["pares"] if p["a"] == a and p["b"] == b)


def test_control_file_is_consistent():
    c = metrica.load_control(CONTROL)
    assert c["ids"] == list(range(12)) and c["lado_mm"] == 160
    roles = {(p["a"], p["b"]): p["rol"] for p in c["pares"]}
    assert roles[(4, 5)] == roles[(6, 7)] == roles[(8, 11)] == "ajuste"
    assert roles[(0, 1)] == roles[(2, 3)] == roles[(8, 10)] == roles[(9, 11)] == "comprobacion"
    assert sum(r == "informativo" for r in roles.values()) == 3


def test_synthetic_recovers_scale_and_checks(tmp_path):
    ds = sc.build(tmp_path, model_scale=0.37, noise_px=0.3)
    m, out = _run(tmp_path, ds)
    assert m["estado"] == "ok"
    assert abs(m["escala"]["factor"] * 0.37 - 1.0) < 0.003          # model was deliberately scaled by 0.37
    assert m["escala"]["n_pares_ajuste"] == 3 and m["escala"]["residuo_rel_pct"] < 0.3
    for a, b, tol in [(0, 1, 0.5), (2, 3, 0.5), (8, 10, 0.5), (9, 11, 0.5)]:
        p = _pair(m, a, b)
        assert p["rol"] == "comprobacion" and abs(p["error_pct"]) < tol, p
    for a, b in [(8, 9), (9, 10), (10, 11)]:
        assert abs(_pair(m, a, b)["error_pct"]) < 1.0
    ln = m["linea27"]
    assert len(ln["tramos_m"]) == 3 and all(abs(t - 9.0) < 0.05 for t in ln["tramos_m"]) and abs(ln["razon_27_vs_suma"] - 1.0) < 0.002
    lm = m["escala"]["lado_marca_m"]
    assert abs(lm["mediana"] - 0.160) < 0.003 and lm["n"] == 12
    for mid in range(12):
        mk = m["marcas"][str(mid)]
        assert mk["vistas"] >= 3 and mk["reproyeccion_px"] < 1.0 and mk["planitud_m"] < 0.005
    # schema keys that elegir/informe read
    for k in ("corrida", "estado", "fotos_catalogo", "registradas", "reproyeccion_px", "puntos3d", "track_medio", "obs_por_imagen",
              "escala", "marcas", "pares", "linea27", "georef"):
        assert k in m
    assert m["registradas"]["mayor"] == ds["n_images"] and m["registradas"]["por_camara"]["tel"]["registradas"] == ds["n_images"]
    assert m["puntos3d"] == 50 and abs(m["reproyeccion_px"] - 0.5) < 1e-6 and m["track_medio"] == 3.0
    assert m["georef"]["usado"] is False and m["marco"].startswith("modelo escalado")
    # files
    saved = json.load(open(os.path.join(out, "metricas.json")))
    assert saved["escala"]["factor"] == m["escala"]["factor"]
    m3 = json.load(open(os.path.join(out, "marcas3d.json")))
    assert set(m3["marcas"]) == {str(i) for i in range(12)}
    v = np.array(m3["marcas"]["4"]["vertices"])
    assert abs(np.linalg.norm(v[0] - v[1]) - 0.16) < 0.003 and abs(np.linalg.norm(v[1] - v[2]) - 0.16) < 0.003


def test_corner_order_survives_triangulation(tmp_path):
    # vertex k of the 3D mark must be the same physical corner (corner 0 top-left): compare to the true geometry in the model frame
    ds = sc.build(tmp_path, model_scale=0.5, noise_px=0.2)
    m, out = _run(tmp_path, ds)
    f = m["escala"]["factor"]
    mat = np.array(m["transformacion_3x4"])
    m3 = json.load(open(os.path.join(out, "marcas3d.json")))
    v = np.array(m3["marcas"]["6"]["vertices"])
    # in the true frame (x east, z up) corner 0 is at +x,+z and corner 2 at -x,-z relative to the centre; the model frame is rotated,
    # so check through the known rotation: model = 0.5 R0 true + t0 -> final = mat @ model
    true_v = sc.mark_vertices(6)
    model_v = 0.5 * (ds["r0"] @ true_v.T).T + ds["t0"]
    expected = (mat[:, :3] @ model_v.T).T + mat[:, 3]
    assert np.abs(v - expected).max() < 0.01


def test_few_views_and_missing_mark(tmp_path):
    # mark 3: no detections at all; mark 5: only 2 views (below the minimum of 3); mark 11 (ajuste 8-11) keeps its views
    ds = sc.build(tmp_path, drop_marks=(3,), few_views={5: 2})
    m, out = _run(tmp_path, ds)
    assert m["estado"] == "ok"
    assert m["marcas"]["3"]["estado"].startswith("sin vistas") and "estado" in m["marcas"]["5"] and m["marcas"]["5"]["estado"] != "ok"
    p23 = _pair(m, 2, 3)
    assert p23["medida_m"] is None and "motivo" in p23
    assert _pair(m, 4, 5)["medida_m"] is None
    assert m["escala"]["n_pares_ajuste"] == 2 and abs(m["escala"]["factor"] * 0.37 - 1) < 0.003
    assert os.path.isfile(os.path.join(out, "marcas3d.json")) and "3" not in json.load(open(os.path.join(out, "marcas3d.json")))["marcas"]


def test_no_adjustment_pairs_still_writes_everything(tmp_path):
    ds = sc.build(tmp_path, drop_marks=(4, 6, 8))
    m, out = _run(tmp_path, ds)
    assert m["estado"] == "sin marcas suficientes"
    assert m["escala"]["factor"] is None and m["escala"]["n_pares_ajuste"] == 0
    assert m["registradas"]["mayor"] == ds["n_images"]
    assert os.path.isfile(os.path.join(out, "metricas.json")) and os.path.isfile(os.path.join(out, "marcas3d.json"))
    # comparison pairs are still reported, in model units (factor 1)
    assert _pair(m, 0, 1)["medida_m"] is not None


def test_no_detections_file_and_empty_detections(tmp_path):
    ds = sc.build(tmp_path)
    out = str(tmp_path / "o1")
    m = metrica.evaluate(ds["modelo"], str(tmp_path / "no-existe.json"), CONTROL, ds["catalogo"], out, sin_modelo_metrico=True)
    assert m["estado"] == "sin marcas suficientes" and os.path.isfile(os.path.join(out, "metricas.json"))
    (tmp_path / "vacio.json").write_text("{}")
    m = metrica.evaluate(ds["modelo"], str(tmp_path / "vacio.json"), CONTROL, ds["catalogo"], str(tmp_path / "o2"), sin_modelo_metrico=True)
    assert m["estado"] == "sin marcas suficientes"


def test_unreadable_model_does_not_crash(tmp_path):
    ds = sc.build(tmp_path)
    os.remove(os.path.join(ds["modelo"], "images.txt"))    # no images.txt and no .bin: reading fails
    m, out = _run(tmp_path, ds)
    assert m["estado"].startswith("modelo ilegible") and os.path.isfile(os.path.join(out, "metricas.json"))


def test_gross_outlier_view_is_rejected(tmp_path):
    ds = sc.build(tmp_path, outlier_view=6)
    m, _ = _run(tmp_path, ds)
    assert m["marcas"]["6"]["reproyeccion_px"] < 1.0 and abs(_pair(m, 6, 7)["error_pct"]) < 0.5


def test_georeference_with_drone_gps(tmp_path):
    ds = sc.build(tmp_path, with_drone=True)
    m, out = _run(tmp_path, ds)
    g = m["georef"]
    assert g["usado"] and g["n_imagenes_gps"] == 60 and m["marco"] == "enu"
    assert abs(g["residuo_h_mediana_m"]) < 3.0
    assert set(g["por_vuelo"]) == {"dron"} and abs(g["escala_libre_vs_fijada"] - 1.0) < 0.05
    # marks land near their true ENU position (the GPS has a 3,-2 m bias and 20 % outliers, so a few metres of tolerance)
    m3 = json.load(open(os.path.join(out, "marcas3d.json")))
    for mid in (4, 8, 11):
        true_c = np.array([sc.CENTERS[mid][0], 0.0, sc.CENTERS[mid][1]])
        got = np.array(m3["marcas"][str(mid)]["centro"])
        assert np.linalg.norm(got[:2] - true_c[:2]) < 6.0, (mid, got, true_c)
    # distances do not depend on the georeference
    assert abs(_pair(m, 8, 11)["medida_m"] - 27.0) < 0.05


def test_scale_from_gps_when_there_are_no_marks(tmp_path):
    ds = sc.build(tmp_path, with_drone=True, drop_marks=tuple(sc.CENTERS))
    m, _ = _run(tmp_path, ds)
    assert m["estado"] == "sin marcas suficientes" and m["georef"]["usado"]
    assert m["escala"]["fuente"].startswith("gps") and abs(m["escala"]["factor"] * 0.37 - 1.0) < 0.03


@pytest.mark.skipif(not HAVE_COLMAP, reason="no hay binario de COLMAP")
def test_metric_model_is_written(tmp_path):
    ds = sc.build(tmp_path, with_drone=True)
    m, out = _run(tmp_path, ds, sin_modelo_metrico=False)
    d = os.path.join(out, "modelo-metrico")
    for f in ("cameras.bin", "images.bin", "points3D.bin", "cameras.txt", "images.txt", "points3D.txt", "puntos.ply"):
        assert os.path.isfile(os.path.join(d, f)), f
    mat = np.array(m["transformacion_3x4"])
    mm = colmap_io.read_model(d, with_points2d=False)
    by_name = {im.name: im for im in mm.images.values()}
    mark = json.load(open(os.path.join(out, "marcas3d.json")))["marcas"]["4"]
    for nm, c_model in list(ds["cams_model"].items())[:10]:
        exp = mat[:, :3] @ c_model + mat[:, 3]
        assert np.linalg.norm(by_name[nm].center() - exp) < 1e-3
    # the transformed model keeps the camera geometry: the mark seen from its first camera is where marcas3d says (sanity on side length)
    v = np.array(mark["vertices"])
    assert abs(np.linalg.norm(v[0] - v[1]) - 0.16) < 0.005
    # the transformed model is metric: cameras of the same wall keep their real separations (mark 4 views are within ~8 m of each other)
    cs = np.array([im.center() for nm, im in by_name.items() if nm in list(ds["cams_model"])[:5]])
    assert np.linalg.norm(cs.max(0) - cs.min(0)) < 12.0
