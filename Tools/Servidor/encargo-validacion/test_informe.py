import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import informe  # noqa: E402

CAMERAS = "# Camera list\n1 OPENCV 1920 1080 1250.0 1240.0 960 540 0.07 -0.05 0.004 0.002\n"
# Two registered images; the second has an empty POINTS2D line.
IMAGES = (
    "# Image list\n"
    "1 1 0 0 0 0 0 0 1 a.jpg\n"
    "10.0 20.0 1 30.0 40.0 -1 50.0 60.0 2\n"
    "2 1 0 0 0 1 0 0 1 b.jpg\n"
    "\n"
)
POINTS = (
    "# 3D point list\n"
    "1 0 0 0 255 255 255 0.5 1 0 2 1\n"
    "2 1 1 1 255 255 255 1.5 1 2 2 0 2 3\n"
)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def make_model(folder, cameras=CAMERAS, images=IMAGES, points=POINTS):
    write(os.path.join(folder, "cameras.txt"), cameras)
    write(os.path.join(folder, "images.txt"), images)
    write(os.path.join(folder, "points3D.txt"), points)


class InformeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = self.tmp.name
        write(os.path.join(self.out, "entrada-sha256.txt"), "aa  ./a.jpg\nbb  ./b.jpg\ncc  ./c.jpg\nd  ./d.jpg\n")
        write(os.path.join(self.out, "tiempos.tsv"),
              "paso\tinicio\tfin\tsegundos\testado\nglobal-mapper\tx\ty\t5\tok\n")

    def tearDown(self):
        self.tmp.cleanup()

    def run_report(self):
        self.assertEqual(informe.main(["informe.py", self.out]), 0)
        with open(os.path.join(self.out, "metricas.json"), encoding="utf-8") as f:
            m = json.load(f)
        with open(os.path.join(self.out, "informe.md"), encoding="utf-8") as f:
            md = f.read()
        return m, {c["corrida"]: c for c in m["corridas"]}, md

    def test_normal_model(self):
        make_model(os.path.join(self.out, "modelos", "global", "0"))
        make_model(os.path.join(self.out, "modelos", "global", "1"),
                   images="# Image list\n1 1 0 0 0 0 0 0 1 z.jpg\n\n")
        write(os.path.join(self.out, "trabajo", "extraccion.log"), "I GPS:             LAT=-23.6, LON=-70.4\n" * 4)
        make_model(os.path.join(self.out, "modelos", "global", "alineado"))
        write(os.path.join(self.out, "modelos", "global", "alineado.log"), "=> Using 4 reference images\n=> Alignment error: 1.25 (mean), 0.5 (median)\n")
        m, c, md = self.run_report()
        g = c["global"]
        self.assertEqual(m["fotos_entrada"], 4)
        self.assertEqual(m["fotos_con_gps"], 4)
        self.assertEqual(g["submodelos"], 2)
        self.assertEqual(g["registradas_mayor"], 2)
        self.assertEqual(g["registradas_total"], 3)
        self.assertAlmostEqual(g["porcentaje_registradas_mayor"], 50.0)
        self.assertEqual(g["puntos3d"], 2)
        self.assertAlmostEqual(g["error_reproyeccion_px"], 1.0)
        self.assertAlmostEqual(g["largo_track_medio"], 2.5)  # tracks of length 2 and 3
        self.assertAlmostEqual(g["observaciones_por_imagen"], 1.0)  # 2 valid obs / 2 images
        self.assertEqual(g["camaras"][0]["modelo"], "OPENCV")
        self.assertEqual(g["alineacion"]["estado"], "alineado")
        self.assertAlmostEqual(g["alineacion"]["residuo"]["error_medio_m"], 1.25)
        self.assertIn("50.0 %", md)

    def test_missing_reconstruction(self):
        _, c, md = self.run_report()
        self.assertEqual(c["incremental"]["estado"], "sin resultados")
        self.assertEqual(c["incremental"]["submodelos"], 0)
        self.assertIn("No produjo ningún modelo", md)

    def test_empty_model(self):
        make_model(os.path.join(self.out, "modelos", "incremental", "0"), cameras="", images="# x\n", points="# x\n")
        _, c, md = self.run_report()
        r = c["incremental"]
        self.assertEqual(r["estado"], "modelo vacio")
        self.assertEqual(r["puntos3d"], 0)
        self.assertIsNone(r["error_reproyeccion_px"])
        self.assertIn("n/d", md)

    def test_empty_output_folder(self):
        os.remove(os.path.join(self.out, "entrada-sha256.txt"))
        os.remove(os.path.join(self.out, "tiempos.tsv"))
        m, _, _ = self.run_report()
        self.assertIsNone(m["fotos_entrada"])


if __name__ == "__main__":
    unittest.main()
