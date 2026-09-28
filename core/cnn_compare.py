"""TASK-A17 after its held-out runs: the grids side by side, and the network's fail-safe property.

Reads the held-out records already written, each run once (baseline/cnn_results.json,
hard_conditions_cnn.json, hard_conditions_learned.json), and classical's published grid
(hard_conditions.json, as on main), and writes baseline/cnn_compare.json:

- "grid": the pre-registered comparison (b), cell by cell and by condition.
- "secondary_failsafe": NOT PRE-REGISTERED, and it decides nothing. Nilay asked on 2026-09-28,
  in a message that reached TASK-A17 only after its held-out runs had started (14:09), whether
  the network is ever worse than classical. Per held-out run: better, equal or worse than
  classical on mean error, target loss, re-acquisition and targets met (the grid's `holds`), and
  every override split into helped, neutral or hurt. The records keep no frames, so each held-out
  run with an override (only the compound worst case at report seed 19) is rerun here, classical
  and network, frame by frame; the rerun must reproduce that run's record or nothing is written.
  Those reruns also read loss on the visible frames after the first lock and re-acquisition from
  the beacon's reappearance (TASK-A24's measures) beside the published two.

    python core/cnn_compare.py
"""
import dataclasses
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "core")]
from core import cnn_detector as cnn  # noqa: E402

fs = cnn.fs     # the simulator module the network's detector is built on
B = ROOT / "baseline"
TOL = 1e-9      # a smaller difference is float noise between two runs: equal
NEUTRAL_PX = 1.0  # an override whose detection is within this of classical's distance is neutral
KEEP = ("acq_s", "reacq_s", "err_mean_px", "err_p95_px", "err_max_px", "loss_pct", "sat_pct")


def load(name):
    return json.loads((B / name).read_text(encoding="utf-8"))


def verdict(x, c, met):
    """better, equal or worse than classical c: worse on any of the four is worse."""
    worse, better, odd = [], [], []
    for k, sense in (("err_mean_px", -1), ("loss_pct", -1), ("reacq_s", -1), (met, 1)):
        a, b = x[k], c[k]
        if a is None or b is None:
            if (a is None) != (b is None):
                odd.append(k)
            continue
        d = sense * (float(a) - float(b))
        if d > TOL:
            better.append(k)
        elif d < -TOL:
            worse.append(k)
    return ("worse" if worse else "better" if better else "equal"), worse, better, odd


def grid():
    C = {c["cell"]: c for c in load("hard_conditions.json")["after"]}
    N = {c["cell"]: c for c in load("hard_conditions_cnn.json")["cells"]}
    L = {c["cell"]: c for c in load("hard_conditions_learned.json")["cells"]}
    assert set(C) == set(N) == set(L) and len(C) == 161
    by_cond, by_motion = {}, {}
    for n in C:
        cond, motion = n.split(" | ")[:2]
        for key, table in ((cond, by_cond), (f"{cond} | {motion}", by_motion)):
            row = table.setdefault(key, {"cells": 0, "classical": 0, "learned": 0, "cnn": 0})
            row["cells"] += 1
            for d, R in (("classical", C), ("learned", L), ("cnn", N)):
                row[d] += bool(R[n]["holds"])
    diff = {k: max(abs(N[n][k] - C[n][k]) for n in C if None not in (N[n][k], C[n][k]))
            for k in KEEP if k != "sat_pct" and k in C[next(iter(C))]}
    out = {"by_condition": by_cond, "by_condition_and_motion": by_motion,
           "all_cells": {k: sum(r[k] for r in by_cond.values()) for k in ("cells", "classical", "learned", "cnn")},
           "cnn_vs_classical_max_abs_diff": diff,
           "cnn_none_mismatches": [n for n in C for k in ("acq_s", "reacq_s") if (N[n][k] is None) != (C[n][k] is None)],
           "holds_changed": {d: {"gained": sorted(n for n in C if R[n]["holds"] and not C[n]["holds"]),
                                 "lost": sorted(n for n in C if C[n]["holds"] and not R[n]["holds"])}
                             for d, R in (("learned", L), ("cnn", N))}}
    return out, C, N, L


