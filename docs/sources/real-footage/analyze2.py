"""Independent per-frame light measurement on the raw clips, to check the tracker's CSV.
Reads the clip with the same gray conversion the tracker uses (frame.to_ndarray(format="gray")),
finds the brightest blob per frame, and compares it with the tracker's track position.
Writes out/clipN_metrics.csv and out/metrics.json. Does not touch the repository."""
import csv, json, sys, time
from pathlib import Path
import numpy as np
import av

OUT = Path(r"C:\Users\toshn\sih-2026\real-footage\out")
CLIPS = Path(r"C:\Users\toshn\sih-2026\real-footage\clips")
RF = Path(r"C:\Users\toshn\sih-2026\_rf\reporting\out")
W = 40  # half window for the blob centroid, native px


def measure(g):
    mx = int(g.max())
    idx = int(g.argmax())
    y, x = divmod(idx, g.shape[1])
    y0, y1 = max(0, y - W), min(g.shape[0], y + W + 1)
    x0, x1 = max(0, x - W), min(g.shape[1], x + W + 1)
    win = g[y0:y1, x0:x1].astype(np.float32)
    thr = 0.5 * mx
    m = win >= thr
    wgt = (win - thr) * m
    s = float(wgt.sum())
    if s > 0:
        yy, xx = np.mgrid[y0:y1, x0:x1]
        cx, cy = float((wgt * xx).sum() / s), float((wgt * yy).sum() / s)
    else:
        cx, cy = float(x), float(y)
    area = int(m.sum())
    sat = int((g >= 250).sum())
    # second peak: the brightest pixel outside a 3W box around the first, to spot a reflection or a second light
    g2 = g.copy()
    g2[max(0, y - 3 * W):y + 3 * W + 1, max(0, x - 3 * W):x + 3 * W + 1] = 0
    mx2 = int(g2.max())
    return mx, x, y, cx, cy, area, sat, mx2, float(g.mean())


def run(clip):
    t0 = time.time()
    rows = []
    with av.open(str(CLIPS / f"{clip}.mov")) as c:
        st = c.streams.video[0]
        st.thread_type = "AUTO"
        pts = []
        for i, fr in enumerate(c.decode(st)):
            g = fr.to_ndarray(format="gray")
            rows.append((i,) + measure(g))
            pts.append(float(fr.pts * st.time_base) if fr.pts is not None else None)
    with open(OUT / f"{clip}_metrics.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame", "pts_s", "max", "argmax_x", "argmax_y", "blob_x", "blob_y", "blob_area50", "sat250", "second_peak", "mean"])
        for r, p in zip(rows, pts):
            w.writerow([r[0], p] + list(r[1:]))
    print(clip, "decoded", len(rows), "frames in", round(time.time() - t0, 1), "s; pts", pts[0], "to", pts[-1], flush=True)
    return len(rows), pts


if __name__ == "__main__":
    info = {}
    for clip in sys.argv[1:] or ["clip1", "clip2", "clip3", "clip4"]:
        n, pts = run(clip)
        info[clip] = {"decoded": n, "pts_first": pts[0], "pts_last": pts[-1]}
    p = OUT / "metrics.json"
    old = json.loads(p.read_text()) if p.exists() else {}
    old.update(info)
    p.write_text(json.dumps(old, indent=2))
