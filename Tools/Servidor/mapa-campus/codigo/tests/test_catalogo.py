import csv
import os
import sys

import pytest
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ancora_mapa import catalogo  # noqa: E402

CAMPOS = ["fuente", "edificio", "clase", "confianza", "hora", "archivo", "carpeta_origen", "destino",
          "pasada", "nitidez", "brillo", "revisar", "nota_pasada", "dist_centro_m", "alt_rel_m", "modelo"]


def make_jpg(ruta, size=(64, 48), make="Xiaomi", model="X1", dto="2026:11:11 12:00:00", gps=None, color=0):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    ex = Image.Exif()
    if make:
        ex[0x010F] = make
    if model:
        ex[0x0110] = model
    ex[0x0112] = 1
    ex[0x8769] = {0x9003: dto}
    if gps:
        lat, lon, alt = gps
        ex[0x8825] = {1: "S" if lat < 0 else "N", 2: (abs(int(lat)), 0.0, (abs(lat) - abs(int(lat))) * 3600),
                      3: "W" if lon < 0 else "E", 4: (abs(int(lon)), 0.0, (abs(lon) - abs(int(lon))) * 3600),
                      5: 0, 6: alt}
    Image.new("RGB", size, (color, 80, 120)).save(ruta, "JPEG", exif=ex)


def fila(fuente, edificio, clase, archivo, destino, hora, pasada, revisar=""):
    return {"fuente": fuente, "edificio": edificio, "clase": clase, "confianza": "alta", "hora": hora,
            "archivo": archivo, "carpeta_origen": "x", "destino": destino, "pasada": pasada, "nitidez": "100",
            "brillo": "100", "revisar": revisar, "nota_pasada": "", "dist_centro_m": "", "alt_rel_m": "",
            "modelo": ""}


