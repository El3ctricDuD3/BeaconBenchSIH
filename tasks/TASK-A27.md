# TASK-A27: a LEO-pass mission scenario with pointing in microradians (challenge C2)

Lane A (core/, reporting/). Written by lane A on Mon 28 Sept, 22:15 IST. Due: PR by Tue 29 Sept
15:00. Any agent can run it: "Do TASK-A27".

## Why
Judges from ISRO's optical-communication side think in links: a pass, a pointing budget in
microradians, a hand-over to fine pointing. Our scenarios currently omit an ISS pass with a link budget
and a LEO ground station. BeaconBench's scenarios are screen-space. This task adds one mission
scenario that ties our tracker to a real pass geometry, with no new dependency.

## The model (keep it physically honest and simple; state every assumption)
- A circular orbit at a stated altitude (for example 550 km, a typical LEO), a ground station at a
  stated latitude, one overhead pass: analytic two-body geometry in NumPy (no SGP4, no TLE, no
  download). Output: the satellite's azimuth and elevation, and their rates, over the pass.
- Coarse pointing is open loop from the predicted orbit, so what our camera sees is the residual:
  the beacon's offset from boresight caused by a stated ephemeris timing error (for example 0.1 to
  1 s, giving an offset of angular rate x timing error) plus the platform disturbances our scenarios
  already model. Map it to the camera: 640 px over 4 degrees, so 1 px = 109.08 microradians.
- A user-defined motion path: let a scenario take the beacon's per-frame offset from a CSV (it also
  closes the annexure's optional "user-defined path" row in docs/submission/TRACEABILITY.md). Add
  it additively; every existing scenario must stay bit for bit the same.
- Run the existing tracker on the pass's hardest window (the highest angular rate, near the
  closest approach) and report: acquisition, pointing error in pixels and microradians, the share of
  frames within a fine-pointing hand-over range, and the pointing loss for a Gaussian beam of a
  stated divergence (loss = exp(-2 (error / divergence)^2), in dB). Every physical parameter
  (divergence, hand-over range, timing error) is cited to a public source in the PR; Gemini can read
  long public papers for this. If a value cannot be cited, say it is illustrative.

## Deliverables
core/mission_pass.py (the geometry and the CSV path), a scenario entry or command, a record in
baseline/ (mission_pass.json), one figure for the deck (Pillow: the pass track and the pointing
error over time), tests (the geometry against a hand calculation; the CSV path reproduces a built-in
motion bit for bit), `python verify.py --lane a` RESULT: PASS with "no measured value moved", and
the numbers Krishna needs with file:line.

## Rules for whoever runs this task (a Claude, Codex, Antigravity or Gemini agent, or a person)

- Read CLAUDE.md (same as AGENTS.md) first: lanes, the branch, `python verify.py --lane a`
  (or b) must print RESULT: PASS, never push main, never change a measured number to pass a check.
- Commits carry no Co-Authored-By line and no line naming an AI tool; the PR description has no
  "Generated with" line. No em-dashes. Times come from the clock, never estimated.
- No new runtime dependency: NumPy, Pillow, av and tkinter only. No network calls in shipped code.
- Presentation rule (Nilay, Mon 28 Sept): judge-facing text leads with strengths and describes a
  limit as work in progress with its exact number, never as a failure. PRs and task files still
  state plainly whether a pre-registered bar was met.
- If docs/submission/FREEZE-TABLE.md cites a line you move, re-point that row; run
  `python docs/submission/check_freeze.py`.
- Open a PR against main and stop; lane A reviews and merges. Post progress on the team page's
  thread: issue #58 (lane B) or #59 (lane C), or tell Nilay. The team page: https://claude.ai/artifact/LFLbJUAghdpe1HxzGqGLs6
