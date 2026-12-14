"""Fast tests of the learned-feature modules (no GPU, no weights, no COLMAP needed)."""
import hashlib
import os
import sqlite3
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ancora_mapa import colmap_base, emparejar, extraer, pesos, retrieval, roma  # noqa: E402
from ancora_mapa.aprendidos_comun import leer_pares  # noqa: E402


# ---------------------------------------------------------------- pesos

def test_lock_real_bien_formado():
    e = pesos.leer_lock()
    nombres = {x["nombre"] for x in e}
    assert {"aliked-n16.pth", "disk-depth-save.pth", "aliked_lightglue.pth", "disk_lightglue.pth",
            "dinov2_vits14_pretrain.pth", "dinov2_vitl14_pretrain.pth", "roma_outdoor.pth"} <= nombres
    for x in e:
        assert len(x["sha256"]) == 64 and x["tamano"] > 0 and x["urls"] and x["licencia"]
        assert not any(p in x["licencia"] for p in ("SuperPoint", "NC", "CC BY-NC"))


def test_descargar_verifica_sha(tmp_path):
    origen = tmp_path / "w.bin"
    origen.write_bytes(b"hola pesos" * 100)
    sha = hashlib.sha256(origen.read_bytes()).hexdigest()
    lock = tmp_path / "t.lock"
    lock.write_text("w.bin | %s | %d | MIT | prueba | file://%s\n" % (sha, origen.stat().st_size, origen))
    dest = tmp_path / "dest"
    assert pesos.main(["descargar", "--destino", str(dest), "--lock", str(lock)]) == 0
    assert (dest / "w.bin").read_bytes() == origen.read_bytes()
    assert pesos.main(["descargar", "--destino", str(dest), "--lock", str(lock), "--verificar"]) == 0
    (dest / "w.bin").write_bytes(b"corrupto")
    assert pesos.main(["descargar", "--destino", str(dest), "--lock", str(lock), "--verificar"]) == 1
    # hash that does not match what the URL serves: abort, nothing left under the final name
    lock.write_text("w.bin | %s | %d | MIT | prueba | file://%s\n" % ("0" * 64, origen.stat().st_size, origen))
    dest2 = tmp_path / "dest2"
    assert pesos.main(["descargar", "--destino", str(dest2), "--lock", str(lock)]) == 1
    assert not (dest2 / "w.bin").exists()


def test_ruta_peso_faltante(tmp_path):
    with pytest.raises(FileNotFoundError):
        pesos.ruta_peso("nada.pth", str(tmp_path))


# ---------------------------------------------------------------- coordinates

def test_convencion_colmap():
    # centre of the first pixel of the resized image is (0, 0) in kornia, (0.5, 0.5) in COLMAP; a 2400->4096 resize scales corners
    kp = np.array([[0.0, 0.0], [2399.0, 1799.0]], np.float32)
    out = extraer.a_colmap(kp, (4096, 3072), (2400, 1800))
    s = 4096 / 2400
    assert np.allclose(out[0], [0.5 * s, 0.5 * s], atol=1e-4)
    assert np.allclose(out[1], [2399.5 * s, 1799.5 * (3072 / 1800)], atol=1e-3)
    assert extraer.tamano_red(4096, 3072, 2400) == (2400, 1800)
    assert extraer.tamano_red(800, 600, 2400) == (800, 600)  # never upscaled


# ---------------------------------------------------------------- retrieval pairs

def _catalogo_sintetico():
    cat = []
    for k in range(20):
        cat.append({"imagen": "15t/a%02d.jpg" % k, "camara": "15t", "sesion": "s1", "orden": str(k), "lat": "", "lon": ""})
    for k in range(10):
        cat.append({"imagen": "s25/b%02d.jpg" % k, "camara": "s25", "sesion": "s2", "orden": str(k), "lat": "", "lon": ""})
    for k in range(10):
        cat.append({"imagen": "dron1111/d%02d.jpg" % k, "camara": "dron1111", "sesion": "s3", "orden": str(k),
                    "lat": "%.6f" % (-23.68 + k * 1e-4), "lon": "-70.41"})  # ~11 m apart
    for k in range(5):
        cat.append({"imagen": "dron1028/e%02d.jpg" % k, "camara": "dron1028", "sesion": "s4", "orden": str(k),
                    "lat": "%.6f" % (-23.68 + k * 1e-3), "lon": "-70.41"})  # ~111 m apart
    return cat


