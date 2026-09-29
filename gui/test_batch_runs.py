"""TASK-A44: the batch of random starts. python -m unittest gui.test_batch_runs"""

import gc
import json
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

from core import fsoc_spike as fs
from core import scorecard
from gui import batch_runs
from gui.batch_runs import BatchRunner, BatchRuns
from gui.main import BeaconApp


class FakeFuture:
    """A future the test completes by hand. result() on one that is not done is the Tk thread
    blocking, and it fails the test."""

    def __init__(self, seed):
        self.seed, self._value, self._done, self._cancelled = seed, None, False, False
        self.cancel_calls = 0

    def finish(self, value):
        self._value, self._done = value, True

    def done(self):
        return self._done or self._cancelled

    def cancelled(self):
        return self._cancelled

    def cancel(self):
        self.cancel_calls += 1
        if not self._done:
            self._cancelled = True
        return self._cancelled

    def exception(self):
        if not self.done():
            raise AssertionError("exception() called on a future that is not done: the Tk thread blocks")
        return None if not isinstance(self._value, Exception) else self._value

    def result(self):
        if not self.done():
            raise AssertionError("result() called on a future that is not done: the Tk thread blocks")
        return self._value


class FakeExecutor:
    def __init__(self, workers):
        self.workers, self.futures, self.shutdowns = workers, [], []

    def submit(self, fn, job):
        self.assert_function(fn)
        future = FakeFuture(job[1])
        self.futures.append(future)
        return future

    @staticmethod
    def assert_function(fn):
        assert fn is batch_runs.run_start

    def shutdown(self, wait=True, cancel_futures=False):
        self.shutdowns.append((wait, cancel_futures))


def fake_measure(seed):
    """A per-start result with the fields summarize() reads; the seed decides the outcome."""
    ok = seed % 4 != 0
    return {"scenario": "fake", "seed": seed, "motion": "circular", "start_px": [1.0, 2.0],
            "acq_s": 0.5 + (seed % 8) * 0.4 if seed % 10 else None, "err_mean_px": 3.0,
            "err_p95_px": 4.0, "err_max_px": 5.0, "loss_visible_pct": 1.0, "loss_all_pct": 2.0,
            "reacq_reappear_s": 0.1, "reacq_declared_s": 0.2, "reacq_status": "measured",
            "source": "core", "disagree": [],
            "meets": {"acquisition": ok, "error": True, "loss": True, "reacquisition": True},
            "meets_strict": {"acquisition": ok, "error": True, "loss": True, "reacquisition": True}}


def factory_with(made):
    def make(workers):
        made.append(FakeExecutor(workers))
        return made[-1]
    return make


class PureTests(unittest.TestCase):
    def test_batch_equals_scorecard_measure_on_its_own_seeds(self):
        """Ten tuning seeds, scenario 12, through a real pool: what scorecard.measure() gives on
        the same run, value for value."""
        scenario, seeds = fs.annexure_default(), list(scorecard.SEEDS["tune"])
        runner = BatchRunner(scenario, seeds, workers=4)
        runner.start()
        deadline = time.monotonic() + 300
        while not runner.finished:
            self.assertLess(time.monotonic(), deadline, "the batch did not finish")
            runner.poll()
            time.sleep(0.05)
        self.assertEqual(runner.state, "done", runner.error)
        import dataclasses
        for m in runner.results():
            direct = scorecard.measure(dataclasses.replace(
                scenario, initial_target_location="random", seed=m["seed"]))
            self.assertEqual(m, direct, f"seed {m['seed']}")
        self.assertEqual([m["seed"] for m in runner.results()], seeds)

    def test_fresh_base_clears_every_seed_a_record_used(self):
        for now_ns in (0, 1, 10 ** 15, 10 ** 18, 1_790_000_000 * 10 ** 9, 2 ** 62):
            base = batch_runs.fresh_base(now_ns)
            batch_runs.check_seeds(base, max(batch_runs.CHOICES))
            self.assertGreaterEqual(base, batch_runs.SEED_FLOOR)
        base = batch_runs.fresh_base()
        self.assertTrue(batch_runs.SEED_FLOOR <= base < batch_runs.SEED_FLOOR + batch_runs.SEED_SPAN)

    def test_a_typed_base_cannot_reach_the_held_out_seeds(self):
        for base, n in ((5000, 20), (4950, 100), (5099, 20), (6000, 100), (5990, 200), (300, 20),
                        (0, 20), (9, 20), (110, 100), (100, 100)):
            with self.assertRaises(ValueError, msg=f"{base} x {n}"):
                batch_runs.check_seeds(base, n)
        self.assertEqual(batch_runs.check_seeds(1_000_000, 3), [1_000_000, 1_000_001, 1_000_002])

    def test_worker_count_is_four_or_cpus_minus_one(self):
        self.assertEqual([batch_runs.workers_for(c) for c in (1, 2, 3, 5, 16)], [1, 1, 2, 4, 4])

    def test_histogram_bins_the_times_and_counts_the_never(self):
        counts, over, never = batch_runs.histogram([0.0, 0.24, 0.25, 1.9, 2.0, 5.99, 6.0, 9.0, None])
        self.assertEqual(len(counts), 24)
        self.assertEqual((counts[0], counts[1], counts[7], counts[8], counts[23]), (2, 1, 1, 1, 1))
        self.assertEqual((over, never, sum(counts) + over + never), (2, 1, 9))

    def test_start_is_scorecards_random_start(self):
        sc = batch_runs.start_scenario(fs.annexure_default(), 1_000_007)
        self.assertEqual((sc.initial_target_location, sc.seed), ("random", 1_000_007))


