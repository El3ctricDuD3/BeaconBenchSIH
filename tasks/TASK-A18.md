# TASK-A18: the 2000 x 2000 video path faster, tracking bit-identical, and a timing protocol

Lane A. Approved by Nilay on Mon 28 Sept 2026; the submission freezes Wed 30 Sept 18:00 IST.
Branch `lane-a/a18-speed` from `main` at d8579dc. An agent opens the pull request and never
merges it. The timing protocol in section 4 was committed before any run of it.

## Why

The published speed (`baseline/fullscreen_video_a12.json`, run once by protocol on Fri 25 Sept)
is 26.80 FPS end to end, the median of 5 held-out 2000 x 2000 videos. The slowest video ran at
18.34 FPS, below ISRO's 20 FPS; 2 of 5 ran below it with the 0.9 s dropout; decode alone took
9.2 to 16.6 ms a frame; and the laptop's speed swung about 2x within 30 minutes. The goal is
every video above 20 FPS with margin, on a measurement whose machine state is controlled and
recorded.

## 1. Where the time goes, before and after

cProfile on one clip, frames 100 to 199 of seed 13 with the dropout (an acquisition, a locked
stretch and the 27 frames of the dropout: 30 unlocked and 70 locked detections), `main` (d8579dc)
and this branch alternately, 3 pairs, Mon 28 Sept 13:34 to 13:36 IST; each cell is the median of
the 3. **The machine was loaded by other agents throughout: every number in this section is
indicative only and is not a speed figure.** The first profile, `main` alone at 12:56 under a
lighter load, ran the clip at 26.29 FPS, with decode at 7.48 ms a frame and detection at 19.55 ms
a call locked and 54.62 ms unlocked; the 3 x 3 box (12.03 ms a frame), median and MAD (5.49),
the float32 copy (3.61) and zeroing the map (2.83) were where detection's time went.

| stage (median of 3 alternating pairs) | before (main d8579dc) | after (this branch) |
|---|---|---|
| whole clip under cProfile, FPS | 7.23 | 15.46 |
| decode, ms per frame | 38.28 | 33.57 |
|   of which swscale to gray (`to_ndarray`) | 33.57 | 30.21 |
| detection unlocked, ms per call | 183.40 | 77.42 |
| detection locked, ms per call | 62.46 | 9.92 |
|   3 x 3 box, ms per frame | 41.24 | 21.91 |
|   median and MAD, ms per frame | 17.08 | 3.05 |
|   whole-frame dtype conversions, ms per frame | 13.94 | 0.00 |
|   zeroing a whole-frame map, ms per frame | 8.28 | 0.00 |
| tracking, ms per frame | 0.39 | 0.29 |
| bookkeeping, ms per frame | 0.84 | 0.70 |

All 6 profiles made the same detections (one fingerprint), with the tracker locked on 71 of the
100 frames. Decode is unchanged code; its rows moved with the load.

## 2. The change, and why each part is exact

All in `Detector.detect()` (`core/fsoc_spike.py`), and items 1 to 3 and 5 only for a uint8 frame,
which is what every decoded video delivers. A float frame, which is what every simulated scenario
delivers, goes through the same arithmetic as before; item 4 applies to it too and gives it the
same zero array.

1. **The frame stays uint8.** The whole-frame float32 copy (4 million pixels) is not made; each
   step below reads the uint8 values, which convert to float32 exactly.
2. **Median and MAD from one 256-bin histogram** of the decimated sample, instead of two
   partitions. Exact: both are order statistics, which a histogram gives without a sort, and the
   values averaged (the two middle values, integers or halves below 256) and their mean are held
   exactly by float32, so `np.median` on float32 and this route give the same two numbers.
3. **The unlocked whole-frame 3 x 3 box from uint16 sums**, rows then columns, over one uint8
   copy wrapped by a pixel, instead of nine float32 additions over a fancy-indexed float32 copy.
   Exact: every partial sum is an integer of at most 9 x 255, which float32 holds exactly in any
   order, and the total is divided by 9.0 in float32 as before. Edges wrap as `np.roll` does, as
   before. Bitwise equal to `main`'s `_box3` on 27 of 27 frames from 1 x 1 to 2000 x 2000; on a
   2000 x 2000 frame it took 32.1 ms against 66.7 ms (median of 7, loaded machine).