def test_construir_pares():
    cat = _catalogo_sintetico()
    rng = np.random.default_rng(0)
    d = rng.normal(size=(len(cat), 16)).astype(np.float32)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    sim = d @ d.T
    cfg = dict(retrieval.DEFECTOS, vecinos=2, ventana_tiempo=1, pares_dron_telefono=2, pares_dron_dron=2, pares_por_marca=3)
    det = {"15t/a01.jpg": [{"id": 4}], "s25/b01.jpg": [{"id": 4}], "15t/a09.jpg": [{"id": 4}], "s25/b05.jpg": [{"id": 4}],
           "15t/a02.jpg": [{"id": 17}], "s25/b02.jpg": [{"id": 17}]}  # id 17 = false positive, ignored
    todos, tipos = retrieval.construir_pares(cat, sim, cfg, det)
    assert todos == sorted(set(todos)) and all(i < j for i, j in todos)
    idx = {r["imagen"]: i for i, r in enumerate(cat)}
    assert (idx["15t/a00.jpg"], idx["15t/a01.jpg"]) in tipos["tiempo"]
    assert (idx["15t/a00.jpg"], idx["15t/a02.jpg"]) not in tipos["tiempo"]
    # drone GPS: 11 m apart -> neighbours; 111 m apart (dron1028) -> none among themselves
    assert (idx["dron1111/d00.jpg"], idx["dron1111/d05.jpg"]) in tipos["gps"]
    assert not any(cat[i]["camara"] == "dron1028" and cat[j]["camara"] == "dron1028" for i, j in tipos["gps"])
    assert all((cat[i]["camara"].startswith("dron")) != (cat[j]["camara"].startswith("dron")) for i, j in tipos["dron_tel"])
    assert len(tipos["dron_tel"]) >= 20  # every phone photo gets 2 drone photos
    assert all({cat[i]["camara"], cat[j]["camara"]} == {"dron1028", "dron1111"} for i, j in tipos["dron_epocas"])
    assert 0 < len(tipos["marcas"]) <= 3
    assert all(cat[i]["camara"] != cat[j]["camara"] for i, j in tipos["marcas"])  # cross-camera pairs first
    st = retrieval.estadisticas(cat, todos, tipos)
    assert st["n_pares"] == len(todos) and sum(st["por_camaras"].values()) == len(todos)


def test_tamano_dino_multiplo_14():
    assert retrieval.tamano_dino(4096, 3072, 448) == (448, 336)
    assert retrieval.tamano_dino(4096, 2304, 448) == (448, 252)


# ---------------------------------------------------------------- emparejar (fake model) + resume

class _Falso:
    def __init__(self):
        self.llamadas = 0

    def comprobar_fp16(self, *a):
        pass

    def emparejar(self, fa, fb, mp=None):
        self.llamadas += 1
        n = min(len(fa[0]), len(fb[0]), 5)
        idx = np.stack([np.arange(n), np.arange(n)], 1)
        return idx, np.linspace(0.5, 0.9, n).astype(np.float32)


def test_emparejar_reanuda(tmp_path, monkeypatch):
    import h5py
    f = tmp_path / "f.h5"
    nombres = ["15t/%d.jpg" % i for i in range(6)]
    with h5py.File(f, "w") as h:
        for n in nombres:
            extraer.escribir_imagen(h, n, np.random.rand(30, 2).astype(np.float32) * 100, np.random.rand(30, 128), np.ones(30), (100, 80), (100, 80))
    pares = tmp_path / "p.txt"
    pares.write_text("\n".join("%s %s" % (a, b) for i, a in enumerate(nombres) for b in nombres[i + 1:]) + "\n")
    falso = _Falso()
    monkeypatch.setattr(emparejar, "Emparejador", lambda *a, **k: falso)
    out = tmp_path / "m.h5"
    args = ["correr", "--extractor", "aliked", "--features", str(f), "--pares", str(pares), "--salida", str(out), "--dispositivo", "cpu", "--bloque", "4"]
    assert emparejar.main(args) == 0 and falso.llamadas == 15
    assert emparejar.main(args) == 0 and falso.llamadas == 15  # nothing redone
    m = emparejar.MatchesH5(str(out))
    assert len(m.pares) == 15 and m.n.sum() == 75
    a, b = m.par(0)
    assert a == nombres[0] and b == nombres[1]
    idx, conf = m.get(14)
    assert idx.shape == (5, 2) and conf.shape == (5,)
    m.close()
    # simulate a kill after 8 pairs: reset the counters and make sure the rest is redone without duplicating
    with h5py.File(out, "a") as h:
        h.attrs["n_hechos"] = 8
        h.attrs["n_filas"] = 40
        h["n_matches"][8:] = 0
    falso.llamadas = 0
    assert emparejar.main(args) == 0 and falso.llamadas == 7
    m = emparejar.MatchesH5(str(out))
    assert m.n.sum() == 75 and m.offsets[-1] == 75
    m.close()


