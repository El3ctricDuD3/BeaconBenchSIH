"""Regenerate the untracked B5 MP4 fixture using the project's own renderer."""

import argparse
from pathlib import Path

import numpy as np

from core import fsoc_spike as fs
from core.video_io import write_gray_mp4


def make_video(path, *, frames=600, fps=30.0, width=640, height=480):
    source = fs.SceneFrameSource(fs.Scenario("B5 generated video", seed=7))

    def images():
        for i in range(frames):
            image = source.frame(i / fps, 0, 0)
            if (width, height) != (fs.W, fs.H):
                # Pad rather than resample: the large-frame fixture exercises native
                # pixel coordinates beyond the simulator's original width/height.
                if width < fs.W or height < fs.H:
                    raise ValueError("Fixture dimensions must be at least 640 x 480.")
                padded = np.full((height, width), 10, dtype=np.uint8)
                padded[height - fs.H:, width - fs.W:] = image
                image = padded
            yield image

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_gray_mp4(path, images(), fps=fps, crf=18)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("gui/out/b5-demo.mp4"))
    parser.add_argument("--frames", type=int, default=600)
    parser.add_argument("--fps", type=float, default=30)
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    args = parser.parse_args()
    print(make_video(args.out, frames=args.frames, fps=args.fps, width=args.width, height=args.height))
