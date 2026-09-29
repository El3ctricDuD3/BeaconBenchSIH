"""Identity under distractors: does a second beacon steal the lock?

The annexure's parameter table says "Number of Targets: 1, mandatory", remark "multiple
optional", so one target satisfies the specification. The reason to build this anyway is the
Functional Objective, which asks for a system that "autonomously detects, **identifies**, and
continuously tracks a **designated** moving target". Identification only means something when
there is something else on screen to confuse.

The failure this measures is specific and nastier than losing lock: a coarse stage that
silently follows the wrong source hands fine pointing a confident, precise, wrong answer.
Mean tracking error cannot distinguish that from noise-driven loss, because both produce a
large error against the designated target. So the swap is counted separately.

    python multi_target_run.py

Dependencies: numpy, PIL. Writes multi_target_results.json.
"""

import json
import math

import numpy as np

import fsoc_spike as fs

SEPARATIONS_DEG = (0.15, 0.30, 0.50, 0.80, 1.20)
DURATION_S = 20.0


class IdentityDetector(fs.Detector):
    """Detector with a designation rule and prediction-based association.

    Opt-in subclass, exactly like `ai_scorer.AIDetector`. The eleven annexure scenarios keep
    using the unmodified `Detector`, so this cannot regress them and `verify.py` proves it.

    The stock detector fails identity in two distinct places, both visible in its own code:

      unlocked: `argmax` over the whole frame. With two identical beacons it takes whichever
                is momentarily brighter, so which target is "designated" is decided by noise.
      locked:   `argmax` inside a +/-70 px region of interest around the prediction. A
                distractor entering that window can win on a noise excursion, and the track
                transfers silently.

    Both fixes are identity-aware rather than sensitivity-tightening, which matters: raising
    the threshold until distractors vanish would also drop the real beacon in the noisy
    scenarios, trading a measured failure for an unmeasured one.

      designation: among candidates above threshold, take the one nearest a supplied
                   DESIGNATION HINT: the bearing the terminal has been told to expect. A
                   coarse stage is never asked to guess which source is meant; it is given
                   an approximate direction from ephemeris or an uplink, and its job is to
                   find and hold the source there. The hint carries a stated error so it is
                   not simply the answer handed back.

                   A first attempt used boresight as the hint and failed 5 of 5, because in
                   this scene the distractor is placed between boresight and the designated
                   target by construction. That was a flaw in the test geometry rather than
                   in the tracker, and it is recorded here because it is exactly the kind of
                   self-inflicted result that otherwise gets reported as a finding.
      association: once locked, take the candidate nearest the PREDICTED position, not the
                   brightest. Brightness does not carry identity. Continuity does.
    """

    def __init__(self, hint_px=None, k=6.0, win=9):
        super().__init__(k=k, win=win)
        #: expected target position in pixels, or None to fall back to boresight
        self.hint_px = hint_px

    def _candidates(self, sm, med, thr, region=None):
        """Local maxima above threshold, as (x, y, value)."""
        if region is None:
            x0, y0, x1, y1 = 0, 0, fs.W, fs.H
        else:
            x0, y0, x1, y1 = region
        sub = sm[y0:y1, x0:x1]
        if sub.shape[0] < 3 or sub.shape[1] < 3:
            return []
        c = sub[1:-1, 1:-1]
        peak = ((c >= sub[:-2, 1:-1]) & (c >= sub[2:, 1:-1]) &
                (c >= sub[1:-1, :-2]) & (c >= sub[1:-1, 2:]) & (c > thr))
        ys, xs = np.nonzero(peak)
        return [(int(x + 1 + x0), int(y + 1 + y0), float(c[y, x])) for y, x in zip(ys, xs)]

    def detect(self, img, predict=None, roi=fs.SEARCH_ROI_PX):
        f = img.astype(np.float32)
        med = float(np.median(f))
        mad = float(np.median(np.abs(f - med))) + 1e-6
        sigma = 1.4826 * mad
        acc = np.zeros_like(f)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                acc += np.roll(np.roll(f, dy, axis=0), dx, axis=1)
        sm = acc / 9.0
        thr = med + self.k * (sigma / 3.0)

        if predict is not None:
            px, py = predict
            roi = getattr(predict, "roi", roi)
            region = (int(max(0, px - roi)), int(max(0, py - roi)),
                      int(min(fs.W, px + roi + 1)), int(min(fs.H, py + roi + 1)))
            cands = self._candidates(sm, med, thr, region)
            if not cands:
                return None
            ix, iy, _ = min(cands, key=lambda c: (c[0] - px) ** 2 + (c[1] - py) ** 2)
        else:
            cands = self._candidates(sm, med, thr)
            if not cands:
                return None
            bx, by = self.hint_px if self.hint_px else (fs.W / 2.0, fs.H / 2.0)
            ix, iy, _ = min(cands, key=lambda c: (c[0] - bx) ** 2 + (c[1] - by) ** 2)

        w = self.win
        y0, y1 = max(0, iy - w), min(fs.H, iy + w + 1)
        x0, x1 = max(0, ix - w), min(fs.W, ix + w + 1)
        patch = np.clip(sm[y0:y1, x0:x1] - med, 0, None)
        tot = float(patch.sum())
        if tot <= 1e-6:
            return None
        yy, xx = np.mgrid[y0:y1, x0:x1]
        cx = float((patch * xx).sum() / tot)
        cy = float((patch * yy).sum() / tot)
        snr = (float(sm[iy, ix]) - med) / (sigma / 3.0)
        return cx, cy, snr