@pytest.fixture
def datos(tmp_path):
    ordenado = tmp_path / "ordenado"
    viejas = tmp_path / "viejas"
    filas = []
    # 15t: 4 kept (one flagged blurry), one 'cara', one 'oscura'
    for i, (rev) in enumerate(["", "", "borrosa?", "", "cara", "oscura borrosa?"]):
        n = f"IMG_20261111_1200{i:02d}.jpg"
        make_jpg(str(ordenado / "15t/CB/cerca" / n), size=(64, 48), dto=f"2026:11:11 12:00:{i:02d}", color=i)
        filas.append(fila("15t", "CB", "cerca", n, "15t/CB/cerca", f"12:00:{i:02d}", "12:00:00-12:00:30", rev))
    # s25: same file names as 15t on purpose (different camera folder)
    for i in range(3):
        n = f"IMG_20261111_1200{i:02d}.jpg"
        make_jpg(str(ordenado / "s25/CB/cerca" / n), size=(60, 45), make="samsung", model="SM-S931B",
                 dto=f"2026:11:11 12:00:{i:02d}", color=10 + i)
        filas.append(fila("s25", "CB", "cerca", n, "s25/CB/cerca", f"12:00:{i:02d}", "12:00:00-12:00:30"))
    # johan: 2 with EXIF, 1 without Make/Model (name is a long number)
    for i in range(2):
        n = f"IMG_20261111_1210{i:02d}.jpg"
        make_jpg(str(ordenado / "johan-xiaomi/TEO/detalle-marcas" / n), size=(40, 30), make="Xiaomi",
                 model="25098RA98G", dto=f"2026:11:11 12:10:{i:02d}", color=30 + i)
        filas.append(fila("johan-xiaomi", "TEO", "detalle-marcas", n, "johan-xiaomi/TEO/detalle-marcas",
                          f"12:10:{i:02d}", "12:10:00-12:11:00"))
    n = "1794410117069.jpg"
    make_jpg(str(ordenado / "johan-xiaomi/TEO/detalle-marcas" / n), size=(40, 30), make=None, model=None,
             dto="2026:11:11 12:09:33", color=40)
    filas.append(fila("johan-xiaomi", "TEO", "detalle-marcas", n, "johan-xiaomi/TEO/detalle-marcas",
                      "12:09:33", "12:09:33-12:11:55"))
    # dron: 3 hand + 1 notes (excluded)
    for i in range(3):
        n = f"dji_fly_20261111_12170{i}_0{i}_timed.jpg"
        make_jpg(str(ordenado / "dron-mano/X1" / n), size=(64, 36), make="DJI", model="FC9313",
                 dto=f"2026:11:11 12:17:0{i}", gps=(-29.9637 - i * 1e-5, -71.3492, 11.5 + i), color=50 + i)
        filas.append(fila("dron", "X1", "mano", n, "dron-mano/X1", f"12:17:0{i}", "12:17:00-12:17:15"))
    n = "dji_fly_20261111_121702_nota_photo.jpg"
    make_jpg(str(ordenado / "dron-mano/notas" / n), size=(64, 36), make="DJI", model="FC9313",
             dto="2026:11:11 12:17:02", gps=(-29.9, -71.3, 5.0), color=60)
    filas.append(fila("dron", "NOTAS", "notas", n, "dron-mano/notas", "12:17:02", "12:17:00-12:17:15"))
    with open(ordenado / "clasificacion.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        w.writerows(filas)
    # 28-oct drone: two flights, 4:3
    for v, nombre in ((1, "Vuelo-1-15h33-oblicuo-2-fotos"), (2, "Vuelo-2-17h44-grilla-y-orbitas-2-fotos")):
        for i in range(2):
            n = f"dji_fly_20261028_1{v}33{i:02d}_00{i}_timed.jpg"
            make_jpg(str(viejas / nombre / n), size=(64, 48), make="DJI", model="FC9313",
                     dto=f"2026:10:28 1{v}:33:{i:02d}", gps=(-29.9638, -71.3493, 15.9), color=70 + v * 5 + i)
    return str(ordenado), str(viejas), tmp_path


def leer(salida):
    with open(os.path.join(salida, "catalogo.csv"), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def construir(datos, extra=()):
    ordenado, viejas, tmp = datos
    salida = str(tmp / "paquete")
    rc = catalogo.main(["construir", "--ordenado", ordenado, "--viejas", viejas, "--salida", salida,
                        "--procesos", "1", *extra])
    return rc, salida


def test_construir_cuentas_y_exclusiones(datos):
    rc, salida = construir(datos)
    assert rc == 0
    filas = leer(salida)
    cuenta = {}
    for f in filas:
        cuenta[f["camara"]] = cuenta.get(f["camara"], 0) + 1
    assert cuenta == {"15t": 4, "s25": 3, "johan": 2, "dron1111": 3, "dron1028": 4}
    nombres = [f["imagen"] for f in filas]
    assert not any("notas" in n or "1794410117069" in n for n in nombres)
    assert not any(n.endswith("IMG_20261111_120004.jpg") and n.startswith("15t") for n in nombres)  # cara
    assert not any(n.endswith("IMG_20261111_120005.jpg") and n.startswith("15t") for n in nombres)  # oscura
    # blurry ones stay, flagged
    marcadas = [f["imagen"] for f in filas if f["revisar"]]
    assert marcadas == ["15t/CB__cerca__IMG_20261111_120002.jpg"]


def test_columnas_y_valores(datos):
    rc, salida = construir(datos)
    filas = leer(salida)
    assert list(filas[0].keys()) == catalogo.COLUMNAS
    d1111 = [f for f in filas if f["camara"] == "dron1111"]
    assert [f["orden"] for f in d1111] == ["0", "1", "2"]
    assert d1111[0]["sesion"] == "dron1111-X1-121700"
    assert d1111[0]["edificio"] == "X1" and d1111[0]["clase"] == "mano"
    assert float(d1111[0]["lat"]) == pytest.approx(-29.9637, abs=1e-6)
    assert float(d1111[0]["lon"]) == pytest.approx(-71.3492, abs=1e-6)
    assert float(d1111[0]["alt"]) == pytest.approx(11.5)
    assert float(d1111[0]["t"]) == 12 * 3600 + 17 * 60
    assert (d1111[0]["ancho"], d1111[0]["alto"]) == ("64", "36")
    assert len(d1111[0]["sha256"]) == 64
    assert os.path.isabs(d1111[0]["origen"])
    # phones have no GPS columns
    t15 = [f for f in filas if f["camara"] == "15t"]
    assert all(f["lat"] == f["lon"] == f["alt"] == "" for f in t15)
    assert t15[0]["sesion"] == "15t-CB-120000"
    assert [f["orden"] for f in t15] == ["0", "1", "2", "3"]
    # 28-oct: negative t, edificio NA, classes per flight
    v = [f for f in filas if f["camara"] == "dron1028"]
    assert all(float(f["t"]) < 0 and f["edificio"] == "NA" for f in v)
    assert {f["sesion"] for f in v} == {"dron1028-vuelo1", "dron1028-vuelo2"}
    assert {f["clase"] for f in v if f["sesion"].endswith("vuelo1")} == {"aereo-oblicuo"}
    assert {f["clase"] for f in v if f["sesion"].endswith("vuelo2")} == {"aereo-grilla-orbita"}
    assert all(f["imagen"].split("/")[1].startswith(("vuelo1__", "vuelo2__")) for f in v)


def test_enlaces_planos_y_sin_duplicados(datos):
    rc, salida = construir(datos)
    filas = leer(salida)
    imagenes = [f["imagen"] for f in filas]
    assert len(imagenes) == len(set(imagenes))
    # same original name in two cameras must not collide: the camera folder keeps them apart
    assert "15t/CB__cerca__IMG_20261111_120000.jpg" in imagenes
    assert "s25/CB__cerca__IMG_20261111_120000.jpg" in imagenes
    fotos = os.path.join(salida, "fotos")
    assert sorted(os.listdir(fotos)) == ["15t", "dron1028", "dron1111", "johan", "s25"]
    for cam in os.listdir(fotos):
        for nom in os.listdir(os.path.join(fotos, cam)):
            p = os.path.join(fotos, cam, nom)
            assert os.path.islink(p) and not os.path.isdir(p)
            assert os.path.isfile(p)  # link resolves
            assert nom.isascii()
    # photos on disk == photos in the catalogue
    en_disco = {f"{c}/{n}" for c in os.listdir(fotos) for n in os.listdir(os.path.join(fotos, c))}
    assert en_disco == set(imagenes)


def test_validar_ok_y_con_hashes(datos):
    rc, salida = construir(datos)
    cat, fotos = os.path.join(salida, "catalogo.csv"), os.path.join(salida, "fotos")
    assert catalogo.main(["validar", "--catalogo", cat, "--fotos", fotos]) == 0
    assert catalogo.main(["validar", "--catalogo", cat, "--fotos", fotos, "--hashes", "--procesos", "1"]) == 0


def test_validar_hash_distinto(datos, capsys):
    rc, salida = construir(datos)
    cat, fotos = os.path.join(salida, "catalogo.csv"), os.path.join(salida, "fotos")
    filas = leer(salida)
    filas[0]["sha256"] = "0" * 64
    with open(cat, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=catalogo.COLUMNAS, lineterminator="\n")
        w.writeheader()
        w.writerows(filas)
    assert catalogo.main(["validar", "--catalogo", cat, "--fotos", fotos]) == 0  # not checked without --hashes
    assert catalogo.main(["validar", "--catalogo", cat, "--fotos", fotos, "--hashes", "--procesos", "1"]) == 1
    assert "sha256 distinto" in capsys.readouterr().err


def _validar(salida):
    return catalogo.main(["validar", "--catalogo", os.path.join(salida, "catalogo.csv"),
                          "--fotos", os.path.join(salida, "fotos")])


def test_validar_detecta_enlace_roto_vacia_extra_y_tamano(datos, capsys):
    rc, salida = construir(datos)
    fotos = os.path.join(salida, "fotos")
    filas = leer(salida)

    # broken link
    p = os.path.join(fotos, filas[0]["imagen"])
    destino = os.readlink(p)
    os.remove(p)
    os.symlink(destino + ".no-existe", p)
    assert _validar(salida) == 1
    assert "enlace esta roto" in capsys.readouterr().err
    os.remove(p)
    os.symlink(destino, p)
    assert _validar(salida) == 0

    # empty file
    vacio = os.path.join(fotos, filas[1]["imagen"])
    os.remove(vacio)
    open(vacio, "wb").close()
    assert _validar(salida) == 1
    assert "foto vacia" in capsys.readouterr().err
    os.remove(vacio)
    os.symlink(filas[1]["origen"], vacio)

    # extra photo not in the catalogue
    extra = os.path.join(fotos, "15t", "sobra.jpg")
    make_jpg(extra)
    assert _validar(salida) == 1
    assert "no esta en el catalogo" in capsys.readouterr().err
    os.remove(extra)

    # nested folder
    os.makedirs(os.path.join(fotos, "15t", "anidada"))
    assert _validar(salida) == 1
    assert "anidada" in capsys.readouterr().err
    os.rmdir(os.path.join(fotos, "15t", "anidada"))

    # a photo of another size inside a camera
    otro = os.path.join(fotos, filas[2]["imagen"])
    os.remove(otro)
    make_jpg(otro, size=(32, 24))
    assert _validar(salida) == 1
    err = capsys.readouterr().err
    assert "no es homogenea" in err or "distinto del catalogo" in err


def test_validar_nombre_no_ascii(datos, capsys):
    rc, salida = construir(datos)
    cat, fotos = os.path.join(salida, "catalogo.csv"), os.path.join(salida, "fotos")
    filas = leer(salida)
    viejo = os.path.join(fotos, filas[0]["imagen"])
    nuevo = os.path.join(fotos, "15t", "CBñ__cerca__x.jpg")
    os.rename(viejo, nuevo)
    filas[0]["imagen"] = "15t/CBñ__cerca__x.jpg"
    with open(cat, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=catalogo.COLUMNAS, lineterminator="\n")
        w.writeheader()
        w.writerows(filas)
    assert catalogo.main(["validar", "--catalogo", cat, "--fotos", fotos]) == 1
    assert "nombre no valido" in capsys.readouterr().err


def test_validar_menos_de_tres_fotos(tmp_path, capsys):
    fotos = tmp_path / "fotos"
    make_jpg(str(fotos / "a" / "x.jpg"))
    make_jpg(str(fotos / "a" / "y.jpg"))
    cat = tmp_path / "catalogo.csv"
    with open(cat, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=catalogo.COLUMNAS, lineterminator="\n")
        w.writeheader()
        for n in "xy":
            w.writerow({"imagen": f"a/{n}.jpg", "camara": "a", "ancho": "64", "alto": "48"})
    assert catalogo.main(["validar", "--catalogo", str(cat), "--fotos", str(fotos)]) == 1
    assert "minimo 3" in capsys.readouterr().err


def test_construir_para_si_camara_no_homogenea(datos, capsys):
    ordenado, viejas, tmp = datos
    # one 15t photo with another size
    make_jpg(os.path.join(ordenado, "15t/CB/cerca/IMG_20261111_120001.jpg"), size=(32, 24),
             dto="2026:11:11 12:00:01")
    rc, _ = construir(datos)
    assert rc == 1
    assert "15t" in capsys.readouterr().err


def test_construir_no_pisa_sin_forzar(datos, capsys):
    rc, salida = construir(datos)
    assert rc == 0
    rc2, _ = construir(datos)
    assert rc2 == 1
    rc3, _ = construir(datos, ["--forzar"])
    assert rc3 == 0
    assert len(leer(salida)) == 16


def test_nombres_ascii():
    assert catalogo._ascii("Teología nº 1.jpg") == "Teologia-no-1.jpg"
