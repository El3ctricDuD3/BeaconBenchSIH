import contextlib
import importlib
import importlib.util
import sys
from pathlib import Path
from . import fsoc_spike

def load(spec):
    """Loads a plug-in from a module path or a file path."""
    path = Path(spec)
    if path.exists() and path.suffix == ".py":
        name = path.stem
        spec_info = importlib.util.spec_from_file_location(name, path)
        if spec_info and spec_info.loader:
            module = importlib.util.module_from_spec(spec_info)
            sys.modules[name] = module
            spec_info.loader.exec_module(module)
            return module
    
    return importlib.import_module(spec)

@contextlib.contextmanager
def using(plugin):
    """Context manager that swaps fsoc_spike.make_tracker for the plug-in's."""
    original = fsoc_spike.make_tracker
    original_handover = fsoc_spike.Tracker.HANDOVER_USES_FACTORY
    try:
        if plugin != "core" and not hasattr(plugin, "make_tracker"):
            raise TypeError(f"plug-in {getattr(plugin, '__name__', plugin)!r} has no make_tracker(sc, dt)")
        if plugin != "core":
            fsoc_spike.make_tracker = plugin.make_tracker
            fsoc_spike.Tracker.HANDOVER_USES_FACTORY = True
        yield
    finally:
        fsoc_spike.make_tracker = original
        fsoc_spike.Tracker.HANDOVER_USES_FACTORY = original_handover

class PluginTrackerContract:
    """
    A plug-in is a Python module exposing make_tracker(sc, dt) returning an object 
    with the following methods and properties.

    Properties:
        locked (bool): True if the tracker believes it holds a lock on the target.
        pos (tuple[float, float]): The (x, y) coordinates of the locked target in the 
            image plane, in pixels. Accessed only when locked is True, or via Prediction unpacking.
        x (sequence or None): the tracker's current state estimate with x[0], x[1] the target's
            (x, y) image position in pixels, or None before any detection. The random-start search
            steers on it while the tracker is not locked (core/fsoc_spike.py, the search stage).

    Methods:
        step(z: tuple[float, float] | None, snr: float) -> None:
            Advances the tracker one frame.
            Args:
                z: The detection coordinates (x, y) from the detector, or None if no detection.
                snr: The signal-to-noise ratio of the detection.
            
        ego_shift(dpan_deg: float, dtilt_deg: float) -> None:
            Notifies the tracker that the camera has moved.
            Args:
                dpan_deg: The pan angle change in degrees.
                dtilt_deg: The tilt angle change in degrees.
    """