def run_with_identity(sc, detector=None, tracker="stock"):
    """Run one scenario and report both tracking error and identity.

    A frame counts as a SWAP when the tracker holds a lock and its position is closer to a
    distractor's truth than to the designated target's. That is deliberately strict: being
    nearer the wrong target is the definition of having the wrong one, regardless of whether
    the absolute error happens to look tolerable.
    """
    src = fs.SceneFrameSource(sc)
    det = detector if detector is not None else fs.make_detector(sc)
    # TASK-A30b: "stock" is the study as committed; "factory" builds the tracker the application builds
    trk = fs.make_tracker(sc, fs.DT) if tracker == "factory" else fs.Tracker()
    ctl = fs.Controller()
    pan = tilt = 0.0
    n = int(sc.duration_s * fs.FPS_NOMINAL)

    errs, locked_frames, swap_frames = [], 0, 0
    first_swap_s = None
    # Two different failures hide inside a raw swap count and they need different fixes:
    #   designation failure: it locked the wrong target at acquisition and never had the
    #                        right one. Separation is irrelevant; it simply had no rule for
    #                        which target was meant.
    #   identity failure:    it acquired the correct target and later transferred to a
    #                        distractor. That is the one separation should predict.
    first_lock_on_wrong = None
    transfers = 0
    prev_on_designated = None

    for i in range(n):
        t = i * fs.DT
        img = src.frame(t, pan, tilt)
        truths = src.all_truth_px()
        d = det.detect(img, predict=trk.pos if trk.locked else None)
        trk.step((d[0], d[1]) if d else None, d[2] if d else 0.0)

        if trk.locked and truths:
            locked_frames += 1
            px, py = trk.pos
            dists = [math.hypot(px - tx, py - ty) for tx, ty in truths]
            errs.append(dists[0])
            on_designated = not (len(dists) > 1 and min(dists[1:]) < dists[0])
            if not on_designated:
                swap_frames += 1
                if first_swap_s is None:
                    first_swap_s = t
            if first_lock_on_wrong is None:
                first_lock_on_wrong = not on_designated
            if prev_on_designated and not on_designated:
                transfers += 1
            prev_on_designated = on_designated

        if trk.x is not None:
            dpan, dtilt = ctl.update(trk.x[0] - fs.W / 2.0, trk.x[1] - fs.H / 2.0)
        else:
            dpan = dtilt = 0.0
        pan = max(-fs.GIMBAL_LIMIT_DEG, min(fs.GIMBAL_LIMIT_DEG, pan + dpan))
        tilt = max(-fs.GIMBAL_LIMIT_DEG, min(fs.GIMBAL_LIMIT_DEG, tilt + dtilt))
        trk.ego_shift(dpan, dtilt)

    a = np.array(errs) if errs else np.array([float("nan")])
    row = {
        "locked_frames": locked_frames,
        "swap_frames": swap_frames,
        "swap_rate_pct": round(100.0 * swap_frames / locked_frames, 2) if locked_frames else None,
        "first_swap_s": round(first_swap_s, 3) if first_swap_s is not None else None,
        "locked_wrong_target_at_acquisition": first_lock_on_wrong,
        "mid_track_transfers": transfers,
        "err_mean_px": round(float(np.nanmean(a)), 3),
        "err_p95_px": round(float(np.nanpercentile(a, 95)), 3),
    }
    if tracker == "factory":
        row["reversal_restarts"] = int(getattr(trk, "restarts", 0))
    return row


