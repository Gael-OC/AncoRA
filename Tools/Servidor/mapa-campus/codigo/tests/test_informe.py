"""Tests of `informe` with synthetic results (no COLMAP, no GPU): full data, partial data and an empty folder."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ancora_mapa import elegir, informe  # noqa: E402
from test_elegir import build_runs, fake_convert, metricas, write  # noqa: E402


def fill_out(tmp_path, monkeypatch):
    """$OUT with the runs of test_elegir, ranking, times, versions, nvidia-smi, detections and a catalogue next to $OUT."""
    fake_convert(monkeypatch)
    out = tmp_path / "salida"
    build_runs(out)
    elegir.elegir(str(out / "corridas"), str(out / "final"))
    (out / "tiempos.tsv").write_text(
        "paso\tinicio\tfin\tsegundos\testado\npreflight\t2026-11-14 22:00:00\t2026-11-14 22:01:00\t60\tok\n"
        "sift-extraer\t2026-11-14 22:01:00\t2026-11-14 23:31:00\t5400\tok\naliked-extraer\t2026-11-14 23:31:00\t2026-11-14 23:40:00\t540\tfallo\n")
    (out / "versiones.txt").write_text("colmap 4.2.1\npython 3.12\n")
    (out / "nvidia-smi.txt").write_text("NVIDIA RTX 6000 Ada  48 GB\n")
    (out / "errores.txt").write_text("linea 1\nCUDA out of memory\n")
    (out / "marcas").mkdir()
    det = {"15t/a.jpg": [{"id": 4, "lado_px": 80, "esquinas": []}, {"id": 17, "lado_px": 10, "esquinas": []}],
           "15t/b.jpg": [{"id": 4, "lado_px": 90, "esquinas": []}, {"id": 5, "lado_px": 90, "esquinas": []}], "15t/c.jpg": []}
    (out / "marcas" / "detecciones.json").write_text(json.dumps(det))
    (tmp_path / "catalogo.csv").write_text("imagen,camara\n15t/a.jpg,15t\n15t/b.jpg,15t\ns25/c.jpg,s25\n")
    return str(out)


def test_informe_completo(tmp_path, monkeypatch):
    out = fill_out(tmp_path, monkeypatch)
    assert informe.main(["correr", "--salida", out]) == 0
    md = open(os.path.join(out, "informe.md"), encoding="utf-8").read()
    g = json.load(open(os.path.join(out, "metricas.json")))
    for h in ("## Resumen", "## Corridas", "## Marcas", "## Georreferencia", "## Tiempos por paso", "## Problemas"):
        assert h in md, h
    assert "sift-global" in md and "elegida" in md
    assert "disk-global" in md                                    # a run without results is still listed
    assert "1:30:00" in md                                        # 5400 s as h:mm:ss
    assert "aliked-extraer" in md and "fallo" in md               # failed step
    assert "CUDA out of memory" in md                             # errores.txt
    assert "falsos positivos" in md                               # id 17 ignored
    assert "n/d" in md
    assert g["elegida"] == "sift-global" and g["tiempo_total_s"] == 6000
    assert g["marcas_detectadas"]["por_id"]["4"]["fotos"] == 2          # JSON keys are strings
    assert g["marcas_detectadas"]["falsos_positivos"] == 1
    assert any("aliked-extraer" in p for p in g["problemas"])
    assert "s25" not in md or "n/d" in md


def test_informe_parcial_y_sin_archivos(tmp_path, monkeypatch):
    out = fill_out(tmp_path, monkeypatch)
    assert informe.main(["parcial", "--salida", out]) == 0
    p = open(os.path.join(out, "informe-parcial.md"), encoding="utf-8").read()
    assert "parcial" in p.lower() and "sift-global" in p and "## Marcas" not in p
    informe.main(["correr", "--salida", out])
    assert len(p.splitlines()) < len(open(os.path.join(out, "informe.md"), encoding="utf-8").read().splitlines())


def test_solo_sift_sin_ranking_ni_tiempos(tmp_path):
    out = tmp_path / "salida"
    write(str(out / "corridas" / "sift-global"), "metricas.json", metricas("sift-global"))
    assert informe.main(["correr", "--salida", str(out)]) == 0
    md = (out / "informe.md").read_text(encoding="utf-8")
    assert "provisoria" in md.lower()
    assert "tiempos.tsv" in md and "no corrió" in md.lower()
    assert "no hay `marcas/detecciones.json`" in md.lower()
    assert (out / "metricas.json").is_file()


def test_carpeta_vacia_y_archivos_rotos(tmp_path):
    out = tmp_path / "vacia"
    assert informe.main(["correr", "--salida", str(out)]) == 0            # does not even exist yet
    md = (out / "informe.md").read_text(encoding="utf-8")
    assert "ninguna reconstrucción" in md.lower() or "no corrió" in md.lower()
    bad = tmp_path / "rota"
    (bad / "corridas" / "x").mkdir(parents=True)
    (bad / "corridas" / "x" / "metricas.json").write_text("{rota")
    (bad / "tiempos.tsv").write_text("basura sin tabuladores\n")
    (bad / "ranking.json").write_text("[]")
    (bad / "marcas").mkdir()
    (bad / "marcas" / "detecciones.json").write_text("[[[")
    assert informe.main(["correr", "--salida", str(bad)]) == 0
    assert informe.main(["parcial", "--salida", str(bad)]) == 0
    assert "x" in (bad / "informe.md").read_text(encoding="utf-8")
