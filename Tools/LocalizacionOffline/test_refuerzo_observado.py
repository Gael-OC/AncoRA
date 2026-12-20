import tempfile
import unittest
from pathlib import Path

import numpy as np

from colmap_campus import Camera
from exportar_paquetes_fachada import select
from exportar_refuerzo_observado import PACK, consensus, load_frames
from proyectar_cajas_campus import shaped_vertices, visible_edges
from refuerzo_centro_campus import center_region
from revisar_caras_campus import projected_edge_error


class ObservedMapTests(unittest.TestCase):
    def test_lighting_examples_from_one_station_do_not_validate_a_descriptor(self):
        view = np.array([0., 0., 1.])
        d = np.eye(1,64).ravel()
        still = [(np.array([dx,0.,0.]), view,d,True) for dx in (0,.02,.04)]
        self.assertIsNone(consensus(still))
        self.assertIsNotNone(consensus(still+[(np.array([.70,0.,0.]),view,d,True)]))

    def test_unlabelled_or_wrong_facade_cannot_be_an_enrichment_reference(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"poses.jsonl"
            observations = [{"accepted":True,"candidate":"X1","reprojection_px":1.0,"coverage":.30,
                             "query":{"permitted":tags}} for tags in ([],["CienciasBasicas"],["X1"])]
            path.write_text("\n".join(map(json.dumps,observations)))
            self.assertEqual(load_frames(path),observations[-1:])

    def test_facade_package_keeps_original_points_and_context_order(self):
        raw = np.zeros(5,dtype=PACK)
        raw["xyz"] = [[0,0,4],[0,0,2],[0,0,7],[0,.4,-2],[.3,-.4,2]]
        sections = {"X1":[(np.zeros(3),np.eye(3),np.array([3,1,2]))]}
        pack, count, context = select(raw,"X1",sections,np.eye(3),np.zeros(3),1/3)
        self.assertEqual((count,context),(3,1))
        np.testing.assert_array_equal(pack,raw[[0,1,3,4]])

    def test_perpendicular_reprojection_error_compares_the_same_wall_edge(self):
        camera = Camera("OPENCV",640,480,(400,400,320.5,240.5,0,0,0,0))
        marks = np.array([[320,205],[320,275.]])
        segment = np.array([[0,-1,5.],[0,1,5.]])
        old = projected_edge_error(marks,[0,1],segment+[.10,0,0],np.eye(3),np.zeros(3),camera,(640,480))
        new = projected_edge_error(marks,[0,1],segment,np.eye(3),np.zeros(3),camera,(640,480))
        np.testing.assert_allclose(old,[8,8])
        np.testing.assert_allclose(new,[0,0],atol=1e-10)

    def test_centre_includes_walking_space_and_excludes_building_interiors(self):
        triangle = np.array([[0.,0.],[6.,0.],[2.,6.]])
        box = (np.array([2.,0.,2.]),np.eye(3),np.ones(3)*.5)
        self.assertTrue(center_region(np.array([2.,1.7,4.]),triangle,[box],0))
        self.assertFalse(center_region(np.array([2.,1.7,2.]),triangle,[box],0))
        self.assertFalse(center_region(np.array([2.,7.,4.]),triangle,[box],0))

    def test_sloped_base_projection_keeps_roof_and_omits_hidden_edges(self):
        points = np.array([[x,y,z] for x in (-10,10) for y in (-2,2) for z in (-4,4)],dtype=float)
        adjusted = shaped_vertices(points,np.array([10,2,4]),[0,-.50])
        np.testing.assert_allclose(adjusted[[0,1,4,5],1],[-2,-2,-2.5,-2.5])
        np.testing.assert_allclose(adjusted[[2,3,6,7],1],2)
        self.assertEqual(set(visible_edges(adjusted,np.array([0.,0.,10.]))),
                         {(1,3),(1,5),(3,7),(5,7)})


if __name__=="__main__":
    unittest.main()
