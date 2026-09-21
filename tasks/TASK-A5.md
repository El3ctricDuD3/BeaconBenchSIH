# TASK-A5: read an actual .mp4, which is the 30% band we have never exercised

Lane A. Unblocked. **Highest priority on the board.**

## The gap

Benchmark Performance-2, verbatim: *"Each team will be given a few video files (.mp4) @30 fps
... The software needs to bypass its PTZ camera and take this video as an input to the coarse
pointing system."*

`ArrayFrameSource` in `core/fsoc_spike.py` says, in its own docstring, that it is *"standing
in for ISRO's supplied .mp4"*. It takes NumPy arrays **we generated in the same process**. So
the claim *"external frame source path, 0.36 px, 5 of 5"* was measured on our own frames
handed back to our own tracker. No `cv2`, no `imageio`, no `av`, no ffmpeg binding exists
anywhere in the repo. NumPy and Pillow cannot decode video.

The interface was the right call and it is why this task is a day rather than a week. But an
interface with nothing behind it scores zero when a judge hands over a file.

## Goal

A `FrameSource` that opens an `.mp4` from disk, yields frames the existing detector and
tracker consume unchanged, and reports honestly that it has no ground truth.

## Definition of done

- `VideoFrameSource` implements the existing `FrameSource` interface. `steerable = False`,
  for the reason already documented on that class: closing a pointing loop around a recording
  produces permanent controller saturation and a meaningless score.
- **`truth()` returns `None`, always.** A supplied video contains no ground truth. Do not
  interpolate one, do not return the last simulated truth, do not return zeros. Downstream
  code must be able to tell "no truth exists" from "error was zero", and TASK-C8 depends on
  that distinction being real.
- Frames are converted to the same monochrome format the simulator produces, so the detector
  needs no branch. The annexure specifies a **monochrome focal plane array**; a colour video
  is converted, and the conversion used is stated in the code.
- Frame rate is read from the file rather than assumed. The annexure says 30 fps, but reading
  it costs one line and assuming it is how a 25 fps file produces silently wrong timings.
- Resolution mismatch is handled explicitly. The annexure says the video covers "a complete
  screen"; if it is not 640 x 480, the reader states what it did rather than guessing.
- **The dependency is isolated.** Core tracking stays NumPy and Pillow. The decoder lives in
  its own module with a guarded import and a clear error if it is absent, so a missing
  decoder degrades to a readable message rather than a traceback.
- A round-trip test: render a scenario, write it to `.mp4`, read it back through
  `VideoFrameSource`, confirm the tracker locks. That is the only honest way to test this
  without ISRO's files.

## The claim this costs us, and how to handle it

"NumPy and Pillow only" cannot survive a video decoder, and that line is on the deck, in the
README and in `verify.py`'s allowlist. **Correct it everywhere rather than quietly widening
the allowlist.** What survives is the part that carries the argument: no GPU, no cloud, no
internet, no external dataset, no downloaded model.

Update `verify.py`'s `ALLOWED_THIRD_PARTY` in the same pull request, with a comment saying
what was added and why. The allowlist is the mechanism that would otherwise let this drift.

## Choosing the decoder

The finale is **offline at a nodal centre**, so a decoder that shells out to a system ffmpeg
is not safe: ffmpeg is on this machine's PATH and will not be on a judge's. Prefer one that
ships its own binary and that PyInstaller can bundle, because TASK-B5 part 2 has to package it.
State the choice and the reason in `core/`, and record the size cost.

## Verification checks the pull request must show

1. `python verify.py --lane a` ending in `RESULT: PASS`, **no measured value moved**. The
   eleven simulated scenarios must be untouched.
2. The round-trip result: a rendered scenario written to `.mp4`, read back, tracked, with the
   mean error against the truth **used only for the round trip** and labelled as such.
3. Confirmation that `truth()` returns `None` on the video path, and that a run over it
   completes without crashing.
4. The decoder chosen, its size cost, and whether it bundles its own binary.
5. An honest statement of how the round-trip error compares to the 0.36 px we currently
   publish for the array path. **Compression will cost accuracy.** If it is worse, that is
   the real BP-2 number and it replaces the old one.

## You own

`core/`, `baseline/`.

## Notes

The round-trip number is the interesting one and it may be unwelcome. Our 0.36 px was
measured on uncompressed arrays. An H.264 file at default quality will not preserve a
sub-pixel Gaussian perfectly, and the centroid will move. Whatever that costs, it is the
number that describes what happens at the finale, and it belongs in the report in place of
the array figure rather than beside it.
