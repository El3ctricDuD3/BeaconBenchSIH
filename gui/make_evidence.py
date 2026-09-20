"""Assemble real desktop captures into GIFs; never synthesize tracking evidence."""

import json
from pathlib import Path

from PIL import Image


def main():
    directory = Path(__file__).resolve().parent / "evidence"
    times = json.loads((directory / "capture-timing.json").read_text())
    paths = sorted(directory.glob("tracking-*.png"))
    assert len(paths) == len(times) and times[-1] - times[0] >= 10000
    frames = [Image.open(path).convert("RGB") for path in paths]
    durations = [max(10, b - a) for a, b in zip(times, times[1:])] + [1000]
    frames[0].save(directory / "tracking.gif", save_all=True, append_images=frames[1:],
                   duration=durations, loop=0, disposal=2)
    control_paths = sorted(directory.glob("control-*.png"))
    controls = [Image.open(path).convert("RGB") for path in control_paths]
    controls[0].save(directory / "pause-reset.gif", save_all=True,
                     append_images=controls[1:], duration=2500, loop=0, disposal=2)
    print(f"Tracking: {len(frames)} actual captures spanning {(times[-1] - times[0]) / 1000:.3f} s")
    print("Controls: captured running / paused / resumed / reset states, 2.5 s per state")


if __name__ == "__main__":
    main()
