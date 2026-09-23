# TASK-B6: prototype evidence for the submission, then the GUI catches up with core

Lane B. **Starts after TASK-B5 (PR #16) is merged.** Four parts. Part 1 has no other
dependency; parts 2 to 4 each wait for a named lane A task, and `TASKS.md` says whether it
has landed. Do the parts in order and open one pull request per part, so nothing waits on
the slowest piece.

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

## Part 1: real prototype evidence for the deck. Start as soon as B5 merges.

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
detector a scenario gets. Then:

- Replace the GUI's `Detector()` construction with `make_detector(sc)`.
- Add a test that runs a 20 px square scenario through the GUI session and through `run()`
  and requires the same mean error to float tolerance. **It must fail against the current
  code**; say in the PR that you checked.

Roughly 30 minutes.

---

## Part 3: expose what core can now do. Waits for TASK-A9 to A12 as each lands.

Each item ships when its lane A task has merged. Do not wait for all of them.

| capability | from | what the GUI needs |
|---|---|---|
| open a scenario file | A6, merged | a file-open control for `.json` scenarios. A bad file shows the loader's one-line message in the window, never a traceback |
| square target, spiral, sinusoidal | A7, merged | selectable in the scenario controls; spiral and sinusoidal labelled as the annexure's optional motions, not mixed in with the mandatory four |
| linear platform motion at up to 20 px/frame | A11 | selectable, labelled with its real per-frame rate |
| lock shown only with a measurement | A10 | on the video path the lock indicator must follow core's new rule: "locked" only on frames with a detection. Coasting is shown as coasting |
| wide-field acquisition | A14 | a search-then-handover mode in the application itself |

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
