"""REAL integration test: extraer -> pares -> emparejar -> colmap_base importar -> colmap mapper (CPU) on 10 real photos at 800 px.

Needs: the weights (ANCORA_PESOS), COLMAP (ANCORA_COLMAP or PATH), and the real photos
(ANCORA_FOTOS_PRUEBA = folder with .jpg, default ~/Downloads/Capturas 11 de noviembre/ordenado/15t/TEO/cerca). Skipped when missing.
Validates the coordinate convention (+0.5) and the import format: COLMAP must register the photos with a small reprojection error.
"""
import csv
import itertools
import os
import shutil
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ancora_mapa import colmap_base, colmap_io, emparejar, extraer, pesos  # noqa: E402

FOTOS = os.environ.get("ANCORA_FOTOS_PRUEBA") or os.path.expanduser("~/Downloads/Capturas 11 de noviembre/ordenado/15t/TEO/cerca")
PESOS = os.environ.get("ANCORA_PESOS", "")
NECESARIOS = ["aliked-n16.pth", "aliked_lightglue.pth", "disk-depth-save.pth", "disk_lightglue.pth"]


def _hay_todo():
    if not (os.path.isdir(FOTOS) and PESOS and shutil.which(colmap_io.colmap_bin()) or os.path.isfile(colmap_io.colmap_bin())):
        return False
    return all(os.path.isfile(os.path.join(PESOS, n)) for n in NECESARIOS)


pytestmark = pytest.mark.skipif(not _hay_todo(), reason="faltan pesos, COLMAP o fotos reales de prueba")


@pytest.fixture(scope="module")
def datos(tmp_path_factory):
    from PIL import Image
    raiz = tmp_path_factory.mktemp("integ")
    os.makedirs(raiz / "fotos" / "15t")
    nombres = []
    for k, f in enumerate(sorted(x for x in os.listdir(FOTOS) if x.lower().endswith(".jpg"))[:10]):
        im = Image.open(os.path.join(FOTOS, f))
        w, h = im.size
        s = 800.0 / max(w, h)
        n = "TEO__cerca__" + f
        im.resize((round(w * s), round(h * s)), Image.LANCZOS).save(raiz / "fotos" / "15t" / n, quality=95, exif=im.info.get("exif", b""))
        nombres.append("15t/" + n)
    cols = ["imagen", "camara", "edificio", "clase", "sesion", "orden", "t", "lat", "lon", "alt", "ancho", "alto", "sha256", "origen", "revisar"]
    with open(raiz / "catalogo.csv", "w", newline="") as o:
        w = csv.DictWriter(o, fieldnames=cols)
        w.writeheader()
        for k, n in enumerate(nombres):
            w.writerow({"imagen": n, "camara": "15t", "edificio": "TEO", "clase": "cerca", "sesion": "s1", "orden": k, "t": 2 * k})
    with open(raiz / "pares.txt", "w") as o:
        o.write("\n".join("%s %s" % p for p in itertools.combinations(nombres, 2)) + "\n")
    return raiz, nombres


def _correr_extractor(datos, nombre):
    raiz, nombres = datos
    out = raiz / nombre
    assert extraer.main(["correr", "--extractor", nombre, "--catalogo", str(raiz / "catalogo.csv"), "--fotos", str(raiz / "fotos"),
                         "--salida", str(out / "features.h5"), "--dispositivo", "cpu", "--pesos", PESOS]) == 0
    assert emparejar.main(["correr", "--extractor", nombre, "--features", str(out / "features.h5"), "--pares", str(raiz / "pares.txt"),
                           "--salida", str(out / "matches.h5"), "--dispositivo", "cpu", "--pesos", PESOS]) == 0
    assert colmap_base.main(["importar", "--run", nombre, "--features", str(out / "features.h5"), "--matches", str(out / "matches.h5"),
                             "--catalogo", str(raiz / "catalogo.csv"), "--fotos", str(raiz / "fotos"), "--db", str(out / "database.db")]) == 0
    sp = out / "sparse"
    os.makedirs(sp, exist_ok=True)
    colmap_io.run_colmap(["mapper", "--database_path", out / "database.db", "--image_path", raiz / "fotos", "--output_path", sp], log_path=str(out / "mapper.log"))
    mayor = colmap_io.largest_submodel(str(sp))
    assert mayor is not None
    m = colmap_io.read_model(mayor)
    # mean reprojection error from the model's own points
    err = np.mean([p.error for p in m.points3D.values()])
    return m, err


def test_aliked_registra_y_reproyecta_bien(datos):
    m, err = _correr_extractor(datos, "aliked")
    print("ALIKED: registradas %d/10, puntos 3D %d, error medio %.3f px" % (len(m.images), len(m.points3D), err))
    assert len(m.images) >= 9
    assert err < 1.5
    assert len(m.cameras) == 1


def test_disk_registra_y_reproyecta_bien(datos):
    m, err = _correr_extractor(datos, "disk")
    print("DISK: registradas %d/10, puntos 3D %d, error medio %.3f px" % (len(m.images), len(m.points3D), err))
    assert len(m.images) >= 9
    assert err < 1.5


def test_convencion_mas_medio_consistente_entre_escalas(datos):
    """Same photo seen at 800 px and (up-sampled 2x) at 1600 px: after mapping both to COLMAP coordinates of the 800 px photo, matched keypoints
    must coincide (median offset ~0). Without the +0.5 pixel-centre convention the offset would be 0.5 - 0.5/2 = 0.25 px in x and y."""
    import cv2
    import torch
    from ancora_mapa.aprendidos_comun import abrir_rgb
    raiz, nombres = datos
    img = abrir_rgb(str(raiz / "fotos" / "15t" / nombres[0].split("/")[1]))
    h, w = img.shape[:2]
    big = cv2.resize(img, (w * 2, h * 2), interpolation=cv2.INTER_LINEAR)
    e = extraer.Extractor("aliked", torch.device("cpu"), dict(extraer.DEFECTOS["aliked"], max_keypoints=3000), PESOS)
    ka, da, _ = e(img)
    kb, db, _ = e(big)
    A = extraer.a_colmap(ka, (w, h), (w, h))
    B = extraer.a_colmap(kb, (w, h), (w * 2, h * 2))
    sim = da @ db.T
    i = np.argmax(sim, 1)
    j = np.argmax(sim, 0)
    mutuos = [(a, b) for a, b in enumerate(i) if j[b] == a and sim[a, b] > 0.8]
    assert len(mutuos) > 30
    off = np.array([B[b] - A[a] for a, b in mutuos])
    med = np.median(off, 0)
    print("offset mediano entre escalas (x, y) = %.3f, %.3f px con %d correspondencias" % (med[0], med[1], len(mutuos)))
    assert np.all(np.abs(med) < 0.15)
