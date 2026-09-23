# TASK-B5: the demo frame rate, then video input and a bundled decoder

> ## STOP. READ THIS BOX FIRST. Updated 2026-09-23.
>
> **This task is almost finished. Do not start it from the beginning, and do not create a
> new branch.** Both parts are built and pushed. Everything below this box is the original
> brief, kept because it explains *why* each requirement exists, not because the work is
> outstanding.
>
> ### Where the work is
>
> Branch `lane-b/demo-frame-rate`, pull request **#16**, currently a **draft**. CI is green:
> `verify` and `turbulence` both pass. Continue on that branch.
>
> ```
> git checkout lane-b/demo-frame-rate
> git pull
> git merge origin/main        # if main has moved; keep to gui/ and packaging/
> ```
>
> ### What is already done, and must not be redone
>
> | | |
> |---|---|
> | Part 1, display cadence | **done.** Persistent Tk image, independent latest-frame display schedule. Median display FPS 22.70 to 29.65 under matched verifier load; processing throughput did not fall, 47.08 to 50.40 |
> | Part 2, `.mp4` in the GUI | **done.** File dialog, tracking loop, aspect-preserving overlays, reset and reopen |
> | Decoder bundled into the executable | **done.** 58,156,460 bytes. Verified on a clean environment with no `av`, no NumPy, no Pillow, and ffmpeg absent from the tested PATH |
> | Pointing controls disabled on a recording | **done** |
> | Error shown as unavailable, never 0.00 | **done** |
> | Centroid export reachable without a terminal | **done, with one bug.** The rows exist; the track cells are not numbers. See the next section |
> | Decoder tests | **done.** 1280x720 with a centroid past x=640, 25 fps, 30000/1001 fps, core parity |
>
> ### What is left: one bug, then one measurement. Updated 2026-09-23 after an independent audit.
>
> **First, the bug the audit found in the centroid export.** Do this before the measurement,
> because the measurement run should use the fixed build.
>
> The GUI's per-frame CSV writes the track columns as the text `np.float64(96.0356...)`
> instead of a number, on every locked row. Your own committed evidence file
> `gui/evidence/b5/video-centroids.csv` has it in **593 cells**. Any evaluator who loads that
> file as numbers gets a parse error. The audit also found the GUI writes a track position on
> *unlocked* frames, which the command-line export (`reporting/performance_log.py`) leaves
> blank; the two exports must agree, since they claim the same schema.
>
> a. In `gui/session.py` (around the lines that build each row, roughly 169 and 183 to 185 on
>    your branch), convert every numeric cell with `float()` before writing, and leave
>    `track_x_px` and `track_y_px` empty on frames where `locked` is 0.
> b. Add a test that exports a CSV from a short run and parses **every cell** as either a
>    float or an empty string. It must fail against the current code; say in the PR that you
>    checked that.
> c. Regenerate `gui/evidence/b5/video-centroids.csv` from the fixed code.
>
> **Then the measurement.** The evidence table in the pull request has a row reading
> `Foreground browser + real video call | Pending`. Fill it in:
>
> 1. Open a browser and start a real video call on this machine.
> 2. Run the packaged executable in the foreground against the simulator, 600 frames.
> 3. Record display FPS and processing FPS from the same run.
> 4. Add the row to `gui/B5-EVIDENCE.md` and to the pull request body, replacing the word
>    `Pending`.
>
> Your branch is 4 commits behind main. `git merge origin/main` before the final verify; the
> audit merged it in a scratch copy and it is clean.
>
> **Report whatever it measures.** A known 17 FPS that is explained beats an unexplained
> stutter in a room. Do not tune anything to improve this number, and do not omit the row if
> it is unflattering: the scored Processing Speed target is a different number and passes
> regardless. If a real video call genuinely cannot be arranged, say so in one line and state
> exactly what load you used instead; do not describe a substitute as a video call.
>
> ### Then finish
>
> 5. `python verify.py --lane b` must still end in `RESULT: PASS`.
> 6. `gh pr ready 16` to take it out of draft.
> 7. Report the pull request URL. Nilay merges.
>
> ## Chain
>
> **Do not stop here.** Go straight on to `tasks/TASK-B6.md` and follow its own `Chain`
> section, without waiting for #16 to merge and without waiting to be asked. `CLAUDE.md` /
> `AGENTS.md` step 8 and "In a chain, building on your own unmerged work" say how.
>
> Roughly 1.5 hours with the CSV fix.

