"""TASK-A20: tune the lock-integrity flag's thresholds on tuning data, freeze them, then
score the frozen flag once on held-out data. Implements tasks/TASK-A20.md's pre-registration
exactly; it does not choose the rule, the grid, or the bar.

    python core/lock_integrity_study.py --tune [--workers 4] [--out FILE.json]
    python core/lock_integrity_study.py --report --unseal "reason" [--out FILE.json]
    python core/lock_integrity_study.py --quick        # a few cells, smoke test, writes nothing

Tuning data, run once, every one of the 200 pre-registered configurations scored from it:
  VIDEO-tune  the six distinct videos in a10-videos/ (seed 7, 640x480/1920x1080/2000x2000,
              with and without the forced dropout)
  SIM-tune    core/hard_conditions.py's four conditions on its four motions, seeds 0-9
              (160 cells of 600 frames)
Held-out data, run once ever, at the frozen configuration and the registered baseline B0
only (no other configuration is ever scored on it):
  VIDEO-report  a10-videos-report/ (seeds 11-15, with and without dropout, 10 videos)
  SIM-report    the same 160-cell design, seeds 10-19

A locked frame is one of three populations, scored against ground truth (simulated sources
know it; the report videos know their own blackout from their .truth.json sidecar):
  A  false lock: the beacon is truly absent (the forced dropout, |t - sc.induce_loss_at_s|
     < 0.45 s, or the true centre outside the frame)
  C  correct lock: present, and the reported position within 10 px of the truth
  W  wrong lock: present, and more than 10 px off
Recall on false locks = flagged(A) / |A|. False alarms = flagged(C) / |C|, pooled over
frames within a family. W's flagged share is reported, not in the bar.

--report refuses without --unseal, and refuses a second time (a marker file records that
the held-out data has been used, written BEFORE any of it is read with status "started" and
rewritten "completed" once the report is out, so a run that crashes still counts as used):
the report videos and SIM-report seeds have been used before to measure tracking and speed,
never to choose this threshold, and that must stay true after tonight.
"""

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

import core.fsoc_spike as fs  # noqa: E402
import core.hard_conditions as hc  # noqa: E402
import core.lock_integrity as li  # noqa: E402
from core.video_io import VideoFrameSource  # noqa: E402
import reporting.performance_log as pl  # noqa: E402


class _TruthVideoSource:
    """`VideoFrameSource`, except `truth()` answers from the `.truth.json` sidecar every
    video this task reads carries (`core/fullscreen_video.py`'s `make_video()` always
    writes one). Plain `VideoFrameSource.truth()` always returns `None`: a video ISRO
    actually supplies has no ground truth, and that must stay true on that path. These
    tuning and report videos are ours, generated with the truth recorded beside them, and
    tasks/TASK-A20.md is explicit: 'the synthetic report videos know their blackout.'
    Scoring only; nothing here reaches the tracker or the detector, same as `trace()`'s
    own `source.truth(t)` calls on every other path.
    """

    def __init__(self, path):
        self._src = VideoFrameSource(str(path))
        truths = json.loads(Path(path).with_suffix(".truth.json").read_text(encoding="utf-8"))
        self._truths = [tuple(v) for v in truths]
        self.steerable = self._src.steerable
        self.fps = self._src.fps
        self.n_frames = self._src.n_frames

    def frame(self, t, pan, tilt):
        return self._src.frame(t, pan, tilt)

    def truth(self, t):
        i = max(0, min(int(round(t * self.fps)), self.n_frames - 1))
        return self._truths[i]

    def close(self):
        self._src.close()

VIDEO_DIR_TUNE = ROOT.parent / "a10-videos"
VIDEO_DIR_REPORT = ROOT.parent / "a10-videos-report"
SEAL_MARKER = ROOT.parent / "a9-measurements" / "a20-scratch" / "HELD-OUT-USED.json"

# The pre-registration's grid: 8 x 5 x 5 = 200 configurations, all of it evaluated.
S_MIN_GRID = (0, 5, 6, 8, 10, 12, 15, 20)
R_PX_GRID = (3, 5, 10, 20, float("inf"))
K_GRID = (1, 2, 3, 4, 6)
assert len(S_MIN_GRID) * len(R_PX_GRID) * len(K_GRID) == 200

VIDEO_SCENE = dict(motion="figure8", atmosphere="haze", noise_sigma=10)
VIDEO_DURATION_S = 10.0
VIDEO_DROPOUT_AT_S = 5.0
VIDEO_NO_DROPOUT_AT_S = 1.0e9
WITHIN_PX = 10.0


