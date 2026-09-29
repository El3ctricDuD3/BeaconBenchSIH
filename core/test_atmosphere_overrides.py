"""Deterministic checks for user-defined atmospheric contrast and brightness."""



from dataclasses import replace

import unittest



import numpy as np

from reporting.performance_log import build_log, record, summarise, trace



from core import fsoc_spike as fs





class AtmosphereOverrideTests(unittest.TestCase):

    def test_none_is_bit_identical_and_overrides_transform_sky_and_beacon(self):

        scenario = replace(fs.scenarios()[0], noise_sigma=0.0, salt_pepper=0.0, poisson=False)

        plain = fs.SceneFrameSource(replace(scenario, contrast_gain=None, brightness_offset=None))

        absent = plain.frame(0.0, 0.0, 0.0)

        same = fs.SceneFrameSource(scenario).frame(0.0, 0.0, 0.0)

        np.testing.assert_array_equal(absent, same)



        gain, offset = 0.50, 10.0

        changed = fs.SceneFrameSource(replace(scenario, contrast_gain=gain, brightness_offset=offset))

        actual = changed.frame(0.0, 0.0, 0.0)

        expected = np.clip(absent.astype(np.float32) * gain + offset, 0, 255).astype(np.uint8)

        np.testing.assert_array_equal(actual, expected)

        self.assertNotEqual(int(actual[0, 0]), int(absent[0, 0]))

        x, y = map(round, plain.truth(0.0))

        self.assertGreater(np.max(np.abs(actual[y - 4:y + 5, x - 4:x + 5].astype(int)

                                   - absent[y - 4:y + 5, x - 4:x + 5].astype(int))), 0)





    def test_performance_log_json_and_summary_name_effective_atmosphere_values(self):
        scenario = replace(fs.scenarios()[1], duration_s=0.1, noise_sigma=0.0,
                           contrast_gain=0.55, brightness_offset=-12.0)
        result = trace(scenario, n_frames=3)
        logged = record(result)
        self.assertEqual(logged["atmosphere"], {
            "preset": "haze", "contrast_gain": 0.55, "contrast_gain_source": "user-defined",
            "brightness_offset": -12.0, "brightness_offset_source": "user-defined"})
        summary = summarise(build_log([result]))
        self.assertIn("atmosphere preset          haze", summary)
        self.assertIn("contrast gain            0.55 (user-defined)", summary)
        self.assertIn("brightness offset        -12 (user-defined)", summary)

if __name__ == "__main__":

    unittest.main()

