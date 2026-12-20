import unittest

import numpy as np

from comparar_nubes_campus import section_frames
from ensayar_encuadres import variants
from resumir_fiabilidad import retry, score


class CampusReliabilityTests(unittest.TestCase):
    def test_stretched_frame_preserves_camera_rays_with_separate_axis_scales(self):
        image = np.full((90, 160), 128, dtype="u1")
        K = [[126, 0, 82.4], [0, 125, 43.7], [0, 0, 1]]
        stretched, changed, bounds = dict(variants({"K": K}, image, optical=True))["redimension-ejes"]
        ray = np.array([.14, -.23, 1.])
        projected = np.array(K) @ ray
        expected = (projected[:2] + .5) * [4, 480/90] - .5
        np.testing.assert_allclose((changed @ ray)[:2], expected)
        self.assertEqual(stretched.shape, (480, 640))
        self.assertEqual(bounds, (0, 0, 640, 480))

    def test_focal_sweep_does_not_apply_to_synchronized_arcore_intrinsics(self):
        frame = np.full((480, 640), 128, dtype="u1")
        query = {"K": [[500, 0, 319], [0, 500, 239], [0, 0, 1]], "bounds": [0, 60, 640, 360]}
        profiles = dict(variants(query, frame, optical=True))
        self.assertIn("redimension-ejes", profiles)
        self.assertFalse(any(profile.startswith("focal") for profile in profiles))

    def test_eic_wing_offsets_follow_the_parent_yaw(self):
        boxes = [dict(id="EIC", posicion=[10, 2, 5], giro=90,
                      secciones=[dict(posicion=[-2, .5, 3], tamano=[2, 4, 6])])]
        (key, center, axes, half), = section_frames(boxes)
        self.assertEqual(key, "EIC-1")
        np.testing.assert_allclose(center, [13, 2.5, 7])
        np.testing.assert_allclose(axes.T @ axes, np.eye(3), atol=1e-12)
        np.testing.assert_allclose(half, [1, 2, 3])

    def test_retry_counts_a_false_positive_if_it_arrives_before_a_correct_candidate(self):
        q = dict(group="video", path="img.jpg", id="fixture")
        baseline = dict(query=q, accepted=False, total_ms=1)
        wrong = dict(query=q, accepted=True, total_ms=1, candidate="X1", profile="recorte", inliers=40)
        right = dict(query=q, accepted=True, total_ms=1, candidate="Teologia", profile="zoom", inliers=40)
        tags = {"fixture": dict(estado="usable", permitidos=["Teologia"], condicion="lateral")}
        rows, _ = retry([baseline], [right, wrong], ["recorte", "zoom"])
        self.assertEqual(score(rows, tags)["groups"]["global"], {"falso": 1})
        rows, _ = retry([baseline], [right, wrong], ["zoom", "recorte"])
        self.assertEqual(score(rows, tags)["groups"]["global"], {"acierto": 1})


if __name__ == "__main__":
    unittest.main()