class _Rec(fs.Tracker):
    """fsoc_spike.Tracker, keeping each frame's state after its step; run() keeps none."""
    rows, src = [], None

    def step(self, z, snr):
        out = super().step(z, snr)
        _Rec.rows.append((bool(self.locked), tuple(map(float, self.pos)) if self.locked else None,
                          tuple(map(float, _Rec.src.truth(None))),
                          None if z is None else (float(z[0]), float(z[1]))))
        return out


def per_frame(sc, det):
    src, tracker = fs.SceneFrameSource(sc), fs.Tracker
    _Rec.rows, _Rec.src, fs.Tracker = [], src, _Rec
    try:
        r = fs.run(sc, source=src, detector=det)
    finally:
        fs.Tracker = tracker
    rows = _Rec.rows
    assert len(rows) == r["frames"], "one tracker step per frame"
    dt, n = 1.0 / src.fps if getattr(src, "fps", None) else fs.DT, len(rows)
    locked = [row[0] for row in rows]
    occluded = [abs(i * dt - sc.induce_loss_at_s) < 0.45 for i in range(n)]
    was, lost_at, reacq = False, None, None            # run()'s own re-acquisition, from the rows
    for i, lk in enumerate(locked):
        if was and not lk:
            lost_at = i * dt
        if not was and lk and lost_at is not None and reacq is None:
            reacq = i * dt - lost_at
        was = lk
    errs = [math.dist(row[1], row[2]) for row in rows if row[0]]
    assert abs(sum(errs) / len(errs) - r["err_mean_px"]) < 1e-9 and reacq == r["reacq_s"]
    first = locked.index(True)
    visible = [i for i in range(first, n) if not occluded[i]]
    back = max(i for i in range(n) if occluded[i]) + 1
    relock = next((i for i in range(back, n) if locked[i]), None)
    m = {"loss_all_frames_pct": r["loss_pct"],
         "loss_visible_after_first_lock_pct": 100.0 * sum(not locked[i] for i in visible) / len(visible),
         "reacq_from_loss_declaration_s": r["reacq_s"],
         "reacq_from_reappearance_s": None if relock is None else (relock - back) * dt}
    return r, rows, m


def rerun(name, worst, rec):
    sc = dataclasses.replace(worst, name=name, seed=int(name.rsplit("|", 1)[1]))
    rc, rows_c, mc = per_frame(sc, None)
    det = cnn.cnn_detector(flat_top=(sc.target_shape == "square"))
    rn, rows_n, mn = per_frame(sc, det)
    for d, r in (("classical", rc), ("cnn", rn)):
        for k in KEEP:
            got = None if r[k] is None else round(r[k], 3)
            if got != rec[d][name][k]:
                sys.exit(f"STOP: the rerun of {name} does not reproduce the record: {d} {k} {got} "
                         f"against {rec[d][name][k]}; nothing written")
    if det.overrides != rec["cnn"][name]["overrides"]:
        sys.exit(f"STOP: overrides {det.overrides} against the record's {rec['cnn'][name]['overrides']}")
    k0 = det.overrides[0]
    frames = []
    for k in det.overrides:
        gt, zn = rows_n[k][2], rows_n[k][3]
        # before the first override both runs are the same run, so classical's detection on that
        # frame is exactly what the network overrode; after it the runs part and there is none
        zc = rows_c[k][3] if k == k0 and rows_c[:k] == rows_n[:k] else None
        dn = math.dist(zn, gt)
        dc = None if zc is None else math.dist(zc, gt)
        kind = None if dc is None else ("neutral" if abs(dn - dc) <= NEUTRAL_PX
                                        else "helped" if dn < dc else "hurt")
        frames.append({"frame": k, "t_s": round(k * fs.DT, 3), "track_locked_before": rows_n[k - 1][0],
                       "classical_detection_to_truth_px": dc, "network_detection_to_truth_px": dn,
                       "kind": kind})
    after = range(k0, len(rows_n))
    return {"rerun_reproduces_record": True, "frames": len(rows_n), "overrides": frames,
            "measures": {"classical": mc, "cnn": mn},
            "after_first_override": {
                "frames": len(after),
                "classical_unlocked": sum(not rows_c[i][0] for i in after),
                "cnn_unlocked": sum(not rows_n[i][0] for i in after),
                "cnn_first_unlocked_frame": next((i for i in after if not rows_n[i][0]), None),
                "classical_first_unlocked_frame": next((i for i in after if not rows_c[i][0]), None),
                "first_frame_track_differs": next((i for i in after if rows_c[i][:2] != rows_n[i][:2]), None)}}


