# TASK-B6: prototype evidence for the submission, then the GUI catches up with core

> **Shivam: #16 (B5) was finished and merged by lane A on 2026-09-24 while you were away**
> (`6b880c8`). What changed on your branch after `7849fa2`: main merged in; the
> loaded-machine row measured on Nilay's laptop and labelled as not a two-party call
> (`gui/B5-EVIDENCE.md`, last section); review fixes: the SOURCE TIME tile and the pause
> message now show the displayed frame's time, not the next frame's; the no-decoder test has
> its own class so it runs when PyAV is absent; `gui/README.md` and `gui/EVIDENCE.md` date
> the 420.07 px worst case and the "no MP4 decoder" line. Run `git checkout main && git pull`
> before starting B6.

> **Reassigned 2026-09-24 while Shivam is away until Sunday 27 September.** Part 1 (the
> screenshots and the recording notes) moves to lane C as `TASK-C10` chain step 4b, because
> the deck freezes on Saturday 26 and needs them; lane C saves them under
> `docs/submission/prototype/` instead of `gui/evidence/submission/`, since `docs/` is its
> directory. Lane A finishes TASK-B5 (#16). **Shivam: when you return, start at part 2**, and
> check `TASKS.md` first for anything lane A picked up in the meantime.

> **A15 merged 2026-09-25 (#46): the learned scorer is selectable through `run.detector`.** The
> GUI built `fs.Detector()` itself and could not run it. **Lane A did that part of B6 while you
> were away** (Nilay's decision), #48 `a6117a9`: the session calls `make_detector`, a Detector
> control (classical, learned) trains the scorer on a thread with a notice, `--detector` on the
> command line, `--scenario` takes all 12 presets, and `gui/test_gui.py` gained 3 tests (10 of 10).
> Read #48 and `git log -- gui/` before part 2.

> **A10's speed half merged 2026-09-24 (#39).** A 2000 x 2000 video runs 7.6 times faster end
> to end (5.29 -> 39.94 FPS in core's own study), so part 4's executable measurement at
> 2000 x 2000 should now clear 20; rebuild before measuring. The `measured` field is not in
> core yet: it arrives with A10's tracker half, in October.

Lane B. **Starts the moment TASK-B5's pull request (#16) is marked ready. Do not wait for it
to merge.** One pull request per step below.

## Chain

This task runs as a chain (`CLAUDE.md` / `AGENTS.md` step 8). Work through the steps in this
order, straight on from one to the next, without waiting to be asked:

| step | what | unblocked when |
|---|---|---|
| 1 | Part 1: prototype screenshots and the recording notes | now |
| 2 | Part 3a: open a scenario file; square target and the optional motions in the controls | now (A6 and A7 are merged) |
| 3 | Part 2: the GUI uses `make_detector` | TASK-A8 is DONE |
| 4 | Part 3b: linear platform motion, lock only with a measurement, wide-field acquisition | TASK-A11, A10 and A14 respectively, each item on its own |
| 5 | Part 4: rebuild and re-measure the executable | every lane A task on the board is DONE |

**How to tell whether a step is unblocked.** Run `git fetch origin` and read
`git show origin/main:TASKS.md`. A step is unblocked when every lane A task it names shows
**DONE** there. Check again before each step, because lane A may land work while you are in
the middle of the chain.

**Branching.** Steps 1 and 2 need B5's code, which may not be on `main` yet. If #16 is still
open, branch from `lane-b/demo-frame-rate` and open the PR **against `main`**, recording the
base tip, exactly as `CLAUDE.md` describes. Once #16 is merged, branch from `main`.

**When to stop.** When every remaining step is either in an open PR or blocked. Then report:
every PR URL you opened, and every blocked step with the lane A task it is waiting for.
When Nilay later says `Do TASK-B6` again, resume at the first step that has no PR yet.

**Never skip a step because it is blocked and then do it half-way.** A blocked step is left
entirely alone until its dependency is DONE; nothing is stubbed against an interface that
does not exist yet.

## Why this exists

Two inputs arrived on 2026-09-23:

1. **An independent audit** scored main at 62.2 of 100 and main plus PR #16 at 68.8. Two of
   its findings are in lane B's code; the rest are in `core/`, and lane A is fixing them.
   The decision is to **fix everything now, and keep improving after it is fixed**, not to
   publish weaknesses and stop. The report is in `docs/submission/JUDGE-REPORT.md`.
2. **The internal hackathon judges** said the deck was cramped, asked where the innovation
   unique to this entry is, and asked about encryption. Lane C redesigns the deck
   (TASK-C10). The deck template's technical-approach slide asks for a "working prototype",
   and the only honest evidence of one is the real application running. That is part 1.

---

## Part 1: real prototype evidence for the deck. Start as soon as #16 is marked ready.

### Screenshots

From the packaged executable on a normal desktop, not the source run, PNG at the screen's
native resolution. Save to `gui/evidence/submission/`.

| file | what must be visible |
|---|---|
| `s1-video-tracking.png` | a supplied `.mp4` being tracked: pointing controls visibly disabled, error shown as unavailable, SNR on screen, the detection overlay on the beacon |
| `s2-scenario-live.png` | a simulated scenario running with the live statistics panel and overlay. Salt and pepper 10% shows the overlay holding the beacon through visible noise, which is the most persuasive frame we have |
| `s3-csv-export.png` | the exported per-frame centroid CSV open next to the window, header row visible |

Write `gui/evidence/submission/README.md` with, for each image: the commit SHA it was taken
from, the exact file or scenario, and what the evaluator is meant to see in it.

### A demo recording, for the portal's optional YouTube field

60 to 90 seconds of the real application: open an `.mp4`, track it, export the CSV; then one
simulated scenario with disturbances on.

- **Real screen capture only.** Tools such as RunwayML may be used to trim, caption or add a
  voice track. **Never to generate footage**, and never to render anything presented as the
  prototype or as a result. A generated "demo" of software that exists is still a
  misrepresentation, and at a finale the evaluator runs the real thing.
- Keep the video out of git. Commit `gui/evidence/submission/RECORDING.md` stating the build
  SHA, the capture tool, the scenario and file used, and the duration. Nilay decides whether
  it is uploaded.

### Definition of done, part 1

`python verify.py --lane b` PASS; the three screenshots and the two README files committed;
the PR shows each screenshot inline.

---

## Part 2: the GUI uses the same detector as `run()`. Waits for TASK-A8.

**The audit's finding.** Square targets are detected with a plateau-aware detector in
`core.fsoc_spike.run()` but with the plain one in `gui/session.py` (around line 122) and in
`reporting/`. On a 20 px square the logged path errs 1.79 to 1.89 px where `run()` errs 0.03
to 0.11 px. It is the third time a copy of the loop has drifted from `run()`.

TASK-A8 adds `core.fsoc_spike.make_detector(sc)` so there is one place that decides which
detector a scenario gets.

**Landed in #25, 2026-09-23.** The interface, exactly:

```python
from core.fsoc_spike import make_detector

det = make_detector(sc)               # sc is a core.fsoc_spike.Scenario; returns a Detector
d = det.detect(img, predict=pred)     # unchanged: (cx, cy, snr) or None
```

It returns `Detector(flat_top=(sc.target_shape == "square"))` today, and TASK-A15 may make it
return the learned detector for a scenario that asks for one, so call it and never construct
a `Detector` yourself. `core.fsoc_spike.run(sc, detector=...)` also accepts an override; the
GUI and `trace()` should not need it.

Then:

- Replace the GUI's `Detector()` construction with `make_detector(sc)`.
- Add a test that runs a 20 px square scenario through the GUI session and through `run()`
  and requires the same mean error to float tolerance. **It must fail against the current
  code**; say in the PR that you checked.

Roughly 30 minutes.

---

## Part 3: expose what core can now do

**3a is unblocked now; 3b waits, item by item.** Each item ships when its lane A task is
DONE. Do not wait for all of them.

| part | capability | from | what the GUI needs |
|---|---|---|---|
| 3a | open a scenario file | A6, merged | a file-open control for `.json` scenarios. A bad file shows the loader's one-line message in the window, never a traceback. Test it with the three rejected files in `core/test_scenario_io.py` |
| 3a | square target, spiral, sinusoidal | A7, merged | selectable in the scenario controls; spiral and sinusoidal labelled as the annexure's optional motions, not mixed in with the mandatory four |
| 3b | linear platform motion at up to 20 px/frame | A11, **merged #26** | selectable, labelled with its real per-frame rate. The fields are below the table |
| 3b | lock shown only with a measurement | A10 | on the video path the lock indicator must follow core's new rule: "locked" only on frames with a detection. Coasting is shown as coasting |
| 3b | wide-field acquisition | A14 | a search-then-handover mode in the application itself |

**3b, linear platform motion: the interface A11 landed (#26).** Three `Scenario` fields:

| field | values | what it is |
|---|---|---|
| `platform_motion` | `"linear"` (default, the annexure's mandatory one), `"circular"`, `"figure8"`, `"spiral"`, `"random"` | the path the platform drags the line of sight along; `core.fsoc_spike.PLATFORM_MOTIONS` |
| `platform_px` | 0 to 20, px/frame | the peak rate along that path. **Your existing "Platform vibration, px/frame" slider already sets this field, and it now means what its unit says**: relabel it "Platform motion" and add a `platform_motion` selector beside it |
| `platform_wobble_px` | 0 to 40, px of amplitude | ours, the old 20 px oscillation two of the eleven use. Not an annexure parameter; leave it off the main controls |

A twelfth scenario, `platform linear, 20 px/frame`, is index 11. `gui/main.py` declares
`--scenario` with `choices=range(11)`, so it cannot reach it: use `range(len(scenarios()))`.
A11 also changed the tracker's search window, which reaches the GUI through
`tracker.pos` with no change on your side; `gui/test_session.py` passed 14 of 14 with it.
Your `gui/README.md` and `gui/EVIDENCE.md` quote the worst case at 420.07 px and 92.0%;
it is now **411.60 px and 92.5%**.

**3b, wide-field acquisition: the interface A14 landed (#61).** The window already runs it:
`gui/session.Session` calls core's search, and `--scenario 12` is the annexure's default, after
the twelve, which keep 0 to 11. Three optional `Scenario` fields, section `scene` in a file:

| field | values | what it is |
|---|---|---|
| `world_width_px`, `world_height_px` | 2000 to 20000, default 2000 | the annexure's "Screen Size (min.)": the screen the camera looks at, in pixels of the tracking field. **Not** `width` and `height`, which are the sensor, 640 x 480 |
| `initial_target_location` | `"random"` (the annexure's default), `(x, y)` screen pixels at least 24 px inside, or `"trajectory"` (the default, and all twelve) | where the target starts; the camera always starts at the screen's centre |

**How to request the acquisition stage:** any start but `"trajectory"` searches.
`core.fsoc_spike.make_acquisition(sc, dt, detector, slew_deg_s)` returns the component, or None
for a scenario that does not search; `Session` builds it with the window's Slew limit. Each
frame's stage is `session.last["stage"]`: `search` and `handover` are drawn at the 12.5 deg search
field, and every overlay on those frames is in that field's pixels; `confirm` and `tracking` are
at the 4 x 3 deg field. The window captions the camera view with the stage. A custom FOV is
refused for a scenario that searches (its search field is fixed at 12.5 deg); target speed works.

**Note on 3a's square target.** Until part 2 lands, the GUI detects squares with the plain
detector, which the audit measured at 1.79 to 1.89 px on a 20 px square against `run()`'s
0.03 to 0.11. Offer the option in 3a, and say in that PR that its accuracy is fixed by part
2; do not patch the detector choice locally, because that would be a fourth copy of the
decision `make_detector` exists to hold.

---

## Part 4: rebuild and re-measure the executable. After all lane A merges.

- Rebuild the one-file executable and repeat the clean-environment smoke test from B4 and B5.
- **Add a 2000 x 2000 test video.** The audit measured the whole pipeline at **5.44 FPS on a
  2000 x 2000 video** on a quiet machine, against a 20 FPS target, and the annexure says the
  supplied videos "cover a complete screen". TASK-A10 is the core fix. This part is where the
  packaged number gets confirmed. Generate the file with `gui/make_test_video.py` or
  `core.video_io.write_gray_mp4` at 2000 x 2000; keep it out of git and commit the
  command.
- Record: executable size, startup time, display FPS and processing FPS on the 640 x 480 and
  2000 x 2000 videos, and on the simulator.

---

## The standing rule for every part

**Relabel honestly, then keep improving.** If a number is bad, write it down as it is, and
then make it better and write the better number down beside the old one. Neither half
replaces the other.

## You own

`gui/`, `packaging/`.
