import math
import unittest

import numpy as np
from PIL import Image

from gui.mission_view import MissionViewRenderer, project, pt_from_spherical


class TestMissionViewFraming(unittest.TestCase):
    def test_mission_view_frames_the_pass(self):
        renderer = MissionViewRenderer(1280, 720)
        renderer.reset("Mission A27")
        points = np.array([
            pt_from_spherical(10.0, rec["az"], rec["el"])
            for rec in renderer.pass_records
        ])

        eye, view, projection = renderer.get_view_proj()
        projected = project(points, view, projection, 1280, 720)
        inside = (
            (projected[:, 0] >= 0)
            & (projected[:, 0] <= 1280)
            & (projected[:, 1] >= 0)
            & (projected[:, 1] <= 720)
            & (projected[:, 2] >= -1)
            & (projected[:, 2] <= 1)
        )
        self.assertTrue(np.all(inside), f"{np.count_nonzero(~inside)} of {len(points)} pass points outside the frame")

        camera_mount = project(
            np.array([[0.0, 0.3, 0.0]]), view, projection, 1280, 720
        )[0]
        self.assertTrue(
            0 <= camera_mount[0] <= 1280
            and 0 <= camera_mount[1] <= 720
            and -1 <= camera_mount[2] <= 1
        )

    def test_normal_view_unchanged(self):
        renderer = MissionViewRenderer()
        renderer.reset("baseline clear circular")
        self.assertAlmostEqual(renderer.az, math.radians(135))
        self.assertAlmostEqual(renderer.el, math.radians(30))
        self.assertEqual(renderer.dist, 22.0)

    def test_mission_label(self):
        renderer = MissionViewRenderer(640, 480)
        renderer.reset("Mission A27")
        mid = renderer.pass_records[len(renderer.pass_records) // 2]
        image = renderer.render(
            mid["az"], mid["el"], (320, 240), 12.5 / 640.0
        )
        self.assertIsInstance(image, Image.Image)
        self.assertEqual(image.size, (640, 480))


if __name__ == "__main__":
    unittest.main()
