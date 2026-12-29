"""Geometry shared by the map tools: poses, triangulation and alignment of several cameras."""
import socket
import unittest

import cv2
import numpy as np
from scipy.spatial.transform import Rotation

from campus_offline import no_network
from geometria import estimate_pose, pose_matrix, refine_sequence, triangulate


def project(xyz, T, K):
    camera = xyz @ T[:3, :3].T + T[:3, 3]
    p = camera @ K.T
    return p[:, :2] / p[:, 2:]


class GeometryTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(28)
        self.xyz = rng.uniform([-2., -1., 8.], [2., 1., 20.], (160, 3))
        self.K = np.array([[1100., 0, 960], [0, 1100., 540], [0, 0, 1]])
        self.T = pose_matrix([0.015, -0.08, 0.02], [0.8, 0.1, -0.3])

    def test_camera_pose_rejects_false_matches_and_recovers_metric_position(self):
        xy = project(self.xyz, self.T, self.K)
        xy[:40] = np.random.default_rng(1).uniform([0, 0], [1920, 1080], (40, 2))
        result = estimate_pose(self.xyz, xy, self.K)
        self.assertIsNotNone(result)
        self.assertGreaterEqual(result["inliers"], 115)
        np.testing.assert_allclose(result["T_camera_map"], self.T, atol=1e-4)

    def test_no_pose_from_too_few_or_nonfinite_points(self):
        self.assertIsNone(estimate_pose(self.xyz[:5], np.zeros((5, 2)), self.K))
        self.assertIsNone(estimate_pose(self.xyz, np.full((160, 2), np.nan), self.K))

    def test_triangulation_rejects_zero_baseline_and_recovers_metric_points(self):
        identity = np.eye(4)
        a, b = project(self.xyz, identity, self.K), project(self.xyz, self.T, self.K)
        xyz, keep = triangulate(a, b, self.K, self.K, identity, self.T)
        self.assertGreater(int(keep.sum()), 100)
        np.testing.assert_allclose(xyz[keep], self.xyz[keep], atol=1e-6)
        _, same = triangulate(a, a, self.K, self.K, identity, identity)
        self.assertFalse(same.any())

    def test_sequence_recovers_one_map_alignment_from_multiple_camera_poses(self):
        map_ar = pose_matrix([0.01, 0.05, -0.01], [0.4, -0.2, 0.3])
        observations = []
        for x in (0., 0.25, 0.5):
            camera_ar = pose_matrix([0, -0.02 * x, 0], [-x, 0, 0])
            xy = project(self.xyz, camera_ar @ np.linalg.inv(map_ar), self.K)
            xy[:5] += 80  # Temporal refinement must resist repeated false correspondences.
            observations.append(dict(xyz=self.xyz, xy=xy, K=self.K, T_camera_ar=camera_ar))
        seed = map_ar.copy()
        seed[:3, 3] += [0.1, -0.05, 0.04]
        result, error = refine_sequence(observations, seed)
        self.assertLess(np.linalg.norm(result[:3, 3] - map_ar[:3, 3]), 0.03)
        self.assertLess(error, 0.5)


class NetworkTests(unittest.TestCase):
    def test_network_is_blocked_and_restored(self):
        original = socket.socket.connect
        with no_network(), socket.socket() as s:
            with self.assertRaisesRegex(RuntimeError, "sin red"):
                s.connect(("127.0.0.1", 9))
        self.assertIs(socket.socket.connect, original)


if __name__ == "__main__":
    unittest.main()
