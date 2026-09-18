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


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"\n{len(tests)} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
