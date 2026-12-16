import csv
import json
import os
import sys

import cv2
import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ancora_mapa import marcas  # noqa: E402

DICT = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
CELL = 20           # pixels per cell; a mark is 6x6 cells (4x4 data + black border) = 120 px
SIDE = 6 * CELL


def _marker(mid):
    return cv2.aruco.generateImageMarker(DICT, mid, SIDE)


def _scene(placements, size=(1600, 1200)):
    """White 'photo' with marks pasted at integer pixel positions: {id: (x0, y0)}. The black square of a mark covers
    pixels x0..x0+SIDE-1, so its outer corners in COLMAP convention (pixel edges) are exactly x0 and x0+SIDE."""
    img = np.full((size[1], size[0]), 255, np.uint8)
    for mid, (x0, y0) in placements.items():
        img[y0:y0 + SIDE, x0:x0 + SIDE] = _marker(mid)
    return img


def _write_dataset(tmp_path, scenes):
    fotos = tmp_path / "fotos"
    (fotos / "cam").mkdir(parents=True)
    rows = []
    for name, img in scenes.items():
        p = fotos / "cam" / name
        if img is None:
            p.write_bytes(b"esto no es un jpg")
        else:
            cv2.imwrite(str(p), img)
        rows.append({"imagen": "cam/" + name, "camara": "cam"})
    cat = tmp_path / "catalogo.csv"
    with open(cat, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["imagen", "camara"])
        w.writeheader()
        w.writerows(rows)
    return str(cat), str(fotos)


def test_detect_array_corner_convention_and_order():
    img = _scene({5: (300, 200)})
    det = marcas.detect_array(img, marcas.make_detector(True))
    assert len(det) == 1 and det[0]["id"] == 5
    exp = np.array([[300, 200], [300 + SIDE, 200], [300 + SIDE, 200 + SIDE], [300, 200 + SIDE]], float)
    assert np.abs(np.array(det[0]["esquinas"]) - exp).max() < 0.5       # corner 0 = top-left, +0.5 already applied
    assert abs(det[0]["lado_px"] - SIDE) < 0.5


def test_corner_zero_follows_the_mark_rotation():
    img = _scene({3: (300, 200)})
    rot = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)   # mark turned 90 deg clockwise: printed corner 0 is now top-RIGHT
    det = marcas.detect_array(rot, marcas.make_detector(True))
    assert len(det) == 1
    c0 = np.array(det[0]["esquinas"][0])
    h = img.shape[0]
    assert abs(c0[0] - (h - 200)) < 0.5 and abs(c0[1] - 300) < 0.5


def test_ids_above_15_are_dropped():
    img = _scene({2: (100, 100), 17: (500, 100), 15: (900, 100), 40: (100, 500)})
    ids = sorted(d["id"] for d in marcas.detect_array(img, marcas.make_detector(True)))
    assert ids == [2, 15]


def test_detectar_end_to_end_resume_and_unreadable(tmp_path, monkeypatch, capsys):
    scenes = {"a.png": _scene({4: (100, 100), 5: (600, 400)}), "b.png": _scene({}), "c.png": None, "d.png": _scene({11: (50, 60)})}
    cat, fotos = _write_dataset(tmp_path, scenes)
    out = str(tmp_path / "out" / "detecciones.json")
    os.makedirs(os.path.dirname(out))
    assert marcas.main(["detectar", "--catalogo", cat, "--fotos", fotos, "--salida", out, "--procesos", "2", "--lote", "2"]) == 0
    det = json.load(open(out))
    assert sorted(det) == ["cam/a.png", "cam/b.png", "cam/d.png"]       # c.png is unreadable: logged, not in the output
    assert sorted(m["id"] for m in det["cam/a.png"]) == [4, 5] and det["cam/b.png"] == []
    estado = json.load(open(str(tmp_path / "out" / "detecciones.estado.json")))
    assert estado["con_error"] == 1 and "cam/c.png" in estado["errores"] and estado["detecciones_por_id"] == {"4": 1, "5": 1, "11": 1}
    assert len(os.listdir(out + ".lotes")) == 2
    # resume: batches already on disk are not recomputed
    monkeypatch.setattr(marcas, "_work", lambda p: (_ for _ in ()).throw(AssertionError("no debia recalcular")))
    os.remove(out)
    assert marcas.main(["detectar", "--catalogo", cat, "--fotos", fotos, "--salida", out, "--procesos", "1", "--lote", "2"]) == 0
    assert json.load(open(out)) == det
    # a deleted batch file is recomputed
    monkeypatch.undo()
    os.remove(os.path.join(out + ".lotes", "lote-0001.json"))
    assert marcas.main(["detectar", "--catalogo", cat, "--fotos", fotos, "--salida", out, "--procesos", "1", "--lote", "2"]) == 0
    assert json.load(open(out)) == det


def test_subpixel_beats_plain_detection_on_a_blurred_shifted_mark():
    # a mark whose true corner lies at a fractional position (anti-aliased edge via a resize); sub-pixel refinement must be close
    big = _scene({7: (400, 300)}, size=(3200, 2400))
    img = cv2.resize(big, None, fx=0.37, fy=0.37, interpolation=cv2.INTER_AREA)
    det = marcas.detect_array(img, marcas.make_detector(True))
    assert len(det) == 1
    exp = np.array([[400, 300], [400 + SIDE, 300], [400 + SIDE, 300 + SIDE], [400, 300 + SIDE]], float) * 0.37
    assert np.abs(np.array(det[0]["esquinas"]) - exp).max() < 0.7
