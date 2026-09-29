"""Self-check for the TASK-A20 lock-integrity flag.

    python core/test_lock_integrity.py

Each test below is shown failing on a planted defect by
`a9-measurements/a20-scratch/mutation_check.sh` (its output is quoted in the PR description
and in a9-measurements/a20-notes.md); this file states only what should be true of the
correct code. The last four tests (sealed held-out scoring, the started marker, I1, I3) were
added after PR #90's review.
"""

import json
import math
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

import core.lock_integrity_study as study  # noqa: E402
from core.lock_integrity import FROZEN, LockIntegrityMonitor, grid_flags, row_arrays  # noqa: E402


def test_unlocked_frame_gets_no_claim():
    mon = LockIntegrityMonitor()
    assert mon.update(False, None, None) is None
    assert mon.update(False, None, (1.0, 2.0, 50.0)) is None


def test_b0_baseline_is_suspect_exactly_when_no_acceptable_detection():
    # B0 (tasks/TASK-A20.md): s_min = Tracker.SNR_FLOOR 5.0, r_px unbounded, k 1. Built
    # explicitly, not from FROZEN, which the freeze commit later points at the selected
    # configuration (s_min=0, r_px=unbounded, k=1) rather than at B0.
    mon = LockIntegrityMonitor(s_min=5.0, r_px=float("inf"), k=1)
    # locked, no detection at all: no evidence, suspect
    assert mon.update(True, (10.0, 10.0), None) is True
    # locked, detection far away (unbounded R admits it anyway): verified
    assert mon.update(True, (10.0, 10.0), (500.0, 500.0, 9.0)) is False
    # locked, detection below the SNR floor: suspect
    assert mon.update(True, (10.0, 10.0), (10.0, 10.0, 4.99)) is True
    # locked, detection at or above the floor, at any distance (R is unbounded): verified
    assert mon.update(True, (10.0, 10.0), (10.0, 10.0, 5.0)) is False


def test_evidence_requires_the_detection_within_r_px():
    mon = LockIntegrityMonitor(s_min=0.0, r_px=10.0, k=1)
    assert mon.update(True, (0.0, 0.0), (0.0, 9.9, 1.0)) is False    # 9.9 px: within R, verified
    assert mon.update(True, (0.0, 0.0), (0.0, 10.1, 1.0)) is True    # 10.1 px: outside R, suspect


def test_evidence_requires_snr_at_or_above_s_min():
    mon = LockIntegrityMonitor(s_min=8.0, r_px=float("inf"), k=1)
    assert mon.update(True, (0.0, 0.0), (0.0, 0.0, 7.999)) is True   # below s_min: suspect
    assert mon.update(True, (0.0, 0.0), (0.0, 0.0, 8.0)) is False    # at s_min: verified


def test_k_requires_that_many_consecutive_evidence_frames():
    mon = LockIntegrityMonitor(s_min=0.0, r_px=0.0, k=3)
    good = (0.0, 0.0, 100.0)   # exactly on the track, always "evidence" at r_px=0
    assert mon.update(True, (0.0, 0.0), good) is True     # run 1 < 3: suspect
    assert mon.update(True, (0.0, 0.0), good) is True     # run 2 < 3: suspect
    assert mon.update(True, (0.0, 0.0), good) is False    # run 3 >= 3: verified
    assert mon.update(True, (0.0, 0.0), good) is False    # run 4 >= 3: still verified


def test_run_resets_to_zero_on_every_unlocked_frame():
    mon = LockIntegrityMonitor(s_min=0.0, r_px=0.0, k=2)
    good = (0.0, 0.0, 100.0)
    assert mon.update(True, (0.0, 0.0), good) is True      # run 1
    assert mon.update(True, (0.0, 0.0), good) is False     # run 2: verified
    assert mon.update(False, None, None) is None           # lock drops: run resets to 0
    assert mon.update(True, (0.0, 0.0), good) is True       # run 1 again, not 3: suspect


def test_a_frame_without_evidence_breaks_the_run_even_while_still_locked():
    mon = LockIntegrityMonitor(s_min=5.0, r_px=float("inf"), k=2)
    assert mon.update(True, (0.0, 0.0), (0.0, 0.0, 10.0)) is True    # run 1 < 2: suspect
    assert mon.update(True, (0.0, 0.0), None) is True                # no detection: run 0, suspect
    assert mon.update(True, (0.0, 0.0), (0.0, 0.0, 10.0)) is True    # run 1 again < 2: suspect


def test_grid_flags_matches_update_frame_by_frame():
    """Instrument check I1 (tasks/TASK-A20.md): the per-frame flag a replayed
    LockIntegrityMonitor produces equals grid_flags' column at the same settings, on every
    frame. Checked on a synthetic sequence exercising locks, drops, near/far detections and
    weak/strong SNR, and again on 3 of the pre-registered grid's actual corners."""
    rng = np.random.default_rng(20260928)
    n = 400
    locked = rng.random(n) > 0.15
    has_det = rng.random(n) > 0.2
    snr = np.where(has_det, rng.uniform(0.0, 25.0, n), 0.0)
    dist = np.where(has_det, rng.uniform(0.0, 30.0, n), np.nan)

    configs = [(5.0, float("inf"), 1), (8.0, 10.0, 2), (0.0, 3.0, 4), (20.0, 20.0, 6)]
    for s_min, r_px, k in configs:
        mon = LockIntegrityMonitor(s_min=s_min, r_px=r_px, k=k)
        replayed = []
        for i in range(n):
            det = None if not has_det[i] else (0.0, float(dist[i]), float(snr[i]))
            track = (0.0, 0.0) if locked[i] else None
            replayed.append(mon.update(bool(locked[i]), track, det))
        grid = grid_flags(locked, snr, dist, [s_min], [r_px], [k])[:, 0, 0, 0]
        for i in range(n):
            want = replayed[i] if locked[i] else False   # grid_flags reads False, not None
            assert bool(grid[i]) == bool(want), (s_min, r_px, k, i, replayed[i], grid[i])


