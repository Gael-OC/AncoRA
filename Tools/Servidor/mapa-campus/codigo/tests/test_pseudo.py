"""Tests of `pseudo`: pure logic with synthetic models, plus a REAL small reconstruction (about 60 phone photos shrunk to 1200 px,
SIFT on CPU + exhaustive matcher + mapper of the Mac COLMAP) that validates the COLMAP 4.2.1 CLI commands used
(image_deleter -> point_triangulator -> image_registrator). The real part is skipped when COLMAP or the photos are not available.
The reconstruction is cached in $ANCORA_TEST_CACHE (default: the session scratchpad) so it is built only once."""
import csv
import json
import os
import shutil
import subprocess
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ancora_mapa import colmap_io, elegir, pseudo  # noqa: E402

PHOTOS = "/Users/gael/Downloads/Capturas 11 de noviembre/ordenado/15t/TEO/cerca"
COLMAP_MAC = ("/private/tmp/claude-501/-Users-gael-Documents-GitHub-AncoRA/c4169bf7-9ba3-4d38-8a09-3d9d1b7b766e/scratchpad/"
              "colmap-mac/bin/colmap")
CACHE = os.environ.get("ANCORA_TEST_CACHE") or ("/private/tmp/claude-501/-Users-gael--claude-spares-spare-uNZMhb/"
                                                "b59f7575-27d5-4b88-81cb-1d5409ebb8fc/scratchpad/cache-pseudo")
N_PHOTOS = 60


# ----------------------------------------------------------------------------- pure logic

def synth_model(n=30, seed=1):
    """Cameras on a circle looking at the origin; returns a colmap_io.Model."""
    rng = np.random.default_rng(seed)
    imgs = {}
    for i in range(n):
        a = 2 * np.pi * i / n
        c = np.array([5 * np.cos(a), 5 * np.sin(a), 1.0 + 0.1 * rng.normal()])
        fwd = -c / np.linalg.norm(c)
        right = np.cross(fwd, [0, 0, 1.0]); right /= np.linalg.norm(right)
        down = np.cross(fwd, right)
        rot = np.stack([right, down, fwd])
        imgs[i + 1] = colmap_io.Image(i + 1, colmap_io.rotmat_to_qvec(rot), -rot @ c, 1, "15t/f%02d.jpg" % i)
    return colmap_io.Model({}, imgs, {})


def shifted(model, drop=(), move=None, similarity=None):
    """Copy of the model with some images dropped and/or one moved (name -> offset of the centre) and an optional global similarity."""
    imgs = {}
    for k, im in model.images.items():
        if im.name in drop:
            continue
        c, rot = im.center(), im.R()
        if move and im.name in move:
            c = c + move[im.name]
        if similarity:
            s, q, t = similarity
            c, rot = s * q @ c + t, rot @ q.T
        imgs[k] = colmap_io.Image(k, colmap_io.rotmat_to_qvec(rot), -rot @ c, 1, im.name)
    return colmap_io.Model({}, imgs, {})


