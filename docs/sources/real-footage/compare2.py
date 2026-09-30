"""Join the tracker CSV (reporting/out/frames_clipN.csv, made by analyze.py through the documented --video command)
with the independent per-frame light measurement (clipN_metrics.csv, analyze2.py). Prints and saves a summary."""
import csv, json
from pathlib import Path
import numpy as np

OUT = Path(r"C:\Users\toshn\sih-2026\real-footage\out")
RF = Path(r"C:\Users\toshn\sih-2026\_rf\reporting\out")


def load(p):
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def runs(mask, t):
    """contiguous True runs -> list of (t_start, t_end, n)"""
    out, s = [], None
    for i, m in enumerate(mask):
        if m and s is None:
            s = i
        if (not m or i == len(mask) - 1) and s is not None:
            e = i if m else i - 1
            out.append((round(t[s], 2), round(t[e], 2), e - s + 1))
            s = None
    return out


res = {}
for clip in ["clip1", "clip2", "clip3", "clip4"]:
    tr = load(RF / f"frames_{clip}.csv")
    me = load(OUT / f"{clip}_metrics.csv")
    n = len(tr)
    assert n == len(me), (n, len(me))
    t = np.array([float(r["time_s"]) for r in tr])
    lk = np.array([r["locked"] == "1" for r in tr])
    sus = np.array([r["lock_suspect"] not in ("", "0", "False") for r in tr])
    tx = np.array([float(r["track_x_px"]) if r["track_x_px"] else np.nan for r in tr])
    ty = np.array([float(r["track_y_px"]) if r["track_y_px"] else np.nan for r in tr])
    mx = np.array([float(r["max"]) for r in me])
    bx = np.array([float(r["blob_x"]) for r in me])
    by = np.array([float(r["blob_y"]) for r in me])
    area = np.array([float(r["blob_area50"]) for r in me])
    sat = np.array([float(r["sat250"]) for r in me])
    sec = np.array([float(r["second_peak"]) for r in me])
    base = float(np.median(mx[:90]))
    vis = mx >= 0.5 * base
    d = np.hypot(tx - bx, ty - by)
    s = {"frames": n, "locked": int(lk.sum()), "lock_share": round(float(lk.mean()), 4),
         "first_lock_s": float(t[lk][0]) if lk.any() else None,
         "unlocked_runs": runs(~lk, t),
         "lock_suspect_frames": int(sus.sum()), "suspect_runs": runs(sus, t),
         "baseline_max_0_3s": base,
         "max_min_max_all": [float(mx.min()), float(mx.max())],
         "light_hidden_runs_(max<50%base)": runs(~vis, t),
         "median_blob_area50": float(np.median(area)), "median_sat250": float(np.median(sat)),
         "second_peak_over_max_median": round(float(np.median(sec / np.maximum(mx, 1))), 3),
         "second_peak_over_max_p95": round(float(np.percentile(sec / np.maximum(mx, 1), 95)), 3)}
    both = lk & vis
    dv = d[both]
    s["locked_and_visible"] = int(both.sum())
    s["dist_track_to_blob_px"] = {"median": round(float(np.median(dv)), 2), "p95": round(float(np.percentile(dv, 95)), 2),
                                  "max": round(float(dv.max()), 1),
                                  ">10px": int((dv > 10).sum()), ">25px": int((dv > 25).sum()), ">50px": int((dv > 50).sum())}
    s["locked_but_hidden_frames"] = int((lk & ~vis).sum())
    s["visible_but_unlocked_frames"] = int((~lk & vis).sum())
    s["far_runs_(locked,visible,d>25)"] = runs(both & (d > 25), t)
    # around the cover: state per 0.2 s from 12 s to 20 s where the light is hidden or the lock changes
    win = (t >= 12) & (t <= 20)
    s["snr_median_locked"] = float(np.median([float(r["snr"]) for r, l in zip(tr, lk) if l and r["snr"]]))
    s["worst_frames_by_dist"] = [int(i) for i in np.argsort(-np.where(both, d, -1))[:5]]
    res[clip] = s
    print(f"== {clip}")
    for k, v in s.items():
        print(" ", k, v)

(OUT / "compare2.json").write_text(json.dumps(res, indent=2))
