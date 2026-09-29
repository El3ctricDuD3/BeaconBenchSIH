"""Self-check for TASK-A15: the learned spot scorer, selectable inside the shipped loop.

    python core/test_learned_in_loop.py

The default must stay the classical detector, so no published number moves. The learned one,
chosen by a scenario's `detector` field, must reproduce the learned arm of `ai_scorer.py`'s
published A/B through the same `run()` everything else uses. Training the scorer and one
600-frame scenario take about half a minute.
"""

import dataclasses
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402
from core import ai_scorer, scenario_io  # noqa: E402

PUBLISHED = json.loads((ROOT / "baseline" / "ai_scorer_results.json").read_text(encoding="utf-8"))
NAME = "random walk, lowlight"   # the one scenario the learned scorer converts, 13.14 -> 7.28 px


def test_default_is_classical():
    sc = fs.Scenario("default")
    assert sc.detector == "classical"
    det = fs.make_detector(sc)
    assert isinstance(det, fs.Detector), type(det)   # the classical default, with TASK-A28's low-light mode on
    # a misspelt name built in code must fail, not quietly run the classical detector
    try:
        fs.make_detector(dataclasses.replace(sc, detector="learnred"))
    except ValueError as e:
        assert "learnred" in str(e), e
    else:
        raise AssertionError("make_detector accepted an unknown detector name")


def test_learned_reproduces_the_published_ab():
    sc = next(s for s in fs.scenarios() if s.name == NAME)
    # the published A/B (baseline/ai_scorer_results.json) was measured with the tracker of 6047d87; TASK-A30's restart is on
    # since, so it is switched off here to reproduce that record, and put back
    saved, fs.Tracker.REVERSAL_RESTART = fs.Tracker.REVERSAL_RESTART, False
    try:
        r = fs.run(dataclasses.replace(sc, detector="learned"))
    finally:
        fs.Tracker.REVERSAL_RESTART = saved
    want = PUBLISHED["ai"][NAME]
    # ai_scorer.py writes each float rounded to 3 places, so that is the last published decimal
    for key in ("err_mean_px", "err_max_px", "err_p95_px", "loss_pct", "acq_s", "reacq_s"):
        got = r[key] if r[key] is None else round(r[key], 3)
        assert got == want[key], (key, got, want[key])


def test_field_round_trips_and_old_files_default():
    sc = dataclasses.replace(fs.scenarios()[0], detector="learned")
    assert scenario_io.from_dict(scenario_io.to_dict(sc)) == sc
    d = scenario_io.to_dict(fs.scenarios()[0])
    del d["run"]["detector"]              # a file written before TASK-A15
    assert scenario_io.from_dict(d).detector == "classical"
    d["run"]["detector"] = "neural"
    try:
        scenario_io.from_dict(d)
    except scenario_io.ScenarioFileError as e:
        assert "run.detector" in str(e), e
    else:
        raise AssertionError("an unknown detector name was accepted")


def test_learned_searches_a_frame_larger_than_the_sensor():
    # Bounded by the 640x480 constants, as it was before TASK-A15, the search covered the
    # top-left corner only and returned None for this beacon.
    rng = np.random.default_rng(5)
    img = rng.normal(30.0, 6.0, (2000, 2000)).astype(np.float32)
    yy, xx = np.mgrid[1180:1221, 1480:1521]
    img[1180:1221, 1480:1521] += 180.0 * np.exp(-((xx - 1500.4) ** 2 + (yy - 1200.3) ** 2) / (2 * 3.0 ** 2))
    d = ai_scorer.learned_detector().detect(img)
    assert d is not None and abs(d[0] - 1500.4) < 1.0 and abs(d[1] - 1200.3) < 1.0, d


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"\n{len(tests)} learned-in-loop checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