---

# Part 1: make the display frame rate survive a live demonstration

## First, the thing that changes how urgent this is

The annexure has **two** frame-rate numbers and they are not the same requirement:

- **Processing Speed, 20 FPS or more** (Performance Specifications, row 20). This is the
  scored one. It measures the detect, track and control loop.
- **Update Interval, 20 Hz or more** (Camera Motion Constraints, row 15). The simulated
  camera's own cadence.

Neither is "the rate at which a Tk window repaints". Your own evidence already reports
headless processing throughput at **24.7 to 34.5 FPS**, which clears the scored target, and
you were right to keep the two separate in `EVIDENCE.md`.

**So this is a demonstration-quality problem, not a specification failure.** Do not let it be
written up as a failed target, and do not let anyone quote the display number as the ISRO
one.

## Why it still matters

Functional Verification is 20% of the marks and the annexure describes it as *"Teams are
given 10-15 minutes to demonstrate the software and its functionality"*. It is a live demo in
a room. Your measured display rates:

| run | display FPS | context |
|---|---:|---|
| source GUI, baseline | 18.38 | full headless verification running concurrently |
| source GUI, recording | 20.52 | recording overlapped the verification run |
| EXE, clean-venv smoke | **12.90** | hidden startup, desktop approval pending |
| EXE, salt-and-pepper, foreground | 21.17 | foreground, nothing else running |

A window updating at 12.90 FPS looks like a program struggling, whatever the log says. The
spread is also load-dependent, and a demonstration machine is never as quiet as a test
machine.

## Definition of done, part 1

- **Profile first, and commit the profile.** Split the per-frame cost into simulation,
  detection and tracking, array-to-image conversion, and Tk blit. Guessing which dominates is
  how the wrong thing gets optimised. Array-to-PhotoImage conversion is usually the largest
  single cost in this kind of loop, but measure it rather than assume it.
- **Decouple display cadence from processing cadence** if the profile supports it. The
  processing loop is what is scored and must keep its rate; the display may drop frames
  without affecting any measured number. Dropping display frames is legitimate and belongs in
  the manual. Dropping *processing* frames is not.
- Re-measure all four rows above, plus one new row: **foreground, with a browser and a video
  call running**, which is what a demonstration laptop actually looks like.
- If the target still cannot be held, say so with the number. A known 17 FPS that is
  explained beats an unexplained stutter in the room.

---

# Part 2: open an .mp4, and bundle the decoder into the executable

## Why this exists, and why it is urgent

Benchmark Performance-2 is **30% of the marks**:

> "Each team will be given a few video files (.mp4) @30 fps, covering a complete screen with
> noise and moving beacon spot. The software needs to bypass its PTZ camera and take this
> video as an input to the coarse pointing system."

Until TASK-A5 lands, **the application cannot read a video file at all.** What we called the
"external frame source" takes NumPy arrays generated in the same process. A5 builds the real
reader; this part makes it usable and makes it survive packaging.

At the finale an evaluator hands over a file. The realistic version of that moment is
somebody putting an `.mp4` on the demonstration machine and expecting the application to open
it. If that needs a command line, we look like a script with a window attached.

## Definition of done, part 2

- **File open in the GUI.** A control that opens a standard Windows file dialog, accepts an
  `.mp4`, and runs the tracking loop against it.
- **The pointing controls disable themselves on a video.** A recording cannot be steered.
  `FrameSource.steerable` is already `False` for external sources and the docstring in
  `core/fsoc_spike.py` says why: closing a loop around a recording produces permanent
  controller saturation and a meaningless score. The GUI must reflect that rather than
  offering a pan control that does nothing.