4. **The locked search's map comes from `np.zeros` (calloc)** instead of `np.zeros_like`, which
   wrote 16 MB of zeros a frame. The same zero array; pages never written are never touched.
5. **The count of pixels at 255 is skipped when the frame's maximum is below 255.** The count is
   0 then either way.

Constraint kept: `docs/submission/FREEZE-TABLE.md` cites `core/fsoc_spike.py` lines 627 and 1291
and `check_freeze.py` fails when a cited line moves, so every line above 1291 keeps its number;
the four helpers sit just before `main()`.

**Measured and not changed: decode.** Threaded decoding was already on (`thread_type` AUTO,
`thread_count` 0, one thread per core). The gray frame is not the stored luma plane: ffmpeg's
`gray` is full range, so 80 of 80 frames differed from the plane (luma 16 comes back as 0, 179
as 190, 235 as 255). A 256-entry lookup reproduces swscale exactly (checked on a synthetic frame
holding all 256 values in every row and column, and on a real frame), but in NumPy it took
30 ms a frame against swscale's 3.2 ms, so decode is as it was. `core/video_io.py`'s docstring,
which said the conversion is "not a conversion at all" and that a white beacon comes back "at
about 235", is corrected to match.

## 3. Correctness evidence

| check | result |
|---|---|
| lockstep: `main`'s detector (d8579dc) and this branch's final code on the same decoded frames of all 10 report videos, every detection (cx, cy, SNR) and every tracker state compared bit for bit | 0 of 3000 frames differ |
| randomized checks of the helpers against the float32 route (box whole frame and regions, median and MAD, count at 255) | 1926 of 1926 pass |
| `core/fullscreen_video.py` on the 10 report videos, every tracking field against `baseline/fullscreen_video.json`'s `report_set`, row for row | 140 of 140 fields equal, 10 rows; the same against `baseline/fullscreen_video_a12.json` |
| `core/test_video_io.py`, including the new `test_detector_uint8_frame_is_exact` | pass |
| `python -m gui.test_video` | pass |
| `python verify.py --lane a` | RESULT: PASS (all 14 checks), including "no measured value moved" |

## 4. The timing protocol, pre-registered

### 4.1 One command

From a checkout of this branch (or of `main` once it is merged), on the laptop, plugged in, with
no other agent working:

    python core/speed_protocol.py

About 40 minutes when nothing is void. It prints each video's result as it goes and the figures
at the end, and writes every number, void ones included, to
`..\a9-measurements\a18-protocol-<date>-<time>.json`. Exit 0 complete; 1 ended without 3 valid
runs (no figure); 2 a tracking field differed (no figure); 3 blocked, meaning the machine never
reached the required state (nothing timed is lost; run the command again when it does).
`python core/speed_protocol.py --quick` is a smoke of the runner (seed 11, 1 run, 1 pass, rules
recorded but not enforced). It is not a result and is never quoted.

**Amendment, Mon 28 Sept, 16:18 IST, before any real protocol run** (the blind review of #67,
D3 and D4). It replaces what the paragraph above says about printing, the output file and the
exit codes:

- **Printing.** No timing number is printed until the execution ends. While it runs, the runner
  names the run, the video, the arm and the void rules that applied, nothing else; the figures
  print once, at the end.
- **Saving.** The output file is written after every invocation and again when the execution
  stops, however it stops, as `..9-measurements18-protocol-<date>-<hhmmss>.json` (to the
  second). The runner refuses to start if its output file exists, `--out` included, so no file is
  ever overwritten.
- **Ctrl+C or any error** saves the run in progress, with the numbers of every invocation that
  returned (all void), then exits 4. A hard kill (Task Manager, a closed window, a power cut)
  cannot be caught: the file then holds every invocation that returned, so at most the one in
  progress is lost, and its status still reads "running".