def video_scenario(w, h, seed, dropout):
    """Exactly core/fullscreen_video.py's scenario(), without touching its module-global
    SCENE (parallel workers must not share mutable state)."""
    return fs.Scenario(f"video {w}x{h} seed{seed}{' dropout' if dropout else ''}",
                       width=w, height=h, duration_s=VIDEO_DURATION_S,
                       induce_loss_at_s=VIDEO_DROPOUT_AT_S if dropout else VIDEO_NO_DROPOUT_AT_S,
                       seed=seed, **VIDEO_SCENE)


def video_path(directory, w, h, seed, dropout):
    return directory / f"fullscreen-{w}x{h}-seed{seed}-10s{'-dropout' if dropout else ''}.mp4"


def build_video_cells(directory, sizes, seeds):
    cells = []
    for w, h in sizes:
        for seed in seeds:
            for dropout in (False, True):
                p = video_path(directory, w, h, seed, dropout)
                label = f"VIDEO {w}x{h} seed{seed}{' dropout' if dropout else ''}"
                cells.append((label, p, video_scenario(w, h, seed, dropout)))
    return cells


def build_sim_cells(seeds):
    cells = []
    for cond, kw in hc.CONDITIONS.items():
        for m in hc.MOTIONS:
            for s in seeds:
                label = f"SIM {cond} | {m} | {s}"
                cells.append((label, {**kw, "motion": m, "seed": s}))
    return cells


def _populations(rows, sc):
    """'A'/'C'/'W' per locked frame, '' for an unlocked one (never scored). Truth is used
    only to score, never fed back into the flag."""
    pop = []
    for r in rows:
        if not r["locked"]:
            pop.append("")
            continue
        truth = r["truth"]
        occluded = abs(r["time_s"] - sc.induce_loss_at_s) < 0.45
        outside = truth is None or not (0 <= truth[0] <= sc.width and 0 <= truth[1] <= sc.height)
        if occluded or outside:
            pop.append("A")
        else:
            err = r["error_px"]
            pop.append("C" if (err is not None and err <= WITHIN_PX) else "W")
    return np.array(pop)


def _score(locked, snr, dist, pop, configs=None):
    """flagged/total per population. Tuning (`configs` None): the whole 200-config grid at
    once, flagged shaped (8, 5, 5). The sealed held-out run: only the configurations given
    (the chosen one and B0), each scored on its own, flagged shaped (len(configs), 1, 1); no
    other configuration is ever computed on held-out data."""
    if configs is None:
        suspect = li.grid_flags(locked, snr, dist, S_MIN_GRID, R_PX_GRID, K_GRID)  # (n, 8, 5, 5)
    else:
        suspect = np.stack(
            [li.grid_flags(locked, snr, dist, [c["s_min"]], [c["r_px"]], [c["k"]])[:, 0, 0, 0]
             for c in configs], axis=1)[:, :, None, None]                # (n, len(configs), 1, 1)
    out = {}
    for label in "ACW":
        mask = pop == label
        total = int(mask.sum())
        flagged = suspect[mask].sum(axis=0) if total else np.zeros(suspect.shape[1:], dtype=np.int64)
        out[label] = (flagged.astype(np.int64), total)
    return out


def _check_i1(rows, locked, snr, dist):
    """I1 (tasks/TASK-A20.md): the per-frame flag in the performance-log rows equals the grid
    evaluator's output at the monitor's settings (li.FROZEN) on every frame of the run. An
    unlocked frame carries no claim (None) in the rows and reads False in the grid."""
    f = li.FROZEN
    want = li.grid_flags(locked, snr, dist, [f["s_min"]], [f["r_px"]], [f["k"]])[:, 0, 0, 0]
    got = np.array([r["lock_suspect"] is True for r in rows])
    assert np.array_equal(want, got), f"I1: {int((want != got).sum())} of {len(rows)} frames differ"
    assert all((r["lock_suspect"] is None) == (not r["locked"]) for r in rows), \
        "I1: a claim on an unlocked frame, or none on a locked one"