def test_row_arrays_matches_trace_row_shape():
    """row_arrays() reads exactly the keys trace() rows carry (core/fsoc_spike.py never
    changes, so this fixture is the reporting schema, not core's)."""
    rows = [
        {"locked": False, "snr": None, "centroid": None, "track": None},
        {"locked": True, "snr": 12.0, "centroid": (5.0, 5.0), "track": (5.0, 6.0)},
        {"locked": True, "snr": None, "centroid": None, "track": (5.0, 6.0)},
    ]
    locked, snr, dist = row_arrays(rows)
    assert list(locked) == [False, True, True]
    assert snr[0] == 0.0 and snr[1] == 12.0
    assert math.isnan(dist[0]) and math.isnan(dist[2])
    assert abs(dist[1] - 1.0) < 1e-9


def _synthetic_sequence(n=400, seed=7):
    rng = np.random.default_rng(seed)
    locked = rng.random(n) > 0.15
    has_det = rng.random(n) > 0.2
    snr = np.where(has_det, rng.uniform(0.0, 25.0, n), 0.0)
    dist = np.where(has_det, rng.uniform(0.0, 30.0, n), np.nan)
    pop = np.where(locked, rng.choice(["A", "C", "W"], n), "")
    return locked, snr, dist, pop


def test_report_scoring_of_chosen_configs_equals_their_slices_of_the_full_grid():
    """PR #90 review: the sealed held-out run scores only the chosen configuration and B0.
    Its counts must equal those configurations' slices of the 200-config grid (so the
    held-out numbers cannot move), and no other configuration may be computed."""
    locked, snr, dist, pop = _synthetic_sequence()
    configs = [FROZEN, study.b0_config(), dict(s_min=8, r_px=10, k=2)]
    full = study._score(locked, snr, dist, pop)
    seen, real = [], study.li.grid_flags

    def spy(*a):
        seen.append(tuple(len(x) for x in a[3:]))
        return real(*a)

    study.li.grid_flags = spy
    try:
        part = study._score(locked, snr, dist, pop, configs)
    finally:
        study.li.grid_flags = real
    assert seen == [(1, 1, 1)] * len(configs), seen
    for label in "ACW":
        assert part[label][1] == full[label][1]
        assert part[label][0].shape == (len(configs), 1, 1)
        for n, c in enumerate(configs):
            i, j, k = (study.S_MIN_GRID.index(c["s_min"]), study.R_PX_GRID.index(c["r_px"]),
                       study.K_GRID.index(c["k"]))
            assert part[label][0][n, 0, 0] == full[label][0][i, j, k], (label, c)


def test_report_marks_the_held_out_data_used_before_scoring_any_of_it():
    """PR #90 review: a run that dies after it has started reading held-out data must still
    leave the marker, and an off-grid --config is refused before any marker is written."""
    real_marker, real_run = study.SEAL_MARKER, study.run_family

    def crash(*a, **k):
        raise RuntimeError("simulated crash mid-run")

    with tempfile.TemporaryDirectory() as tmp:
        study.SEAL_MARKER = Path(tmp) / "sub" / "HELD-OUT-USED.json"
        study.run_family = crash
        try:
            try:
                study.main(["--report", "--unseal", "t", "--config", '{"s_min": 1, "r_px": 3, "k": 1}'])
                raise AssertionError("an off-grid config was accepted")
            except SystemExit:
                pass
            assert not study.SEAL_MARKER.exists()
            try:
                study.main(["--report", "--unseal", "t"])
                raise AssertionError("the simulated crash did not propagate")
            except RuntimeError:
                pass
            assert json.loads(study.SEAL_MARKER.read_text(encoding="utf-8"))["status"] == "started"
            try:
                study.main(["--report", "--unseal", "again"])
                raise AssertionError("a second held-out run was allowed")
            except SystemExit as e:
                assert "second run" in str(e)
        finally:
            study.SEAL_MARKER, study.run_family = real_marker, real_run


def test_i1_check_passes_on_the_monitors_rows_and_catches_a_flipped_flag():
    locked, snr, dist, _ = _synthetic_sequence()
    mon = LockIntegrityMonitor()
    rows = []
    for i in range(len(locked)):
        det = None if np.isnan(dist[i]) else (0.0, float(dist[i]), float(snr[i]))
        rows.append({"locked": bool(locked[i]),
                     "lock_suspect": mon.update(bool(locked[i]), (0.0, 0.0) if locked[i] else None, det)})
    study._check_i1(rows, locked, snr, dist)
    i = int(np.flatnonzero(locked)[0])
    rows[i]["lock_suspect"] = not rows[i]["lock_suspect"]
    try:
        study._check_i1(rows, locked, snr, dist)
    except AssertionError:
        return
    raise AssertionError("the I1 check did not notice a flipped flag")


def test_rates_assert_i3_every_rate_lies_in_zero_one():
    ok = {c: (np.ones((1, 1, 1), dtype=np.int64), 4) for c in "ACW"}
    study.rates(ok)
    bad = dict(ok, A=(np.full((1, 1, 1), 5, dtype=np.int64), 4))      # 5 flagged of 4: rate 1.25
    try:
        study.rates(bad)
    except AssertionError:
        return
    raise AssertionError("I3 was not asserted")


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"\n{len(tests)} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