# ---------------------------------------------------------------- colmap_base helpers

def test_lista_raw_y_pair_id(tmp_path):
    p = tmp_path / "raw.txt"
    colmap_base.escribir_lista_raw(str(p), [("a", "b", np.array([[0, 1], [2, 3]])), ("a", "c", np.zeros((0, 2), int))])
    assert p.read_text() == "a b\n0 1\n2 3\n\n"
    assert colmap_base.pair_id(1, 2) == colmap_base.pair_id(2, 1) == 2147483649


# ---------------------------------------------------------------- roma helpers

def test_cuantizar_y_uno_a_uno():
    xy = np.array([[10.1, 10.2], [10.9, 10.4], [50.0, 50.0]], np.float32)
    c = roma.cuantizar({"x": [xy]}, 3.0, 100)
    pts, keys = c["x"]
    assert len(pts) == 2  # the first two share a 3 px cell
    idx = roma.indices_en(keys, roma.clave_celda(xy, 3.0))
    assert idx[0] == idx[1] != idx[2] and (idx >= 0).all()
    assert roma.indices_en(keys, roma.clave_celda(np.array([[200.0, 200.0]]), 3.0))[0] == -1
    ia, ib, cert = np.array([0, 0, 1]), np.array([5, 6, 6]), np.array([0.2, 0.9, 0.5])
    m = roma.uno_a_uno(ia, ib, cert)
    assert sorted(map(tuple, m.tolist())) == [(0, 6)]  # keypoint 0 keeps its best match; (1,6) loses 6 to it
    c2 = roma.cuantizar({"y": [np.random.rand(500, 2) * 1000]}, 3.0, 10)
    assert len(c2["y"][0]) == 10


def test_seleccionar_pares(tmp_path):
    db = tmp_path / "d.db"
    con = sqlite3.connect(db)
    con.execute("create table images(image_id integer, name text)")
    con.execute("create table matches(pair_id integer, rows integer, cols integer, data blob)")
    con.execute("create table two_view_geometries(pair_id integer, rows integer)")
    nombres = ["15t/a.jpg", "15t/b.jpg", "15t/c.jpg", "dron1111/d.jpg"]
    for i, n in enumerate(nombres, 1):
        con.execute("insert into images values(?,?)", (i, n))
    pid = colmap_base.pair_id
    con.executemany("insert into matches values(?,?,2,null)", [(pid(1, 2), 50), (pid(1, 3), 5), (pid(2, 3), 80), (pid(1, 4), 0)])
    con.executemany("insert into two_view_geometries values(?,?)", [(pid(1, 2), 20), (pid(2, 3), 500), (pid(1, 3), 0)])
    con.commit(); con.close()
    cat = [{"imagen": n, "camara": n.split("/")[0]} for n in nombres]
    pares = [("15t/a.jpg", "15t/b.jpg"), ("15t/a.jpg", "15t/c.jpg"), ("15t/b.jpg", "15t/c.jpg"), ("15t/a.jpg", "dron1111/d.jpg")]
    sel = roma.seleccionar_pares(str(db), pares, cat, dict(roma.DEFECTOS))
    assert [(a, b, m) for a, b, m in sel] == [("15t/a.jpg", "dron1111/d.jpg", "dron_tel"), ("15t/a.jpg", "15t/b.jpg", "debil")]