def video_job(args):
    label, path, sc = args[:3]
    configs = args[3] if len(args) > 3 else None   # the sealed held-out run passes its configs
    src = _TruthVideoSource(path)
    r = pl.trace(sc, source=src)
    src.close()
    rows = r["rows"]
    locked, snr, dist = li.row_arrays(rows)
    pop = _populations(rows, sc)
    _check_i1(rows, locked, snr, dist)
    scored = _score(locked, snr, dist, pop, configs)
    # I2 (tasks/TASK-A20.md): the committed false-lock counts are over EVERY occluded
    # frame, locked or not (baseline/fullscreen_video.json's own "absent_frames" /
    # "absent_frames_reported_locked"). Population A above is the different, narrower
    # count this task's metrics use: occluded frames the tracker ALSO reports locked on
    # (it is exactly "absent_frames_reported_locked"), because recall is only defined
    # over locked frames.
    occluded_all = np.array([abs(r["time_s"] - sc.induce_loss_at_s) < 0.45 for r in rows])
    occ_idx = np.where(occluded_all)[0]
    meta = {"absent_frames": int(len(occ_idx)),
            "absent_frames_reported_locked": int(sum(rows[i]["locked"] for i in occ_idx))}
    return label, {k: (v[0].tolist(), v[1]) for k, v in scored.items()}, meta


def sim_job(args):
    label, kwargs = args[:2]
    configs = args[2] if len(args) > 2 else None
    sc = fs.Scenario(label, **kwargs)
    r = pl.trace(sc)
    rows = r["rows"]
    locked, snr, dist = li.row_arrays(rows)
    pop = _populations(rows, sc)
    _check_i1(rows, locked, snr, dist)
    scored = _score(locked, snr, dist, pop, configs)
    return label, {k: (v[0].tolist(), v[1]) for k, v in scored.items()}, None


def run_family(jobs, job_fn, workers):
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=workers, max_tasks_per_child=1) as ex:
        results = list(ex.map(job_fn, jobs))
    dt = time.perf_counter() - t0
    tot = {c: (0, 0) for c in "ACW"}      # the flagged arrays take their shape from the jobs
    per_cell = {}
    metas = {}
    for label, scored, meta in results:
        per_cell[label] = scored
        if meta is not None:
            metas[label] = meta
        for c in "ACW":
            flagged, total = scored[c]
            f0, t0c = tot[c]
            tot[c] = (f0 + np.array(flagged, dtype=np.int64), t0c + total)
    return tot, per_cell, metas, dt


def _safe_div(num, den):
    return np.divide(num, den, out=np.zeros_like(num, dtype=float), where=den > 0)


def rates(tot):
    a_flag, a_tot = tot["A"]
    c_flag, c_tot = tot["C"]
    w_flag, w_tot = tot["W"]
    out = {
        "recall_false_locks": _safe_div(a_flag.astype(float), a_tot),
        "false_alarm_rate": _safe_div(c_flag.astype(float), c_tot),
        "wrong_lock_flagged_share": _safe_div(w_flag.astype(float), w_tot),
        "a_total": int(a_tot), "c_total": int(c_tot), "w_total": int(w_tot),
    }
    for name in ("recall_false_locks", "false_alarm_rate", "wrong_lock_flagged_share"):
        # I3 (tasks/TASK-A20.md): every rate lies in [0, 1], asserted here
        assert ((out[name] >= 0.0) & (out[name] <= 1.0)).all(), f"I3: {name} outside [0, 1]"
    return out


def select_config(video_rates, sim_rates):
    """tasks/TASK-A20.md's selection rule, fixed before any held-out run."""
    recall_v, false_v = video_rates["recall_false_locks"], video_rates["false_alarm_rate"]
    recall_s, false_s = sim_rates["recall_false_locks"], sim_rates["false_alarm_rate"]
    feasible = (false_v <= 0.02) & (false_s <= 0.02)
    recall_min = np.minimum(recall_v, recall_s)
    false_max = np.maximum(false_v, false_s)
    both_90 = (recall_v >= 0.90) & (recall_s >= 0.90)

    cells = []
    for i, s_min in enumerate(S_MIN_GRID):
        for j, r_px in enumerate(R_PX_GRID):
            for k_i, k in enumerate(K_GRID):
                cells.append(dict(s_min=s_min, r_px=r_px, k=k,
                                  feasible=bool(feasible[i, j, k_i]),
                                  both_90=bool(both_90[i, j, k_i]),
                                  recall_min=float(recall_min[i, j, k_i]),
                                  false_max=float(false_max[i, j, k_i]),
                                  recall_v=float(recall_v[i, j, k_i]), false_v=float(false_v[i, j, k_i]),
                                  recall_s=float(recall_s[i, j, k_i]), false_s=float(false_s[i, j, k_i])))

    def tie_key_max(c):     # higher is better; matches "smaller K, larger R, smaller s_min"
        r_px = c["r_px"] if c["r_px"] != float("inf") else 1e18
        return (c["recall_min"], -c["false_max"], -c["k"], r_px, -c["s_min"])

    feas = [c for c in cells if c["feasible"]]
    if feas:
        best = max(feas, key=tie_key_max)
        tier = "feasible: false alarms <= 2.0% on both tuning families"
    else:
        both = [c for c in cells if c["both_90"]]
        if both:
            def tie_key_min(c):
                r_px = c["r_px"] if c["r_px"] != float("inf") else 1e18
                return (c["false_max"], c["k"], -r_px, c["s_min"])
            best = min(both, key=tie_key_min)
            tier = "fallback: both recalls >= 90%, lowest max false-alarm rate"
        else:
            best = max(cells, key=lambda c: c["recall_min"] - c["false_max"])
            tier = "fallback: highest min(recall) - max(false alarms)"
    return best, tier, cells


