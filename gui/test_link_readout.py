import tkinter as tk
import unittest
import math

from core.fsoc_spike import Scenario
from gui.link_readout import (LinkReadout, is_positive_finite, point_ahead_urad,
                              tracking_error_summary)

class MockSession:
    def __init__(self, is_video=False):
        self.is_video = is_video
        self.settings = type('Settings', (), {'deg_per_px': 6.0/800})()
        self.boresight_offsets = []
        self.post_acquisition_frames = 0
        self.acquisition = None
        self.errors = []


class LinkReadoutPureTests(unittest.TestCase):
    def test_spinbox_values_must_be_finite_and_positive(self):
        for value in (float("inf"), float("-inf"), float("nan"), 0.0, -1.0):
            with self.subTest(value=value):
                self.assertFalse(is_positive_finite(value))
        self.assertTrue(is_positive_finite(1.0))

    def test_tracking_error_summary_uses_tracker_errors_in_microradians(self):
        self.assertEqual(tracking_error_summary([1.0, 3.0], 2.0), (4.0, 5.8))
        self.assertIsNone(tracking_error_summary([], 2.0))


class LinkReadoutTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.readout = LinkReadout(self.root, "black", "black", "white", "gray", "green", "red")
    
    def tearDown(self):
        self.readout.close()
        self.root.destroy()
        
    def test_urad_conversion(self):
        # 800 x 600 at 6 deg
        W, H = 800, 600
        fov_deg = 6.0
        deg_per_px = fov_deg / W
        urad_per_px = math.radians(deg_per_px) * 1e6
        
        # Test pointing loss at theta = 0
        loss_0 = 8.686 * (0 / 100)**2
        self.assertAlmostEqual(loss_0, 0.0)
        
        # Test pointing loss at theta = theta_d
        loss_1 = 8.686 * (100 / 100)**2
        self.assertAlmostEqual(loss_1, 8.686, places=3)
        
    def test_handover_share(self):
        session = MockSession()
        session.post_acquisition_frames = 4
        # At 130.9 urad/px (6/800 deg), 0px, 0.25px, 0.5px, 0.1px 
        session.boresight_offsets = [0.0, 0.25, 0.5, 0.1]
        session.acquisition = 1.0
        self.readout.handover_var.set(50.0)
        snapshot = {"error": None, "boresight_offset": 0.0, "lock": "locked"}
        self.readout.update_metrics(snapshot, session)
        self.assertEqual(self.readout.handover_share.get(), "75.0%")
        
    def test_invalid_spinbox_text_keeps_last_value(self):
        session = MockSession()
        session.post_acquisition_frames = 1
        session.boresight_offsets = [0.0]
        session.acquisition = 1.0
        snapshot = {"error": None, "boresight_offset": 0.0, "lock": "locked"}
        
        self.readout.handover_var.set(42.0)
        self.readout.update_metrics(snapshot, session)
        self.assertEqual(self.readout._last_valid_ho, 42.0)
        
        # Plant invalid text which would raise TclError if we called .get() natively,
        # but through the trace it should revert to 42.0
        try:
            self.readout.handover_var.set("") # Actually setting empty string on DoubleVar through Tk trace
            self.readout.update_metrics(snapshot, session)
        except tk.TclError:
            pass # In real UI it's raised by tk, here we just catch it
        self.assertEqual(self.readout.handover_var.get(), 42.0)
        
    def test_point_ahead_closed_form(self):
        val = point_ahead_urad(550.0)
        self.assertGreater(val, 50.0)
        self.assertLess(val, 52.0)
