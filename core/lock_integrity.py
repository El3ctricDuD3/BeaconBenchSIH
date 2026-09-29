"""TASK-A20: a lock-integrity flag that changes no tracking output.

On the 2000 x 2000 video path, the forced 0.9 s blackout (27 frames) is reported
locked on 5 to 11 of its 27 beacon-absent frames (baseline/fullscreen_video.json),
because `Tracker` (core/fsoc_spike.py, `COAST_FRAMES = 5`) coasts a few frames on a
missing measurement and, with its uncertainty grown by the coast, accepts noise above
`SNR_FLOOR`. Earlier attempts to change the lock logic broke other results, so this
module does not touch it. It reads the tracker's own reported state and the
detector's output, after the tracker's step, and says whether that lock looks
verified or suspect. It never writes to the tracker: every tracking value is
unchanged by construction (core/test_lock_integrity.py proves the monitor is
read-only; the lockstep guard proves the change leaves tracking bit-identical).

On a locked frame: evidence is a detection at or above `s_min` SNR within `r_px` of
the position the tracker reports this frame. `run` is the number of consecutive
locked frames, ending at this one, that had evidence (0 on a frame without it, and
reset to 0 on every unlocked frame). A locked frame is suspect when `run < k`,
verified otherwise. An unlocked frame gets no claim (`None`).

`FROZEN` holds the thresholds chosen by `core/lock_integrity_study.py`'s pre-registered
selection rule (tasks/TASK-A20.md), run on VIDEO-tune and SIM-tune only, before any
held-out data was read. FROZEN 21:43, Mon 28 Sept 2026 (from `date`; see
tasks/TASK-A20.md's Freeze section for the full numbers): `s_min=0.0, r_px=inf, k=1`,
selected because 22 of the 200 configurations tied at recall 1.0000 / false-alarm
0.0000 on both tuning families (the trivial baseline B0, `s_min=5.0, r_px=inf, k=1`,
is one of them: on this tuning data every one of those 22 configurations has no skill
beyond it), and the pre-registered tie-break (lower max false-alarm, smaller K, larger
R, smaller `s_min`) picks the most permissive one. With `r_px` unbounded and `s_min=0`
admitting any SNR at all, evidence here reduces to "the detector returned a centroid
this frame": on both tuning families, a truly-absent locked frame is always a coasting
frame with no detection at all, and a correctly-tracked frame almost always has one, so
the distance and SNR terms did not separate the tuning populations further. Whether
that holds on held-out data is measured, not assumed.
"""

import math

import numpy as np

FROZEN = {"s_min": 0.0, "r_px": float("inf"), "k": 1}


class LockIntegrityMonitor:
    """One `update()` call per frame, in frame order, after the tracker's own step.

    State is the current evidence run length only; nothing here is written back to
    the tracker or the detector, and nothing here is read by them.
    """

    def __init__(self, s_min=None, r_px=None, k=None):
        self.s_min = FROZEN["s_min"] if s_min is None else s_min
        self.r_px = FROZEN["r_px"] if r_px is None else r_px
        self.k = FROZEN["k"] if k is None else k
        self._run = 0

    def update(self, locked, track, detection):
        """`track`: the tracker's reported `(x, y)` this frame, or `None`.
        `detection`: the detector's `(x, y, snr)` this frame, or `None`.

        Returns `True` (suspect), `False` (verified), or `None` (not locked: no
        claim). Frames must be replayed in order: the run length depends on having
        seen every prior frame.
        """
        if not locked:
            self._run = 0
            return None
        evidence = (detection is not None
                    and detection[2] >= self.s_min
                    and math.hypot(detection[0] - track[0], detection[1] - track[1]) <= self.r_px)
        self._run = self._run + 1 if evidence else 0
        return self._run < self.k


def grid_flags(locked, snr, dist, s_min_values, r_px_values, k_values):
    """The suspect flag for every frame under every configuration in a grid, at once.

    `locked`: bool array, shape `(n_frames,)`. `snr`: float array, shape
    `(n_frames,)`, meaningless where there is no detection (see `dist`). `dist`:
    float array, shape `(n_frames,)`, the distance from that frame's detection to
    the tracker's reported position; `NaN` where there is no detection to measure
    (so no `r_px` can ever admit it as evidence). Build these three from a `trace()`
    result's rows: `locked=r["locked"]`, `snr=r["snr"] or 0.0`, and `dist` from
    `r["centroid"]` and `r["track"]` when both are not `None`, else `NaN`.

    Returns a bool array shaped
    `(n_frames, len(s_min_values), len(r_px_values), len(k_values))`: `True` where
    that frame is suspect under that configuration. An unlocked frame reads `False`
    in every configuration here (an unlocked frame in `LockIntegrityMonitor.update`
    returns `None`, not a flag); callers select on `locked` before scoring, exactly
    as they would when reading the per-frame log.

    Vectorised over frames and configurations together: this is the same recurrence
    as `LockIntegrityMonitor.update`, without a Python loop over frames or over the
    grid. `run` resets to 0 wherever `ok` (locked AND evidence) is `False`; the
    identity used is `run[t] = t - (index of the closest t' <= t where ok[t'] is
    False)`, computed as a running maximum of "false" indices. `test_lock_integrity.py`
    proves this agrees with `LockIntegrityMonitor.update` frame by frame (I1 in the
    pre-registration).
    """
    locked = np.asarray(locked, dtype=bool)
    snr = np.asarray(snr, dtype=float)
    dist = np.asarray(dist, dtype=float)
    s_min_values = np.asarray(s_min_values, dtype=float)
    r_px_values = np.asarray(r_px_values, dtype=float)
    k_values = np.asarray(k_values, dtype=int)
    has_det = ~np.isnan(dist)
    # (n_frames, n_s_min, n_r_px)
    evidence = (has_det[:, None, None]
                & (snr[:, None, None] >= s_min_values[None, :, None])
                & (dist[:, None, None] <= r_px_values[None, None, :]))
    ok = locked[:, None, None] & evidence
    n = ok.shape[0]
    idx = np.arange(n)[:, None, None]
    last_false = np.maximum.accumulate(np.where(ok, -1, idx), axis=0)
    run = np.where(ok, idx - last_false, 0)                      # (n_frames, n_s_min, n_r_px)
    suspect = run[..., None] < k_values[None, None, None, :]     # (..., n_k)
    return suspect & locked[:, None, None, None]


def row_arrays(rows):
    """`(locked, snr, dist)` arrays from a `trace()` result's `rows`, as `grid_flags`
    and `LockIntegrityMonitor.update` both want them."""
    locked = np.array([bool(r["locked"]) for r in rows])
    snr = np.array([float(r["snr"]) if r["snr"] is not None else 0.0 for r in rows])
    dist = np.array([
        math.hypot(r["centroid"][0] - r["track"][0], r["centroid"][1] - r["track"][1])
        if r.get("centroid") is not None and r.get("track") is not None else float("nan")
        for r in rows
    ])
    return locked, snr, dist