- **Exit codes:** 0 complete; 1 ended without 3 valid runs (no figure); 2 a tracking field
  differed (no figure); 3 blocked, the machine never reached the required state; 4 stopped part
  way by Ctrl+C or an error; 5 refused before starting (the restart rule of section 4.4, or an
  existing output file). Exit 3 loses nothing timed only when it comes before the first
  invocation returns, and its message says which case it is; after that the execution counts and
  every number in it is void (section 4.4).
- **`--quick`** never counts as an execution, never reads or writes the ledger of section 4.4,
  and so cannot block the protocol's run.

### 4.2 What is compared

- **Inputs:** the 10 report videos in `a10-videos-report` (seeds 11 to 15 at 2000 x 2000, crf 23,
  10 s, with and without the 0.9 s dropout), made by TASK-A10, pinned by SHA-256 in the runner.
  A missing or different file blocks the run.
- **Arms:** `main` is d8579dc; `branch` is the checkout's HEAD commit. Both are extracted from git
  into a temporary folder, so an uncommitted edit is never measured.
- **Measurement:** each arm's own `fullscreen_video.measure()` and `summarise()`, run exactly as
  `core/fullscreen_video.py` runs them: 3 timed passes of all 300 frames, determinism asserted,
  the median reported, in a fresh process for each arm and video.
- **Order:** 3 runs. Each run takes the 10 videos in the order seed 11, seed 11 with the dropout,
  seed 12, and so on to seed 15 with the dropout, and times each video in both arms back to back.
  `main` goes first when the video's index (0 to 9) plus the run's number (1 for the first run
  started, counting void runs) is even, the branch otherwise, so the lead alternates from video
  to video and swaps between runs.