def test_holdout_is_deterministic_and_phone_only():
    names = ["15t/a%03d.jpg" % i for i in range(100)] + ["dron1111/d%03d.jpg" % i for i in range(50)]
    catalog = {n: {"imagen": n, "camara": n.split("/")[0], "sesion": "s%d" % (int(n[-7:-4]) // 25) if n.startswith("15t") else "d"}
               for n in names}
    cfg = dict(pseudo.DEFAULTS, semilla=7)
    a, b = pseudo.choose_holdout(names, catalog, cfg), pseudo.choose_holdout(names, catalog, cfg)
    assert a == b and not any(n.startswith("dron") for n in a)
    kinds = [v[0] for v in a.values()]
    assert kinds.count("pasada") == 50 and kinds.count("aleatoria") == 5        # two sessions of 25 + 5 % of the 100 phone photos
    assert {v[1] for v in a.values() if v[0] == "pasada"} <= {"s0", "s1", "s2", "s3"}
    other = pseudo.choose_holdout(names, catalog, dict(cfg, semilla=8))
    assert other != a
    assert pseudo.choose_holdout(["dron1111/x.jpg"], {}, cfg) == {}


def test_compare_gauge_drift_is_removed():
    orig = synth_model()
    held = {"15t/f03.jpg": ("aleatoria", ""), "15t/f10.jpg": ("pasada", "s1"), "15t/f20.jpg": ("aleatoria", "")}
    q = colmap_io.qvec_to_rotmat(np.array([0.99, 0.05, -0.08, 0.02]))
    sim = (1.3, q, np.array([2.0, -1.0, 0.5]))                                  # the re-registered model lives in another gauge
    # move expressed in the ORIGINAL frame, then the whole thing re-expressed in the new gauge
    reg = shifted(shifted(orig, drop=("15t/f20.jpg",), move={"15t/f03.jpg": np.array([0.3, 0, 0]), "15t/f10.jpg": np.array([0, 0.004, 0])}),
                  similarity=(1 / sim[0], q.T, -q.T @ sim[2] / sim[0]))
    rows, info = pseudo.compare(orig, reg, held, scale=2.0)
    by = {r["imagen"]: r for r in rows}
    assert info["alineacion"] == "similitud" and info["deriva_antes_m"] > 0.5 and info["deriva_despues_m"] < 1e-6
    assert by["15t/f20.jpg"]["ubicada"] is False and by["15t/f03.jpg"]["ubicada"] is True
    assert abs(by["15t/f03.jpg"]["error_pos_m"] - 0.6) < 1e-3                  # 0.3 model units * scale 2
    assert abs(by["15t/f10.jpg"]["error_pos_m"] - 0.008) < 1e-4
    assert by["15t/f03.jpg"]["error_ang_grados"] < 1e-3                       # pure translation: orientation unchanged
    res = pseudo.build_result(rows, info, {}, 2.0)
    assert res["n_reservadas"] == 3 and res["n_ubicadas"] == 2 and abs(res["pct_ubicadas"] - 66.67) < 0.01
    assert res["pct_bien"] == 33.33                      # f03 is off by 0.6 m (> umbral_pos 0.5)
    assert set(res["por_tipo"]) == {"aleatoria", "pasada"} and "15t" in res["por_camara"]


def test_rotation_error():
    orig = synth_model(8)
    held = {n.name: ("aleatoria", "") for n in list(orig.images.values())[:1]}
    im = list(orig.images.values())[0]
    rz = colmap_io.qvec_to_rotmat(np.array([np.cos(np.radians(2)), 0, 0, np.sin(np.radians(2))]))   # 4 degrees about z
    reg = colmap_io.Model({}, {**{k: v for k, v in orig.images.items() if k != im.id},
                               im.id: colmap_io.Image(im.id, colmap_io.rotmat_to_qvec(rz @ im.R()), im.tvec, 1, im.name)}, {})
    rows, _ = pseudo.compare(orig, reg, held)
    assert abs(rows[0]["error_ang_grados"] - 4.0) < 1e-3 and rows[0]["error_pos_m"] < 1e-6


def test_failure_does_not_break(tmp_path, monkeypatch):
    """A failing COLMAP (or a missing model) leaves pseudo.json with the reason and returns 0."""
    d = tmp_path / "m"
    d.mkdir()
    for name, body in (("cameras.txt", "1 SIMPLE_RADIAL 100 100 100 50 50 0\n"),
                       ("images.txt", "".join("%d 1 0 0 0 0 0 1 1 15t/f%d.jpg\n\n" % (i, i) for i in range(1, 21))),
                       ("points3D.txt", "")):
        (d / name).write_text(body)
    monkeypatch.setenv("ANCORA_COLMAP", "/no/existe/colmap")
    out = tmp_path / "corrida"
    assert pseudo.main(["evaluar", "--modelo", str(d), "--db", str(tmp_path / "x.db"), "--catalogo", "", "--salida", str(out)]) == 0
    res = json.load(open(out / "pseudo.json"))
    assert res["estado"] != "ok" and res["pct_ubicadas"] is None
    assert pseudo.main(["evaluar", "--modelo", str(tmp_path / "nada"), "--db", "x", "--salida", str(out), "--forzar"]) == 0
    assert json.load(open(out / "pseudo.json"))["estado"].startswith("error")
    # a model with no phone photos
    (d / "images.txt").write_text("1 1 0 0 0 0 0 1 1 dron1111/a.jpg\n\n")
    assert pseudo.main(["evaluar", "--modelo", str(d), "--db", "x", "--salida", str(out), "--forzar"]) == 0
    assert json.load(open(out / "pseudo.json"))["estado"].startswith("sin_reservadas")


# ----------------------------------------------------------------------------- real reconstruction (COLMAP CLI)

def _colmap():
    exe = os.environ.get("ANCORA_COLMAP") or COLMAP_MAC
    return exe if os.path.isfile(exe) else None


@pytest.fixture(scope="module")
def real(monkeypatch_module=None):
    exe = _colmap()
    if exe is None or not os.path.isdir(PHOTOS):
        pytest.skip("hace falta COLMAP de pruebas y las fotos de 15t/TEO/cerca")
    os.environ["ANCORA_COLMAP"] = exe
    from PIL import Image as PILImage
    root = os.path.join(CACHE, "real")
    fotos, db, models = (os.path.join(root, x) for x in ("fotos", "db.db", "modelos"))
    if not os.path.isfile(os.path.join(models, "0", "images.bin")):
        shutil.rmtree(root, ignore_errors=True)
        os.makedirs(os.path.join(fotos, "15t"))
        os.makedirs(models)
        for f in sorted(x for x in os.listdir(PHOTOS) if x.endswith(".jpg"))[:N_PHOTOS]:
            im = PILImage.open(os.path.join(PHOTOS, f))
            exif = im.info.get("exif")
            im.thumbnail((1200, 1200))
            im.save(os.path.join(fotos, "15t", f), quality=92, **({"exif": exif} if exif else {}))
        gpu0 = ["--FeatureExtraction.use_gpu", "0"]
        colmap_io.run_colmap(["feature_extractor", "--database_path", db, "--image_path", fotos, "--ImageReader.single_camera_per_folder", "1",
                              "--SiftExtraction.max_num_features", "4000"] + gpu0)
        colmap_io.run_colmap(["exhaustive_matcher", "--database_path", db, "--FeatureMatching.use_gpu", "0"])
        colmap_io.run_colmap(["mapper", "--database_path", db, "--image_path", fotos, "--output_path", models])
    model_dir = colmap_io.largest_submodel(models)
    n = len(colmap_io.read_model(model_dir, with_points2d=False).images)
    if n < 0.9 * N_PHOTOS:
        pytest.skip("la reconstruccion de prueba solo registro %d fotos" % n)
    catalog = os.path.join(root, "catalogo.csv")
    with open(catalog, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["imagen", "camara", "sesion"])
        for i, f in enumerate(sorted(os.listdir(os.path.join(fotos, "15t")))):
            w.writerow(["15t/" + f, "15t", "s%d" % (i // 10)])          # six "sessions" of 10 photos
    return {"modelo": model_dir, "db": db, "catalogo": catalog, "fotos": fotos, "n": n}


def spread(model_dir):
    c = np.array([im.center() for im in colmap_io.read_model(model_dir, with_points2d=False).images.values()])
    return float(np.median(np.linalg.norm(c - np.median(c, axis=0), axis=1)))


def test_real_random_holdout(real, tmp_path):
    cfg = tmp_path / "campus.json"
    cfg.write_text(json.dumps({"pseudo": {"fraccion": 0.1, "pasadas_enteras": 0, "semilla": 3}}))
    out = tmp_path / "corrida"
    assert pseudo.main(["evaluar", "--modelo", real["modelo"], "--db", real["db"], "--catalogo", real["catalogo"],
                        "--salida", str(out), "--config", str(cfg)]) == 0
    res = json.load(open(out / "pseudo.json"))
    assert res["estado"] == "ok", res
    assert res["n_reservadas"] == 6                      # ~10 % of the registered photos
    assert res["pct_ubicadas"] >= 80, res["pct_ubicadas"]
    sp = spread(real["modelo"])
    assert res["error_pos_m"]["max"] < 0.05 * sp, (res["error_pos_m"], sp)   # model units here: < 5 % of the camera spread
    assert res["error_ang_grados"]["max"] < 2.0
    assert res["alineacion"]["deriva_antes_m"] < 1e-3 * sp                    # the registrator keeps the other poses in place
    assert set(res["por_tipo"]) == {"aleatoria"} and "15t" in res["por_camara"]
    assert not (out / "pseudo-trabajo").exists()                              # temporary models cleaned up
    # re-running without --forzar does nothing; --escala multiplies the position errors
    before = os.path.getmtime(out / "pseudo.json")
    pseudo.main(["evaluar", "--modelo", real["modelo"], "--db", real["db"], "--catalogo", real["catalogo"], "--salida", str(out)])
    assert os.path.getmtime(out / "pseudo.json") == before
    out2 = tmp_path / "corrida2"
    pseudo.main(["evaluar", "--modelo", real["modelo"], "--db", real["db"], "--catalogo", real["catalogo"], "--salida", str(out2),
                 "--config", str(cfg), "--escala", "3", "--fotos", real["fotos"]])
    r2 = json.load(open(out2 / "pseudo.json"))
    assert abs(r2["error_pos_m"]["mediana"] - 3 * res["error_pos_m"]["mediana"]) < 5e-4 and r2["unidad_error"] == "m"


def test_real_whole_session_holdout(real, tmp_path):
    cfg = tmp_path / "campus.json"
    cfg.write_text(json.dumps({"pseudo": {"fraccion": 0.05, "pasadas_enteras": 1, "min_pasada": 5, "semilla": 5}}))
    out = tmp_path / "corrida"
    pseudo.main(["evaluar", "--modelo", real["modelo"], "--db", real["db"], "--catalogo", real["catalogo"],
                 "--salida", str(out), "--config", str(cfg)])
    res = json.load(open(out / "pseudo.json"))
    assert res["estado"] == "ok" and set(res["por_tipo"]) == {"aleatoria", "pasada"}
    assert res["por_tipo"]["pasada"]["n_reservadas"] >= 10
    assert res["n_ubicadas"] >= 0.5 * res["n_reservadas"]                      # a whole 20 s stretch is much harder than single photos
    if res["n_ubicadas"]:
        assert res["error_pos_m"]["p90"] < 0.1 * spread(real["modelo"])


def test_real_elegir_exports_binary_model(real, tmp_path):
    """`elegir` on a real BIN model: TXT copy, puntos.ply and camaras.csv through the real model_converter."""
    run = tmp_path / "corridas" / "sift-global"
    shutil.copytree(real["modelo"], run / "modelo-metrico")
    m = {"estado": "ok", "fotos_catalogo": real["n"], "registradas": {"mayor": real["n"], "total": real["n"], "pct_mayor": 100.0},
         "reproyeccion_px": 0.8, "escala": {"factor": 1.0, "residuo_rel_pct": 0.1},
         "pares": [{"a": 0, "b": 1, "rol": "comprobacion", "error_pct": 0.2, "error_mm": 6}, {"a": 2, "b": 3, "rol": "comprobacion", "error_pct": -0.4, "error_mm": -12}]}
    (run / "metricas.json").write_text(json.dumps(m))
    (run / "marcas3d.json").write_text("{}")
    (run / "pseudo.json").write_text(json.dumps({"estado": "ok", "pct_ubicadas": 90.0}))
    rk = elegir.elegir(str(tmp_path / "corridas"), str(tmp_path / "final"))
    fin = tmp_path / "final"
    assert rk["elegida"] == "sift-global" and not rk["notas_exportacion"], rk["notas_exportacion"]
    assert (fin / "modelo-metrico" / "images.bin").is_file() and (fin / "modelo-metrico-txt" / "images.txt").is_file()
    assert (fin / "puntos.ply").stat().st_size > 1000
    rows = list(csv.DictReader(open(fin / "camaras.csv")))
    assert len(rows) == real["n"] and rows[0]["camara"] == "15t"
    assert abs(rk["tabla"][0]["error_comprobacion_pct"] - 0.3) < 1e-9