def main(separations=SEPARATIONS_DEG, duration_s=DURATION_S, write=True, tracker="stock", out="multi_target_results.json"):
    print(__doc__.strip().split("\n\n")[0])
    print()

    ctrl = run_with_identity(fs.Scenario("single target, control", motion="circular",
                                         duration_s=duration_s), tracker=tracker)
    print(f"  control, one target: err {ctrl['err_mean_px']:.3f} px, "
          f"{ctrl['locked_frames']} locked frames, swap rate n/a")
    print()
    sep_px = fs.DEG_PER_PX
    print(f"  {'sep':>10} {'detector':<9}{'in px':>7}{'wrong@acq':>10}{'transfers':>11}"
          f"{'swap rate':>11}{'err mean':>11}{'locked':>9}")
    print("  " + "-" * 80)

    rows = []
    for sep in separations:
        sc0 = fs.Scenario("probe", motion="circular", n_targets=2, distractor_sep_deg=sep)
        probe = fs.SceneFrameSource(sc0)
        probe.frame(0.0, 0.0, 0.0)
        tx, ty = probe.all_truth_px()[0]
        # designation hint carries a deliberate 20 px error so it is a direction to look in,
        # not the answer handed back to the detector
        hint = (tx + 20.0, ty - 20.0)
        for label, mk in (("stock", lambda: None),
                          ("identity", lambda: IdentityDetector(hint_px=hint))):
            sc = fs.Scenario(f"two targets, {sep} deg apart", motion="circular",
                             n_targets=2, distractor_sep_deg=sep, duration_s=duration_s)
            r = run_with_identity(sc, mk(), tracker)
            r["separation_deg"] = sep
            r["separation_px"] = round(sep / sep_px, 1)
            r["detector"] = label
            rows.append(r)
            wrong = "YES" if r["locked_wrong_target_at_acquisition"] else "no"
            print(f"  {sep:>8.2f} d {label:<9}{r['separation_px']:>7.0f}{wrong:>10}"
                  f"{r['mid_track_transfers']:>11}{r['swap_rate_pct']:>10.2f}%"
                  f"{r['err_mean_px']:>11.3f}{r['locked_frames']:>9}", flush=True)

    print()
    for label in ("stock", "identity"):
        g = [r for r in rows if r["detector"] == label]
        wa = sum(1 for r in g if r["locked_wrong_target_at_acquisition"])
        rr = sum(r.get("reversal_restarts", 0) for r in g)
        wt = sum(1 for r in g if r["mid_track_transfers"] > 0)
        sw = sum(r["swap_frames"] for r in g)
        lk = sum(r["locked_frames"] for r in g)
        print(f"  {label:<9} wrong target at acquisition {wa} of {len(g)}, "
              f"transferred mid-track {wt} of {len(g)}, "
              f"{100.0*sw/lk:.2f}% of all locked frames on the wrong target"
              + (f", reversal restarts {rr}" if tracker == "factory" else ""))
    print()
    print("  These are different faults. Locking the wrong target at acquisition is not a")
    print("  confusion problem and separation does not predict it: the system has no rule")
    print("  for which target is designated, so it takes whichever it finds. Mid-track")
    print("  transfer is the identity problem proper.")

    if not write:
        return rows
    with open(out, "w") as f:
        json.dump({"note": (
            "Swap = a locked frame whose tracker position is closer to a distractor's truth "
            "than to the designated target's. Distractors are identical in brightness and "
            "size to the designated target; a dimmer one would make the test meaningless. "
            "n_targets defaults to 1, so the annexure's eleven scenarios are unaffected."),
            "control_single_target": ctrl, "rows": rows}, f, indent=1)
    print(f"\nwrote {out}")
    return rows


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--tracker", choices=("stock", "factory"), default="stock",
                    help="stock: fs.Tracker() as committed; factory: fs.make_tracker(sc, dt), the application's (TASK-A30b)")
    ap.add_argument("--set", action="append", default=[], metavar="Class.ATTR=VALUE",
                    help="switches, as core/hard_conditions.py takes them, e.g. Tracker.REVERSAL_CONFIRM=True")
    ap.add_argument("--out", help="record to write (default multi_target_results.json, or ..._factory.json with --tracker factory)")
    ap.add_argument("--quick", action="store_true",
                    help="smoke test on the smallest input; writes nothing")
    # --quick: one separation, 2 s. Proves the script runs and writes nothing;
    # the numbers mean nothing.
    args = ap.parse_args()
    for spec in args.set:
        target, sep, value = spec.partition("=")
        cls, _, attr = target.partition(".")
        owner = getattr(fs, cls, None)
        if not sep or owner is None or not hasattr(owner, attr):
            ap.error(f"--set {spec}: expected Class.ATTR=VALUE naming an attribute of core/fsoc_spike.py")
        current = getattr(owner, attr)
        if isinstance(current, bool):
            # bool("False") is True, and a misspelled switch must not quietly read as False: true/false or 1/0 only
            if value.strip().lower() not in ("true", "false", "1", "0"):
                ap.error(f"--set {spec}: a switch takes true or false (or 1 or 0)")   # exit status 2
            setattr(owner, attr, value.strip().lower() in ("true", "1"))
        else:
            setattr(owner, attr, type(current)(value))
    out = args.out or ("multi_target_results_factory.json" if args.tracker == "factory" else "multi_target_results.json")
    if args.quick:
        main(separations=SEPARATIONS_DEG[:1], duration_s=2.0, write=False, tracker=args.tracker)
    else:
        main(tracker=args.tracker, out=out)