def b0_config():
    return dict(s_min=5.0, r_px=float("inf"), k=1)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--tune", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--unseal", metavar="REASON", help="required with --report")
    ap.add_argument("--quick", action="store_true", help="a few cells only; writes nothing")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--config", help="JSON s_min/r_px/k to score with --report; default FROZEN")
    args = ap.parse_args(argv)

    if args.quick:
        video_cells = build_video_cells(VIDEO_DIR_TUNE, [(640, 480)], [7])[:1]
        sim_cells = build_sim_cells([0])[:2]
        v_tot, v_cells, v_meta, v_dt = run_family(video_cells, video_job, 1)
        s_tot, s_cells, _, s_dt = run_family(sim_cells, sim_job, 1)
        print(f"quick: 1 video ({v_dt:.1f}s), 2 sim cells ({s_dt:.1f}s)")
        print("video A/C/W totals:", {c: v_tot[c][1] for c in "ACW"}, "meta", v_meta)
        print("sim   A/C/W totals:", {c: s_tot[c][1] for c in "ACW"})
        print("quick run: a smoke test, not a result; nothing written")
        return 0

    if args.report:
        if not args.unseal:
            raise SystemExit("--report refuses to run without --unseal \"reason\": "
                              "the report videos and SIM-report seeds have been used before "
                              "(TASK-A10, the video speed runs) but never to choose this "
                              "threshold, and this script does not spend that a second time "
                              "without a stated reason.")
        if SEAL_MARKER.exists():
            prior = json.loads(SEAL_MARKER.read_text(encoding="utf-8"))
            raise SystemExit(f"--report refuses a second run: held-out data was already used "
                              f"at {prior['when']} ({prior['reason']}; status "
                              f"{prior.get('status', 'completed')}); see {SEAL_MARKER}. "
                              f"A second use cannot change the verdict (tasks/TASK-A20.md).")
        cfg = json.loads(args.config) if args.config else li.FROZEN
        if not isinstance(cfg, dict) or not {"s_min", "r_px", "k"} <= cfg.keys():
            raise SystemExit(f"--config must be a JSON object with s_min, r_px, k; got {cfg!r}")
        # An off-grid --config is refused BEFORE any held-out frame is read (it used to be
        # caught only after the whole run had been scored).
        if cfg["s_min"] not in S_MIN_GRID or cfg["r_px"] not in R_PX_GRID or cfg["k"] not in K_GRID:
            raise SystemExit(f"--config {cfg} is not on the pre-registered grid")
        # The marker goes down BEFORE any held-out frame is read: a crash, an interrupt or a
        # failed --out write after this point still leaves it, so a second run stays refused.
        marker = {"when": time.strftime("%Y-%m-%d %H:%M"), "reason": args.unseal, "config": cfg,
                  "out": str(args.out) if args.out else None, "status": "started"}
        SEAL_MARKER.parent.mkdir(parents=True, exist_ok=True)
        SEAL_MARKER.write_text(json.dumps(marker, indent=1), encoding="utf-8")
        print(f"HELD-OUT RUN (sealed): reason={args.unseal!r} config={cfg}")
        # Only the chosen configuration and the registered baseline B0 are scored on held-out
        # data; the other 198 grid points are never computed.
        configs = [cfg, b0_config()]
        video_cells = [j + (configs,) for j in
                       build_video_cells(VIDEO_DIR_REPORT, [(2000, 2000)], range(11, 16))]
        sim_cells = [j + (configs,) for j in build_sim_cells(hc.SEEDS["report"])]
        v_tot, v_cells, v_meta, v_dt = run_family(video_cells, video_job, args.workers)
        s_tot, s_cells, _, s_dt = run_family(sim_cells, sim_job, args.workers)

        def at_config(tot, n):      # arrays are (2, 1, 1): row 0 the chosen config, row 1 B0
            r = rates(tot)
            return {kk: (float(v[n, 0, 0]) if hasattr(v, "shape") else v) for kk, v in r.items()}

        v_rates, s_rates = at_config(v_tot, 0), at_config(s_tot, 0)
        out = {"mode": "report", "unseal_reason": args.unseal, "config": cfg,
              "video": v_rates, "sim": s_rates,
              "video_b0": at_config(v_tot, 1), "sim_b0": at_config(s_tot, 1),
              "video_meta": v_meta, "video_wall_s": v_dt, "sim_wall_s": s_dt,
              "video_cells": {k: {c: v[c] for c in "ACW"} for k, v in v_cells.items()},
              "sim_cell_count": len(s_cells)}
        print(json.dumps({k: v for k, v in out.items() if k not in ("video_cells",)}, indent=1,
                         default=str))
        if args.out:
            args.out.write_text(json.dumps(out, indent=1, default=str) + "\n", encoding="utf-8")
            print(f"wrote {args.out}")
        SEAL_MARKER.write_text(json.dumps({**marker, "status": "completed"}, indent=1),
                               encoding="utf-8")
        return 0

    # --tune (default)
    video_cells = build_video_cells(VIDEO_DIR_TUNE, [(640, 480), (1920, 1080), (2000, 2000)], [7])
    sim_cells = build_sim_cells(hc.SEEDS["tune"])
    print(f"VIDEO-tune: {len(video_cells)} cells; SIM-tune: {len(sim_cells)} cells; "
          f"grid {len(S_MIN_GRID)}x{len(R_PX_GRID)}x{len(K_GRID)} = "
          f"{len(S_MIN_GRID)*len(R_PX_GRID)*len(K_GRID)} configurations")
    v_tot, v_cells, v_meta, v_dt = run_family(video_cells, video_job, args.workers)
    s_tot, s_cells, _, s_dt = run_family(sim_cells, sim_job, args.workers)
    print(f"VIDEO-tune wall {v_dt:.1f}s; SIM-tune wall {s_dt:.1f}s")
    v_rates, s_rates = rates(v_tot), rates(s_tot)
    print("VIDEO-tune totals: A", v_rates["a_total"], "C", v_rates["c_total"], "W", v_rates["w_total"])
    print("SIM-tune totals:   A", s_rates["a_total"], "C", s_rates["c_total"], "W", s_rates["w_total"])
    for label, meta in v_meta.items():
        print(f"  I2 {label}: absent {meta['absent_frames']}, reported locked "
              f"{meta['absent_frames_reported_locked']}")

    best, tier, cells = select_config(v_rates, s_rates)
    print(f"\nSELECTED: s_min={best['s_min']} r_px={best['r_px']} k={best['k']}  ({tier})")
    print(f"  VIDEO-tune: recall {best['recall_v']:.4f}  false-alarm {best['false_v']:.4f}")
    print(f"  SIM-tune:   recall {best['recall_s']:.4f}  false-alarm {best['false_s']:.4f}")

    b0 = b0_config()
    bi, bj, bk = S_MIN_GRID.index(b0["s_min"]), R_PX_GRID.index(b0["r_px"]), K_GRID.index(b0["k"])
    print(f"\nB0 (trivial baseline) at the same tuning data: "
          f"VIDEO recall {v_rates['recall_false_locks'][bi,bj,bk]:.4f} "
          f"false {v_rates['false_alarm_rate'][bi,bj,bk]:.4f};  "
          f"SIM recall {s_rates['recall_false_locks'][bi,bj,bk]:.4f} "
          f"false {s_rates['false_alarm_rate'][bi,bj,bk]:.4f}")

    out = {"mode": "tune", "selected": best, "tier": tier,
          "video_totals": {c: (v_tot[c][0].tolist(), v_tot[c][1]) for c in "ACW"},
          "sim_totals": {c: (s_tot[c][0].tolist(), s_tot[c][1]) for c in "ACW"},
          "video_meta": v_meta, "video_wall_s": v_dt, "sim_wall_s": s_dt,
          "grid": {"s_min": S_MIN_GRID, "r_px": [None if x == float("inf") else x for x in R_PX_GRID],
                   "k": K_GRID},
          "all_candidates": cells}
    if args.out:
        args.out.write_text(json.dumps(out, indent=1, default=str) + "\n", encoding="utf-8")
        print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
