# TASK-B6: open a video in the GUI, and bundle the decoder into the executable

Lane B. Blocked by TASK-A5, which builds the `.mp4` reader in `core/`. Start B5 first if A5
has not merged.

## Why this exists

Benchmark Performance-2 is 30% of the marks and the annexure describes it as:

> "Each team will be given a few video files (.mp4) @30 fps... The software needs to bypass
> its PTZ camera and take this video as an input to the coarse pointing system."

At the finale an evaluator hands over a file. The realistic version of that moment is
somebody putting an `.mp4` on the demonstration machine and expecting the application to open
it. If that requires a command line, we look like a script with a window attached.

TASK-A5 gives you `core` support for reading the file. This task makes it usable and makes it
survive being packaged.

## Definition of done

- **File open in the GUI.** A control that opens a standard Windows file dialog, accepts an
  `.mp4`, and runs the tracking loop against it.
- **The pointing controls disable themselves on a video.** A recording cannot be steered.
  `FrameSource.steerable` is already `False` for external sources and the docstring in
  `core/fsoc_spike.py` explains why: closing a loop around a recording produces permanent
  controller saturation and a meaningless score. The GUI must reflect that rather than
  letting an operator drive a pan control that does nothing.
- **The statistics panel adapts.** On a supplied video there is **no ground truth**, so
  tracking error cannot be computed and must not be displayed as zero. Show the centroid,
  the lock state, SNR and FPS; show error as unavailable, with a one-line explanation
  visible in the window, not buried in the manual.
- **The executable bundles the decoder.** The finale is offline at a nodal centre. Whatever
  A5 chose must be packaged so the `.exe` decodes video on a machine with no Python, no
  ffmpeg on PATH and no internet. Verify on the clean virtual environment you already built
  for B4, not on your development machine.
- **The per-frame centroid export is reachable from the GUI.** TASK-C8 builds it. An
  evaluator should be able to run a supplied video and get the export without a terminal.

## Verification checks the pull request must show

1. `python verify.py --lane b` ending in `RESULT: PASS`, with **no measured value moved**.
2. A screenshot of the GUI tracking a beacon in an `.mp4`, with the pointing controls visibly
   disabled and the error field showing unavailable rather than 0.00.
3. The executable running the same video on the **clean environment**, with the decoder
   bundled. State plainly whether ffmpeg was present on that machine; if it was, the test
   does not prove bundling and needs redoing.
4. Executable size before and after. Bundling a decoder is not free and the number should be
   in the record.
5. Measured display FPS on the video path, which will differ from the simulated path because
   decoding costs frames.

## You own

`gui/`, `packaging/`.

## Notes

Make your own test video rather than waiting for one: render a scenario with the simulator,
write the frames out as an `.mp4`, then open that file through the same path an evaluator
would. If your own video round-trips through the decoder and the tracker locks onto it, the
path works. Keep the file out of git; a short script that regenerates it belongs in the repo
instead.

One thing to be careful about. Do not let the video path quietly reuse the simulator's truth
because both exist in your process during testing. That would produce a beautiful error
number that is measuring nothing, and it is exactly the mistake the truth-free design in
TASK-C8 exists to prevent.
