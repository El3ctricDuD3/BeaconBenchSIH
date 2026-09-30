from . import fsoc_spike

class ExampleTracker(fsoc_spike.Tracker):
    """
    An example tracker plug-in that subclasses the core Tracker
    and makes a small, clearly documented change: setting a different
    process noise value (q) to demonstrate different benchmark results.
    """
    def __init__(self, dt=fsoc_spike.DT, q=800.0, gate_chi2=13.8, deg_per_px=fsoc_spike.DEG_PER_PX):
        # We change the default q from 900.0 to 800.0 to demonstrate
        # tracking differences on dynamic scenes.
        super().__init__(dt=dt, q=q, gate_chi2=gate_chi2, deg_per_px=deg_per_px)

def make_tracker(sc, dt):
    """
    The plug-in's factory function matching the core signature.
    """
    return ExampleTracker(dt=dt, deg_per_px=sc.deg_per_px)