- **The statistics panel adapts.** A supplied video has **no ground truth**, so tracking error
  cannot be computed and **must not display as 0.00**. `VideoFrameSource.truth()` returns
  `None` on every frame by contract, and `core/test_video_io.py` asserts it.

  **Show SNR prominently on the video path.** TASK-A5 measured what compression does: at
  x264 crf 28 the mean error is 20.1 px against a 10 px target with a 794 px worst frame,
  while the loss figure *improves* to 2.17%. The tracker holds lock on compression
  artefacts and reports a confident wrong answer. SNR is the only thing on screen that
  falls when that happens, so it is the field that tells an evaluator the file is the
  problem rather than the tracker. Show centroid, lock state, SNR and
  FPS; show error as unavailable, with a one-line explanation visible in the window rather
  than buried in the manual.
- **The executable bundles the decoder.** The finale is offline at a nodal centre. ffmpeg is
  on our development machines' PATH and **will not be on a judge's**. Verify on the clean
  virtual environment you built for B4, not on your own machine.

  The decoder is **PyAV**, `pip install av`, chosen in TASK-A5 and measured there:

  | | |
  |---|---|
  | package | `av` 18.1.0, pinned in `core/video_io.py`'s docstring with the reasoning |
  | size | 69.9 MB installed, of which 65.6 MB is `av.libs` (ffmpeg 7.x shared libraries) |
  | why not imageio-ffmpeg | 87.7 MB, and it spawns a child `ffmpeg.exe`, which inside a one-file executable means locating a binary in a temporary unpack directory and a console window appearing mid-demonstration |
  | PyInstaller | `pyinstaller-hooks-contrib`, already pinned at 2026.7 in `packaging/requirements.txt`, carries a hook for `av` |
  | import | inside a function in `core/video_io.py`. `core.video_io.decoder_available()` returns a bool, for greying out a menu item rather than raising |

  Expect the executable to grow substantially against its current 30.75 MB. Record the
  number; do not treat a large jump as a defect on its own.
- **The per-frame centroid export is reachable from the GUI.** TASK-C8 builds it. An
  evaluator should be able to run a supplied video and get the export without a terminal.

## Verification checks the pull request must show

Part 1:

1. `python verify.py --lane b` ending in `RESULT: PASS`, with **no measured value moved**.
2. The per-frame profile, before and after, as a breakdown not a total.
3. The re-measured display FPS table including the loaded-machine row.
4. Explicit confirmation that **processing throughput did not fall**. Improving display by
   starving the loop that is scored is a regression dressed as a fix.

Part 2:

5. A screenshot of the GUI tracking a beacon in an `.mp4`, pointing controls visibly
   disabled, error field showing unavailable rather than 0.00.
6. The executable running the same video on the **clean environment**. State plainly whether
   ffmpeg was present there; if it was, the test does not prove bundling and needs redoing.
7. Executable size before and after. Bundling a decoder is not free and the number belongs in
   the record.
8. Display FPS on the video path, which will differ from the simulated path because decoding
   costs frames.

## You own

`gui/`, `packaging/`.

## Notes

**Two traps on part 1.** Do not raise the display rate by reducing what is drawn until the
profile says drawing is the cost; removing the detection overlay would help the number and
hurt the demo, which is backwards, since the overlay disagreeing with the beacon under
salt-and-pepper noise is one of the more persuasive things a juror can watch. And do not tune
on an idle machine: your 21.17 FPS row is the best case, not the room.

**Two traps on part 2.** Make your own test video rather than waiting for one: render a
scenario, write the frames to `.mp4`, then open that file through the same path an evaluator
would. Keep the file out of git; a script that regenerates it belongs in the repo instead.

And do not let the video path quietly reuse the simulator's truth because both exist in your
process during testing. That produces a beautiful error number measuring nothing, and it is
exactly the mistake the truth-free design in TASK-C8 exists to prevent.
