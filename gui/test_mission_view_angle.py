import unittest
import math
from gui.mission_view import MissionViewRenderer

class TestMissionViewAngle(unittest.TestCase):
    def test_default_angle(self):
        renderer = MissionViewRenderer()
        self.assertAlmostEqual(renderer.az, math.radians(135))
        self.assertAlmostEqual(renderer.el, math.radians(30))
        
        renderer.reset("Annexure Default")
        self.assertAlmostEqual(renderer.az, math.radians(135))
        self.assertAlmostEqual(renderer.el, math.radians(30))

if __name__ == '__main__':
    unittest.main()
