from pathlib import Path
import struct
import tempfile
import unittest

import cv2
import numpy as np

from campus_offline import WIDTH, HEIGHT, XFeat, associate, pick_points, query_frame, vlad, unit
from colmap_campus import Camera, OBSERVATION, IMAGE_HEADER, image_records, pose
from geometria import estimate_pose


class CampusOfflineTests(unittest.TestCase):
    def test_portrait_frame_and_tone_preserve_pinhole_rays(self):
        im = np.full((640, 480), 150, dtype="u1")
        K = np.array([[400., 0, 240], [0, 401., 319], [0, 0, 1.]])
        for crop in (False, True):
            base, k = query_frame(im, K, crop=crop)
            tone, kt = query_frame(im, K, crop=crop, tone="altas-luces")
            np.testing.assert_equal(k, kt)
            self.assertEqual(base.shape, (480, 640))
            self.assertLess(tone[240, 320], base[240, 320])
            self.assertAlmostEqual((k[0, 2] + .5 - (0 if crop else 140)) * K[0, 0] / k[0, 0] - .5, K[0, 2])
            if not crop:
                self.assertTrue(np.all(tone[:, :140] == 114))

    def test_letterbox_points_do_not_take_slots_in_feature_selection(self):
        class SyntheticOutputs:
            def run(self, *_):
                points = np.zeros((1, 1, HEIGHT, WIDTH), dtype="f4")
                points[0, 0, 200, [30, 140, 160, 500, 600]] = .9
                return np.ones((1, 64, 60, 80), "f4"), points, np.ones((1, 1, 60, 80), "f4")

        features = XFeat.__new__(XFeat)
        features.session = SyntheticOutputs()
        features.input = type("Input", (), {"name": "image"})()
        image = np.full((HEIGHT, WIDTH), 114, "u1")
        points, _ = features(image, bounds=(140, 0, 360, 480))
        np.testing.assert_array_equal(points, [[160, 200]])

    def test_opencv_model_keeps_pixel_centers_and_distortion(self):
        camera = Camera("OPENCV", 4096, 3072, (2700, 2680, 2048, 1536, .08, -.06, .001, -.002))
        full = np.array([[2700., 0, 2048], [0, 2680, 1536], [0, 0, 1]])
        points = np.array([[.5, -.3, 2], [1.6, -.9, 3], [-1.4, .5, 2]], dtype=float)
        K, D = camera.calibration(WIDTH, HEIGHT)
        cols = cv2.projectPoints(points, np.zeros(3), np.zeros(3), full, D)[0].reshape(-1, 2)
        keys = cols * [WIDTH / 4096, HEIGHT / 3072] - .5
        observations = np.array([(p, i) for i, p in enumerate(cols)], dtype=OBSERVATION)
        association, error = associate(camera, np.eye(3), np.zeros(3), observations, dict(enumerate(points)), keys)
        self.assertEqual(set(association), {(0, 0), (1, 1), (2, 2)})
        self.assertLess(float(error.max()), 1e-8)
        rectified = cv2.undistortPoints(keys.reshape(-1, 1, 2), K, D, P=K).reshape(-1, 2)
        self.assertGreater(np.linalg.norm(keys-rectified), 1)

    def test_colmap_uses_wxyz_and_selective_binary_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "images.bin"
            header = IMAGE_HEADER.pack(2, .7071067811865476, 0., 0., .7071067811865476, 1., 2., 3., 1)
            obs = np.array([([100., 42.], 22), ([3., 4.], -1)], dtype=OBSERVATION).tobytes()
            path.write_bytes(struct.pack("<Q", 2) + header + b"skip.jpg\0" + struct.pack("<Q", 2) + obs
                             + header + b"teo.jpg\0" + struct.pack("<Q", 2) + obs)
            name, selected, data = next(image_records(path, {"teo.jpg"}))
            self.assertEqual(name, "teo.jpg")
            self.assertEqual(data, obs)
            R, t, cam = pose(selected)
            self.assertEqual(cam, 1)
            np.testing.assert_allclose(R @ [1, 0, 0] + t, [1, 3, 3], atol=1e-10)

    def test_selection_requires_two_stable_views_and_spreads_spatially(self):
        a = np.eye(64)[0]
        points = {1: (0, 0, 0), 2: (.03, 0, 0), 3: (1, 0, 0), 4: (4, 0, 0), 5: (5, 0, 0)}
        evidence = {1: [a]*5, 2: [a]*4, 3: [a]*3, 4: [a], 5: [a, -a]}
        selected = pick_points(evidence, points, 2)
        self.assertEqual([row[2] for row in selected], [1, 3])

    def test_projected_geometry_recovers_pose_and_rejects_shuffled_pixels(self):
        rng = np.random.default_rng(9)
        xyz = rng.uniform([-4, -3, 8], [3, 3, 12], size=(80, 3))
        K = np.array([[400., 0, 320], [0, 400, 240], [0, 0, 1]])
        rotation = np.array([.05, -.1, .02])
        translation = np.array([.3, .5, -.2])
        xy = cv2.projectPoints(xyz, rotation, translation, K, None)[0].reshape(-1, 2)
        result = estimate_pose(xyz, xy, K, min_inliers=24)
        np.testing.assert_allclose(result["T_camera_map"][:3, 3], translation, atol=1e-3)
        self.assertIsNone(estimate_pose(xyz, xy[rng.permutation(len(xy))], K, min_inliers=24))

    def test_vlad_residual_is_a_unit_signature(self):
        rng = np.random.default_rng(42)
        vectors = unit(rng.normal(size=(300, 64)))
        centers = .3 * unit(rng.normal(size=(16, 64)))
        summary = vlad(vectors, centers)
        self.assertEqual(summary.shape, (1024,))
        np.testing.assert_allclose(summary, vlad(vectors[::-1], centers), atol=1e-8)
        self.assertAlmostEqual(float(summary @ summary), 1.)


if __name__ == "__main__":
    unittest.main()
