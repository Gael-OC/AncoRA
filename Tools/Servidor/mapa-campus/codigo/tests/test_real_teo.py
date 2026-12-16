"""Optional end-to-end check on REAL photos (never stored in the repo): set ANCORA_REAL_TEO to a folder holding catalogo.csv, det.json
(from `marcas detectar`) and sparse/0 (COLMAP model of ~46 photos that see marks 4 and 5 of Teologia). With the 4<->5 distance scaled
to 3.000 m, the mark side must come out near 0.160 m: that checks corners, the +0.5 px convention and the cameras at once."""
import json
import os
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))
from ancora_mapa import metrica  # noqa: E402

REAL = os.environ.get("ANCORA_REAL_TEO", "")


@pytest.mark.skipif(not (REAL and os.path.isdir(os.path.join(REAL, "sparse", "0"))), reason="ANCORA_REAL_TEO no definido")
def test_real_teo_mark_side_matches_distance(tmp_path):
    m = metrica.evaluate(os.path.join(REAL, "sparse", "0"), os.path.join(REAL, "det.json"),
                         os.path.join(HERE, "..", "..", "control", "marcas.json"), os.path.join(REAL, "catalogo.csv"),
                         str(tmp_path / "corr"), sin_modelo_metrico=True)
    assert m["estado"] == "ok" and m["registradas"]["pct_mayor"] > 90
    assert abs(m["marcas"]["4"]["lado_m"] - 0.160) < 0.004 and abs(m["marcas"]["5"]["lado_m"] - 0.160) < 0.004
