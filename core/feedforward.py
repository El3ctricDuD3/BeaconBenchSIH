"""TASK-A30: velocity feed-forward in the pan-tilt command (TASK-A30's pre-registration).

fsoc_spike.Controller runs unchanged. FeedForwardController adds to its pan and tilt step, before the slew clamp the
controller already has, the tracker's velocity estimate: GAIN times Tracker.x[2], x[3] (px/s in the camera-compensated
frame) times dt times deg per px, so the camera moves with the target instead of only chasing its offset. Candidate 1
applies the term on every frame the controller runs. Candidate 2 (`gated`) applies it only while the velocity estimate
is fresh and means something: the last detection was accepted (miss == 0), the tracker does not judge the beacon's
displacement to be white jitter (Tracker._jit_on, TASK-A19), and WARMUP consecutive detections have been accepted, the
length of the jitter window, so the first jitter verdict exists before the term can act.

The switches are fsoc_spike.Controller.FEEDFORWARD, FEEDFORWARD_GATED and FEEDFORWARD_GAIN (set at the end of that
file, off); fsoc_spike.make_controller reads them. Both switches False is today's Controller, bit for bit, because
make_controller then returns it and this module is not imported. The tuning, the held-out measurement and the bars:
TASK-A30's pre-registration.
"""

import math

# Imported as fsoc_spike was (`core.feedforward` from the repository root, `feedforward` from core/)
if __package__:
    from . import fsoc_spike as fs
else:
    import fsoc_spike as fs


class FeedForwardController(fs.Controller):
    """fsoc_spike.Controller with the target's estimated velocity added to the step before the slew clamp."""

    WARMUP = fs.Tracker.JITTER_WINDOW   # accepted detections before candidate 2 can apply the term

    def __init__(self, gain, gated, **kw):
        super().__init__(**kw)
        self.gain, self.gated = gain, gated
        self.frames = self.applied = 0   # updates, and the updates on which the term was applied

    def applies(self, trk):
        """Whether the velocity term is added on this update: candidate 1 always, candidate 2 on a fresh, non-jitter
        estimate."""
        if trk is None or trk.x is None:
            return False
        return not self.gated or (trk.miss == 0 and not trk._jit_on and trk.hits >= self.WARMUP)

    def update(self, err_px_x, err_px_y, trk=None):
        ex = err_px_x * self.deg_per_px
        ey = err_px_y * self.deg_per_px
        self.ix = max(-0.5, min(0.5, self.ix + ex * self.dt))
        self.iy = max(-0.5, min(0.5, self.iy + ey * self.dt))
        dpan = self.kp * ex + self.ki * self.ix
        dtilt = self.kp * ey + self.ki * self.iy
        self.frames += 1
        if self.applies(trk):
            self.applied += 1
            k = self.gain * self.dt * self.deg_per_px    # px/s to deg per frame
            dpan += k * float(trk.x[2])
            dtilt += k * float(trk.x[3])
        mag = math.hypot(dpan, dtilt)
        if mag > self.max_step:
            dpan *= self.max_step / mag
            dtilt *= self.max_step / mag
            self.saturated_frames += 1
        return dpan, dtilt