**Amendment, Mon 28 Sept, 16:29 IST, before any real protocol run** (the blind review of #67, D5).
The `branch` arm is no longer the checkout's HEAD: it is pinned to a216507
(`BRANCH_REF` in the runner, a216507baed06ff96f2727c482e2940f8e1c3b6c), this PR's last commit that
changes measured code (the D1 fix; later commits change only the runner and this file), so a run
from `main` after other merges still times this PR's code and nothing else. The output records
the pin, the checkout's HEAD and `git diff --stat <pin> HEAD -- core`. `main` stays d8579dc:
#66 (626e358) changed `gui/` only, and `git diff d8579dc 626e358 -- core baseline` is empty.

### 4.3 Machine state, recorded and enforced

| rule | when | required |
|---|---|---|
| R1 power | before each run | AC online and battery saver off (`GetSystemPowerStatus`); the power mode (effective overlay) and plan, where readable, not "best power efficiency" and equal to what was read before run 1 |
| R1 load | before each run | a 60 s window of 1 s samples of total CPU load averaging under 10%; waits up to 15 minutes, then blocked |
| R1 python | before each run, same window | no other python process doing work: every python process outside the runner's own process tree used under 0.5 s of CPU over the window |
| R2 | before each pair | the load and python rules over a 5 s window; waits up to 5 minutes, then the run is void |

Recorded, not enforced: the CPU clock and its limit before and after every invocation
(`CallNtPowerInformation`), battery percent, the other python processes' command lines, the
processor, the platform and the NumPy and PyAV versions.

Why "no other python process doing work" and not "no other python process": at 12:51 IST on
Mon 28 Sept this laptop had 15 python processes; 14 of them ran from the uv package cache, by
their command lines the tool servers that open assistant sessions start, including, presumably,
the session that will run this protocol. A literal rule could not be met while that session is
open. A python process that uses CPU competes with the measurement whatever it is; the rule
blocks exactly that.

### 4.4 Void rules, applied per invocation (one arm, one video, 3 passes)

An invocation is void if:

- **V1** the measurement failed: a non-zero exit, an exception or the determinism assertion;
- **V2** the machine state before or after it breaks R1's power rule or differs from the
  reference (AC, battery saver, power mode, power plan);
- **V3** everything except the measurement used more than 10% of all CPUs' time while it ran
  (system busy time minus the measurement process's own CPU time, over the same interval);
- **V4** another python process outside the runner's tree used more than 0.5 s of CPU while it
  ran;
- **V5** its 3 passes' end-to-end FPS spread (highest minus lowest) by more than 25% of their
  median (TASK-A10's rule).

What follows, applied by the runner, never by hand:

- A pair (one video, both arms) with either invocation void is rerun at once, both arms, in the
  same order. At most 2 reruns per pair.
- A run is void if a pair is still void after its 2 reruns, if R2 is not met within 5 minutes,
  or if the run needs more than 6 pair reruns in all.
- A void run is replaced by a new run, which starts with R1 again. At most 2 replacements, so at
  most 5 runs are started. With fewer than 3 valid runs after that, no figure is published and
  the output says so.
- An execution that stops part way (blocked, a crash, Ctrl+C) after timing at least one
  invocation may be restarted once, from the beginning, and every number of the stopped
  execution is void. An execution blocked before its first invocation does not count.
- Void numbers stay in the output, marked void, and never enter a figure.

**Amendment, Mon 28 Sept, 16:18 IST, before any real protocol run** (the blind review of #67,
D4). It replaces the restart rule above, which allowed a restart for any reason and counted
nothing:

- **Counting.** An execution counts once its first invocation returns. The runner then enters it
  in the ledger, `..9-measurements18-protocol-executions.jsonl`: its number, start, output
  file, commits, restart number and reason, and, when it ends, its exit code and status.
- **Refusal.** While the ledger holds a counted execution, the runner refuses to start (exit 5)
  unless given `--restart N --reason "<why>"`, N being the number of executions counted so far,
  so 1. N and the reason are written into the output file and the ledger.
- **One restart, only after a stop.** A restart is allowed once in all, and only after an
  execution that stopped part way: exit 3 after an invocation returned, exit 4, or a hard kill (a
  start in the ledger with no end). An execution that ended with exit 0, 1 or 2 is the protocol's
  outcome and is never rerun.
- **Void numbers.** Every number of a stopped execution stays in its file, void, and never enters
  a figure; the file's status says so. An execution blocked or stopped before its first
  invocation returned produced no number and does not count.

### 4.5 Correctness gate

In every invocation of both arms, every tracking field (all of the row except `end_to_end_fps`,
`detect_track_fps`, `decode_ms_per_frame` and `timing_passes`) must equal that video's row in
`baseline/fullscreen_video.json`'s `report_set`. One difference stops the protocol (exit 2) and no
speed figure is published: different tracking means the code timed is not the code whose
tracking is published.

### 4.6 The figures, fixed now, whatever they turn out to be

From the 3 valid runs, for each arm, a video's value in a run being its `end_to_end_fps` (the
median of its 3 passes):

- **F1:** the median of the 3 runs' medians over the 5 videos without the dropout (the A12
  figure's definition, over 3 runs);
- **F2:** the same over the 5 videos with the dropout;
- **F3:** every video's minimum over the 3 runs, all 10 listed, and the smallest of them with its
  video;
- **F4:** branch over `main`, paired within each interleaved pair: the median and the minimum over
  the 30 pairs.

The branch's verdict, reported either way: the **target** is met if all 10 minimums (F3) are at
least 20.00 FPS, and the **margin** is met if all 10 are at least 25.00 FPS (20 plus 25%). Figures
are reported to 2 decimals, bad ones included, with the machine named beside them.

### 4.7 Not decided here

Whether and where the deck and the portal text quote F1 to F3 is lane C's call, through the
freeze table; this protocol fixes only how the numbers are made.

## Definition of done

1. The profile, before and after, on the same clip (the pull request).
2. Detection and tracking bit-identical on all 10 report videos, 0 tracking fields different from
   the A10 baseline, `verify.py --lane a` RESULT: PASS, the video tests passing.
3. This file and `core/speed_protocol.py` committed before any run of the protocol; before the
   parent's run, only the labelled smoke.
4. The pull request open, never merged by an agent. The parent runs section 4 on an idle laptop.