def main():
    g, C, N, L = grid()
    res = load("cnn_results.json")
    ab = res["ab"]
    w = ab["worst_case_report_seeds"]
    names = [n for n in ab["classical"] if n != "scenarios_meeting_four_targets"]
    sets = {"(a) the 12 published": [(n, ab["classical"][n], ab["learned"][n], ab["cnn"][n], "det_met") for n in names],
            "(b) the grid, 161 cells": [(n, C[n], L[n], N[n], "holds") for n in C],
            "(d) worst case, seeds 10 to 19": [(n, w["classical"][n], w["learned"][n], w["cnn"][n], "det_met")
                                               for n in w["classical"]]}
    fsafe = {}
    for s, rows in sets.items():
        fsafe[s] = {}
        for d, j in (("cnn", 3), ("learned", 2)):
            v = {r[0]: verdict(r[j], r[1], r[4]) for r in rows}
            fsafe[s][d] = {k: sum(x[0] == k for x in v.values()) for k in ("better", "equal", "worse")}
            fsafe[s][d]["worse_runs"] = {n: x[1] for n, x in v.items() if x[0] == "worse"}
            fsafe[s][d]["better_runs"] = {n: x[2] for n, x in v.items() if x[0] == "better"}
            fsafe[s][d]["incomparable_fields"] = {n: x[3] for n, x in v.items() if x[3]}
    fsafe["all held-out runs"] = {d: {k: sum(fsafe[s][d][k] for s in sets) for k in ("better", "equal", "worse")}
                                  for d in ("cnn", "learned")}
    ov = {"(a)": sum(len(ab["cnn"][n]["overrides"]) for n in names),
          "(b)": len(load("hard_conditions_cnn.json")["overrides"]),
          "(d)": {n: r["overrides"] for n, r in w["cnn"].items() if r["overrides"]}}
    assert ov["(a)"] == 0 and ov["(b)"] == 0, "only (d) is rerun; an override elsewhere needs its own"
    worst = next(s for s in fs.scenarios() if s.name.startswith("WORST"))
    reruns = {n: rerun(n, worst, w) for n in ov["(d)"]}
    kinds = [f["kind"] for r in reruns.values() for f in r["overrides"]]
    out = {"note": __doc__.strip().splitlines()[0] + " Classical's grid: hard_conditions.json['after'].",
           "grid": g,
           "secondary_failsafe": {
               "label": "SECONDARY ANALYSIS, NOT PRE-REGISTERED; it decides nothing",
               "rules": {"worse": "worse than classical on any of mean error, target loss, re-acquisition, "
                                  "targets met (grid: holds), by more than %g" % TOL,
                         "override": "helped if the network's detection is nearer the truth than classical's "
                                     "on that frame by more than %g px, hurt if farther, else neutral" % NEUTRAL_PX},
               "by_set": fsafe, "overrides": ov,
               "override_kinds": {k: kinds.count(k) for k in ("helped", "neutral", "hurt")},
               "reruns_frame_by_frame": reruns}}
    (B / "cnn_compare.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"grid_all": g["all_cells"], "by_condition": g["by_condition"],
                      "max_abs_diff": g["cnn_vs_classical_max_abs_diff"],
                      "none_mismatches": len(g["cnn_none_mismatches"]),
                      "holds_changed": {d: {k: len(v) for k, v in x.items()} for d, x in g["holds_changed"].items()},
                      "failsafe": fsafe, "overrides": ov, "kinds": out["secondary_failsafe"]["override_kinds"],
                      "reruns": reruns}, indent=1))


if __name__ == "__main__":
    main()
