"""TASK-A30 (tasks/TASK-A30-prereg.md, addendum 1): a restart on the first outlier of a fast reversal.

When a fast target turns back, the constant-acceleration filter keeps predicting the old direction, the gate rejects the
first detections after the turn, and TASK-A11's restart (Tracker.REINIT_AFTER = 3) fires on the third: on a platform
that reverses at 20 px/frame the estimate is 40 px off at the first frame after the turn and 80 px at the second, 30
times in a run. ReversalTracker restarts on the first one instead, when the rejected detection lies where the turned
target would be: within REVERSAL_TOL_PX of the mirror image of the coasted track (the last accepted position minus one
frame of the estimated velocity). It is armed only while the track is fast (the expected displacement per frame is at
least REVERSAL_MIN_PX), the last detection was accepted (miss == 0), WARMUP consecutive detections have been accepted,
the length of the jitter window, so the first jitter verdict exists, and the tracker does not judge the beacon's
displacement to be white jitter (Tracker._jit_on, TASK-A19); and it acts on detections of at least REVERSAL_SNR only.
Otherwise every step is Tracker.step, bit for bit.

With Tracker.REVERSAL_CONFIRM (TASK-A30b, tasks/TASK-A30b-prereg.md, off by default) one detection is not enough: the first
one is held as a candidate, and the restart fires on the next frame only if that frame's detection is also rejected, at
least REVERSAL_SNR strong, and within REVERSAL_TOL_PX of where the turned track continues (the candidate plus the
displacement it showed from the last accepted position); it then restarts on the newer detection. Anything else drops the
candidate and leaves the frame to the gate and TASK-A11's restart. A single decoy at the mirror point cannot trigger it. The restart is the one of TASK-A11: the state is the detection and
the velocity it implies, the covariance the same diagonal.

The switch is fsoc_spike.Tracker.REVERSAL_RESTART, with REVERSAL_MIN_PX, REVERSAL_TOL_PX and REVERSAL_SNR (set at the end of that file, on since the four bars of the pre-registration were met); fsoc_spike.make_tracker reads it. False is today's Tracker, bit for bit, because make_tracker then
returns it and this module is not imported. The tuning, the held-out measurement and the bars:
tasks/TASK-A30-prereg.md.
"""

import math

import numpy as np

# Imported as fsoc_spike was (`core.reversal` from the repository root, `reversal` from core/)
if __package__:
    from . import fsoc_spike as fs
else:
    import fsoc_spike as fs


class ReversalTracker(fs.Tracker):
    """fsoc_spike.Tracker that restarts on the first rejected detection of a fast reversal."""

    WARMUP = fs.Tracker.JITTER_WINDOW   # accepted detections before the restart can act

    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        self.restarts = 0
        self._held, self._turn = False, None    # TASK-A30b: a candidate of the previous frame, and the displacement it showed

    def step(self, z, snr):
        held, self._held = self._held, False
        armed = self.locked and self.miss == 0 and self.hits >= self.WARMUP and not self._jit_on
        confirming = held and self.locked and not self._jit_on
        p = self.x[:2].copy() if armed else None       # the last accepted position, before the base step coasts
        super().step(z, snr)
        if confirming:
            self._confirm(z, snr)
            return
        # the base step has now coasted on the prediction and, if it gated z out, set it aside as the first outlier
        if not (armed and z is not None and snr >= self.REVERSAL_SNR and self.miss == 1 and len(self._rejected) == 1):
            return
        d = self.x[2:4] * self.dt                      # the displacement per frame the filter expects, px
        if math.hypot(d[0], d[1]) < self.REVERSAL_MIN_PX:
            return
        y = np.array(z, float) - self.x[:2]            # innovation of the detection that was set aside
        if math.hypot(*(y + 2.0 * d)) > self.REVERSAL_TOL_PX:    # not where a turned target would be
            return
        if self.REVERSAL_CONFIRM:                      # TASK-A30b: one detection is a candidate, not yet a turn
            self._held, self._turn = True, np.array(z, float) - p     # the displacement the candidate shows from p
            return
        v = (y + d) / self.dt                          # the displacement it shows since the last accepted frame, px/s
        self._restart(z, v)

    def _confirm(self, z, snr):
        """TASK-A30b, addendum 1, the second frame: restart on z if it is also rejected, strong, and where the turned
        track continued one more frame would be: the first candidate (as ego_shift left it) plus the displacement it
        showed from the last accepted position. Anything else leaves the frame to the gate and TASK-A11's restart."""
        if not (z is not None and snr >= self.REVERSAL_SNR and self.miss == 2 and len(self._rejected) == 2):
            return
        if math.hypot(*self._turn) < self.REVERSAL_MIN_PX:
            return
        z1, z2 = self._rejected
        if math.hypot(*(z2 - (z1 + self._turn))) > self.REVERSAL_TOL_PX:
            return
        self._restart(z2, (z2 - z1) / self.dt)         # TASK-A11's velocity, from two consecutive detections

    def _restart(self, z, v):
        self.x = np.array([z[0], z[1], v[0], v[1], 0.0, 0.0], float)
        self.P = np.diag([25.0, 25.0, 400.0, 400.0, 2500.0, 2500.0])
        self.miss, self._rejected = 0, []
        self.restarts += 1
