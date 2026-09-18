"""Self-check for the performance log.

    python reporting/test_performance_log.py

Uses synthetic run dicts in the shape `core.fsoc_spike.run()` returns, so it proves the
schema and the verdict logic in under a second instead of re-running the 15-second-per-
scenario simulation. The real numbers are proved by `verify.py`, which runs the suite.
"""

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402
from reporting.performance_log import (  # noqa: E402
    ISRO_REQUIRED_FIELDS, build_log, record, summarise, write_performance_log,
)

# A run meeting all five targets, and the published compound failure, values taken from
# baseline/scenario_baseline.json so the test fails if the schema stops describing them.
PASSING = {
    "scenario": "baseline clear circular", "frames": 600, "acq_s": 0.06666666666666667,
    "reacq_s": 0.8000000000000007, "err_mean_px": 0.11615, "err_max_px": 2.70180,
    "err_p95_px": 0.51611, "loss_pct": 4.333333333333334, "fps": 57.2694,
    "sat_pct": 1.3937282229965158,
}
FAILING = {
    "scenario": "WORST CASE all-max", "frames": 600, "acq_s": 0.06666666666666667,
    "reacq_s": 0.03333333333333499, "err_mean_px": 420.07, "err_max_px": 1106.95,
    "err_p95_px": 967.91, "loss_pct": 13.0, "fps": 33.98, "sat_pct": 92.0,
}
# A run that never locks. core.fsoc_spike.run() leaves `errs` empty, falls back to an
# all-NaN array, and nanmean of that is NaN. No committed scenario reaches this, but lane
# B's GUI calls write_performance_log() with live runs where it is easy to reach.
NO_LOCK = {
    "scenario": "no beacon in frame", "frames": 600, "acq_s": None, "reacq_s": None,
    "err_mean_px": float("nan"), "err_max_px": float("nan"), "err_p95_px": float("nan"),
    "loss_pct": 100.0, "fps": 61.4, "sat_pct": 0.0,
}


def _strict(text):
    """Parse JSON the way a strict consumer does: NaN and Infinity are not valid JSON."""
    def reject(tok):
        raise AssertionError(f"artefact contains the bare token {tok!r}, which is not JSON")
    return json.loads(text, parse_constant=reject)


def test_all_seven_isro_fields_present_and_carry_units():
    for raw in (PASSING, FAILING):
        x = record(raw)
        for isro_name, key in ISRO_REQUIRED_FIELDS.items():
            assert key in x, f"{raw['scenario']}: missing {isro_name!r} (key {key!r})"
            assert x[key] is not None, f"{raw['scenario']}: {key} is None"
            # units live in the name, so an evaluator never has to guess
            assert key.endswith(("_s", "_px", "_pct", "_second")), \
                f"{key} does not carry its unit"
        assert x["mean_tracking_error_px"] == raw["err_mean_px"]


def test_derived_fields_are_exact():
    x = record(PASSING)
    assert x["simulation_duration_s"] == 600 / fs.FPS_NOMINAL == 20.0
    assert x["lock_retention_rate_pct"] == 100.0 - PASSING["loss_pct"]
    # run() defines fps as frames / t_compute, so this inverts to the compute time exactly
    assert abs(x["processing_time_s"] - 600 / PASSING["fps"]) < 1e-12
    assert abs(x["processing_time_per_frame_ms"] - 1000 / PASSING["fps"]) < 1e-9


def test_verdicts_match_core():
    assert record(PASSING)["verdict"] == "PASS"
    assert record(PASSING)["targets_met"] == "5/5"
    assert record(FAILING)["verdict"] == "FAIL"
    # core scores four machine-independent targets plus FPS; agreement is asserted inside
    # record(), this just proves the failing case really is scored as failing
    assert fs.verdict(FAILING)[0] < 5


def test_failing_run_names_which_targets_it_missed():
    x = record(FAILING)
    missed = {t["target"] for t in x["targets"] if t["verdict"] == "FAIL"}
    assert "mean tracking error" in missed, missed
    assert "target loss" in missed, missed
    text = summarise(build_log([PASSING, FAILING]))
    assert "WORST CASE all-max" in text
    assert "FAIL" in text
    assert "420.07" in text, "the published failure boundary must appear unrounded"
    assert "1/2" in text, "the header must state how many scenarios met every target"


def test_write_produces_both_artefacts():
    with tempfile.TemporaryDirectory() as d:
        jp, sp = write_performance_log([PASSING, FAILING], d)
        assert jp.exists() and sp.exists()
        log = json.loads(jp.read_text(encoding="utf-8"))
        assert log["scenarios_meeting_all_targets"] == "1/2"
        assert len(log["runs"]) == 2
        summary = sp.read_text(encoding="utf-8")
        # the whole point: verdict visible without parsing JSON
        assert "VERDICT:" in summary and "ISRO target" in summary


def test_no_lock_run_emits_valid_json_not_nan():
    x = record(NO_LOCK)
    # every required field is still present, explicitly null rather than missing
    for isro_name, key in ISRO_REQUIRED_FIELDS.items():
        assert key in x, f"missing {isro_name!r} (key {key!r})"
    assert x["mean_tracking_error_px"] is None
    assert x["max_tracking_error_px"] is None
    assert x["verdict"] == "FAIL"
    with tempfile.TemporaryDirectory() as d:
        jp, sp = write_performance_log([NO_LOCK], d)
        raw = jp.read_text(encoding="utf-8")
        assert "NaN" not in raw, "bare NaN token written to the artefact"
        log = _strict(raw)
        assert log["runs"][0]["mean_tracking_error_px"] is None
        summary = sp.read_text(encoding="utf-8")
        assert "nan" not in summary.lower(), "summary printed 'nan' instead of unavailable"
        assert "unavailable" in summary


def test_simulation_duration_annotation_uses_the_nominal_rate():
    # duration is frames / FPS_NOMINAL, so annotating it with the measured processing rate
    # made the line contradict itself: 600 frames at 56.3 FPS is 10.7 s, not 20 s
    text = summarise(build_log([PASSING]))
    assert f"600 frames at {fs.FPS_NOMINAL:.0f} FPS nominal" in text, text
    assert f"at {PASSING['fps']:.1f} FPS)" not in text


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"\n{len(tests)} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