class RunnerTests(unittest.TestCase):
    def runner(self, n=20, workers=2):
        made = []
        r = BatchRunner(fs.annexure_default(), range(1_000_000, 1_000_000 + n),
                        executor_factory=factory_with(made), workers=workers)
        r.start()
        return r, made[0]

    def test_poll_returns_at_once_and_never_waits_for_a_run(self):
        r, ex = self.runner()
        self.assertEqual(len(ex.futures), r.window)          # handed out ahead, not all 20
        for _ in range(50):                                  # nothing is done: poll must not wait
            t = time.perf_counter()
            self.assertEqual(r.poll(), "running")
            self.assertLess(time.perf_counter() - t, 0.05)
        self.assertEqual(len(ex.futures), r.window)
        self.assertEqual(r.runs, [])

    def test_finished_runs_are_collected_and_more_are_handed_out(self):
        r, ex = self.runner(n=6, workers=1)                  # window 2
        self.assertEqual(len(ex.futures), 2)
        ex.futures[0].finish(fake_measure(1_000_000))
        self.assertEqual(r.poll(), "running")
        self.assertEqual((len(r.runs), len(ex.futures)), (1, 3))
        for f in ex.futures[1:]:
            f.finish(fake_measure(f.seed))
        while len(ex.futures) < 6 or not all(f.done() for f in ex.futures):
            r.poll()
            for f in ex.futures:
                if not f.done():
                    f.finish(fake_measure(f.seed))
        self.assertEqual(r.poll(), "done")
        self.assertEqual([m["seed"] for m in r.results()], list(range(1_000_000, 1_000_006)))
        self.assertEqual(ex.shutdowns, [(True, False)])

    def test_cancel_stops_new_work_and_closes_the_pool_when_the_running_ones_end(self):
        r, ex = self.runner(n=20, workers=2)                 # window 4
        ex.futures[0].finish(fake_measure(1_000_000))
        r.poll()
        handed = len(ex.futures)
        r.cancel()
        self.assertEqual(r.state, "cancelling")
        self.assertTrue(all(f.cancel_calls == 1 for f in ex.futures[1:]))
        for _ in range(5):
            r.poll()
        self.assertEqual(len(ex.futures), handed, "work was handed out after Cancel")
        self.assertEqual(r.poll(), "cancelling" if any(not f.done() for f in ex.futures) else "cancelled")
        for f in ex.futures:
            if not f.done():
                f.finish(fake_measure(f.seed))
        self.assertEqual(r.poll(), "cancelled")
        self.assertEqual(len(ex.futures), handed)
        self.assertEqual(ex.shutdowns, [(True, False)])

    def test_a_worker_error_stops_the_batch_and_says_so(self):
        r, ex = self.runner()
        ex.futures[0].finish(RuntimeError("boom"))
        self.assertEqual(r.poll(), "error")
        self.assertIn("boom", str(r.error))
        self.assertEqual(ex.shutdowns, [(False, True)])


class WindowTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = tk.Tk()
        self.root.withdraw()
        self.made = []
        self.app = BeaconApp(self.root, autostart=False, outdir=self.directory.name, scenario_index=0)
        # the window's own batch, rebuilt on a fake pool so nothing here starts a process
        self.app.batch.close()
        self.batch = self.app.batch = BatchRuns(self.app, self.app.config_panel, row=9,
                                                executor_factory=factory_with(self.made))
        self.root.update_idletasks()

    def tearDown(self):
        self.app.close()
        self.directory.cleanup()
        self.app = self.root = self.batch = None
        gc.collect()

    def finish_all(self):
        ex = self.made[-1]
        while not (self.batch.runner.finished):
            for f in ex.futures:
                if not f.done():
                    f.finish(fake_measure(f.seed))
            self.batch._tick()
            self.batch.timer and self.root.after_cancel(self.batch.timer)
            self.batch.timer = None
        self.batch.timer = self.root.after(250, self.batch._tick)

    def test_button_runs_the_selected_scenario_and_locks_start_until_it_ends(self):
        self.app.scenario_name.set(self.app.catalog[12].name)
        self.app.load_scenario()
        self.batch.n.set("20")
        self.batch.begin()
        self.assertTrue(self.batch.busy)
        self.assertEqual(str(self.app.start_button.cget("state")), "disabled")
        self.assertEqual(str(self.batch.button.cget("state")), "disabled")
        self.assertEqual(str(self.batch.cancel_button.cget("state")), "normal")
        self.app.reset()                                    # Reset re-enables Start ...
        self.batch._tick()                                  # ... the next poll turns it off again
        self.assertEqual(str(self.app.start_button.cget("state")), "disabled")
        self.app.start()                                    # ... and Start does nothing
        self.assertEqual(self.app.phase, "ready")
        self.assertIsNone(self.app.session)
        self.assertIn("batch", self.app.message.get())
        self.assertEqual(self.batch.runner.scenario.name, self.app.catalog[12].name)
        self.assertEqual(self.batch.runner.total, 20)
        self.finish_all()
        self.assertEqual(self.batch.runner.state, "done")
        self.assertEqual(str(self.app.start_button.cget("state")), "normal")
        self.assertIsNotNone(self.batch.panel)

    def test_progress_line_and_a_poll_that_returns_at_once(self):
        self.batch.n.set("20")
        self.batch.begin()
        ex = self.made[-1]
        for f in ex.futures[:3]:
            f.finish(fake_measure(f.seed))
        t = time.perf_counter()
        self.batch._tick()
        self.assertLess(time.perf_counter() - t, 0.05)
        self.assertRegex(self.batch.line.get(), r"^3 of 20 starts, \d+ s$")
        self.batch.cancel()
        self.finish_all()

    def test_cancel_button_stops_handing_out_work(self):
        self.batch.n.set("200")
        self.batch.begin()
        ex = self.made[-1]
        handed = len(ex.futures)
        self.batch.cancel()
        self.assertEqual(str(self.batch.cancel_button.cget("state")), "disabled")
        for _ in range(4):
            for f in ex.futures:
                if not f.done():
                    f.finish(fake_measure(f.seed))
            self.batch._tick()
        self.assertEqual(len(ex.futures), handed)
        self.assertEqual(self.batch.runner.state, "cancelled")
        self.assertFalse(self.batch.busy)
        self.assertIsNone(self.batch.panel)
        self.assertIn("Cancelled", self.batch.line.get())
        self.assertEqual(str(self.app.start_button.cget("state")), "normal")

    def test_a_live_run_blocks_the_batch_button_and_the_click(self):
        self.app.start()
        self.assertEqual(self.app.phase, "running")
        self.batch._tick()
        self.assertEqual(str(self.batch.button.cget("state")), "disabled")
        self.batch.begin()
        self.assertFalse(self.batch.busy)
        self.assertEqual(self.made, [])
        self.assertIn("live run", self.batch.line.get())
        self.app.reset()
        self.batch._tick()
        self.assertEqual(str(self.batch.button.cget("state")), "normal")

    def test_result_panel_shows_k_of_n_wilson_ranges_and_saves_the_summary(self):
        self.batch.n.set("20")
        self.batch.seed_text.set("1234567")
        self.batch.begin()
        self.finish_all()
        panel = self.batch.panel
        runs = self.batch.runner.results()
        expected = scorecard.summarize(runs)
        for key, _ in batch_runs.TARGET_ROWS:
            f = expected[key]
            lo, hi = f["wilson95"]
            self.assertEqual(panel.rows[key][1:], (f"{f['k']} of {f['n']}", f"{100 * f['rate']:.0f}%",
                                                   f"{100 * lo:.0f}% to {100 * hi:.0f}%"))
        self.assertEqual(expected["all_four"]["k"], 15)
        self.root.update()
        self.assertLessEqual(panel.top.winfo_height(), self.root.winfo_screenheight())
        self.assertEqual([m["seed"] for m in runs], list(range(1234567, 1234587)))
        out = Path(self.directory.name, "batch.json")
        self.assertEqual(self.batch.save(str(out)), str(out))
        doc = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(doc["seed_base"], 1234567)
        self.assertEqual(doc["summary"], json.loads(json.dumps(expected)))
        self.assertEqual(len(doc["runs"]["rows"]), 20)
        self.assertFalse(Path(self.directory.name, "performance_log.json").exists())

    def test_a_typed_seed_base_in_a_held_out_range_is_refused(self):
        self.batch.n.set("20")
        self.batch.seed_text.set("5000")
        self.batch.begin()
        self.assertFalse(self.batch.busy)
        self.assertIn("earlier record", self.batch.line.get())

    def test_close_stops_the_poll_and_the_pool(self):
        self.batch.n.set("20")
        self.batch.begin()
        ex = self.made[-1]
        self.batch.close()
        self.assertIsNone(self.batch.timer)
        self.assertEqual(ex.shutdowns, [(False, True)])

class BrokenPoolTests(unittest.TestCase):
    def test_a_pool_that_refuses_work_ends_the_batch_as_an_error(self):
        # CodeRabbit on #134: submit() on a broken pool raises; the batch must not stay busy
        from gui.batch_runs import BatchRunner

        class Broken:
            def submit(self, *args, **kwargs):
                raise RuntimeError("pool broken")

            def shutdown(self, wait=True, cancel_futures=False):
                pass

        runner = BatchRunner(object(), [1001, 1002], executor_factory=lambda w: Broken(), workers=1)
        runner.start()
        self.assertEqual(runner.state, "error")
        self.assertTrue(runner.finished)
        self.assertIsInstance(runner.error, RuntimeError)


if __name__ == "__main__":
    unittest.main()
