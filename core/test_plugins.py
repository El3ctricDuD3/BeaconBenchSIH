import unittest
import dataclasses
import tempfile
from pathlib import Path

from core import fsoc_spike as fs
from core import scorecard
from core import plugins
from core import bench
from core import plugins_example

class TestPlugins(unittest.TestCase):
    def test_a_default_plugin_identical(self):
        # bench on scenario 0, seeds 0 to 2 gives identical per-start values
        base_sc = fs.scenarios()[0]
        
        bench_vals = []
        for i in range(3):
            sc = dataclasses.replace(base_sc, initial_target_location="random", seed=i)
            sc_kwargs = {f.name: getattr(sc, f.name) for f in dataclasses.fields(sc)}
            # Using default plugin "core"
            _, m, _ = bench._job((i, sc_kwargs, "core"))
            bench_vals.append(m)
            
        direct_vals = []
        for i in range(3):
            sc = dataclasses.replace(base_sc, initial_target_location="random", seed=i)
            m = scorecard.measure(sc)
            direct_vals.append(m)
            
        self.assertEqual(bench_vals, direct_vals)

    def test_b_example_plugin_different(self):
        # example plugin gives at least one different value
        # Using a scenario with acceleration (e.g. 5: target curve) so q matters
        base_sc = fs.scenarios()[5]
        sc = dataclasses.replace(base_sc, initial_target_location="random", seed=0)
        sc_kwargs = {f.name: getattr(sc, f.name) for f in dataclasses.fields(sc)}
        
        _, m_example, _ = bench._job((0, sc_kwargs, "core.plugins_example"))
        m_core = scorecard.measure(sc)
        
        # Check if they are exactly identical. If they are, it's a failure.
        # We delete 'disagree' from both since it contains string representations that might differ slightly,
        # but what we really care about are the numeric metrics.
        m_example.pop('disagree', None)
        m_core.pop('disagree', None)
        
        self.assertNotEqual(m_example, m_core)

    def test_c_using_restores_factory(self):
        original = fs.make_tracker
        
        class DummyPlugin:
            def make_tracker(self, sc, dt):
                return "dummy"
                
        plugin = DummyPlugin()
        
        with plugins.using(plugin):
            self.assertEqual(fs.make_tracker(None, None), "dummy")
            
        self.assertIs(fs.make_tracker, original)
        
        # Test after exception
        try:
            with plugins.using(plugin):
                self.assertEqual(fs.make_tracker(None, None), "dummy")
                raise ValueError("test")
        except ValueError:
            pass
            
        self.assertIs(fs.make_tracker, original)

if __name__ == "__main__":
    unittest.main()
