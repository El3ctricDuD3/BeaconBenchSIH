# How work gets in

Everything arrives as a pull request that Nilay reviews and merges. Nobody pushes to `main`.

**Read this part, because the rule is not enforced by the server.** GitHub Free does not
allow branch protection on a private repository. Both the branch-protection API and the
rulesets API return `403 Upgrade to GitHub Pro`, measured 2026-09-18. So `main` is protected
by agreement, not by a check that will stop you.

What does run automatically is `.github/workflows/regression.yml`. On every pull request and
every push to `main`, it re-runs the 12 disturbance scenarios and fails if the headline result
moves off 9 of 12, if the external-frame-source path stops passing 5 of 5, or if the
published worst case stops being reported. A red tick is not a suggestion.

## The loop

1. Pick the next task from [TASKS.md](TASKS.md).
2. Branch from `main`. Name it `lane-b/<thing>` or `lane-c/<thing>`. **The prefix matters:**
   CI reads it to decide which directories you were allowed to touch.
3. Work only inside the directories your task file says you own.
4. Run `python verify.py --lane b` (or `--lane c`). It must print `RESULT: PASS`.
5. Open a pull request against `main`.
6. Paste the `verify.py` output plus the evidence your task file asks for.
7. Nilay re-runs the checks and merges, or sends it back.

## The one command

```bash
python verify.py --lane b
```

CI runs this same file, so green locally means green in CI. It checks, in order: the suite
runs at all; every scenario's measured values against the committed baseline, exactly; the
claims the deck makes (9 of 12, the external frame source path, the published failure
boundary); throughput; that no unapproved or banned dependency crept in; that everything
compiles; and that you stayed inside your lane.

Two notes on what it does and does not enforce:

- **Throughput is reported locally, enforced in CI.** FPS moves with machine load, so a busy
  laptop would fail a floor that means nothing. The numbers always print. CI runs on a quiet
  machine and enforces 60 FPS, measured against 84 to 100 on the runner.
- **Everything else is exact.** The simulation is seeded and deterministic; the same eleven
  scenarios produced identical values on Windows and on Ubuntu, to the last decimal. So any
  drift is a real behavioural change, not noise.

## What gets a PR sent back without review

- **No acceptance evidence.** Every brief lists what the PR must demonstrate. A PR that
  asserts it works instead of showing it works is not reviewed.
- **Files outside your lane.** Lane B writes `gui/` and `packaging/`. Lane C writes
  `reporting/` and `docs/`. Both may add notes under `tasks/`. **Everything else, including
  every file at the repository root, belongs to lane A.** If you needed something from
  `core/`, the answer was an issue, not an edit.
- **Any edit to the verification layer.** `verify.py`, `CLAUDE.md`, `AGENTS.md`,
  `CONTRIBUTING.md`, `TASKS.md`, `README.md` and `.github/` are lane A's. This is not
  territorial: a lane that can edit the thing that checks it is not being checked. A test
  branch once weakened the `7 of 11` assertion in `verify.py` and the script still reported
  PASS on all 12 checks, which is why the rule is now enforced rather than assumed.
- **A measured number changed with no explanation.** Run the baseline diff. If your change
  moved a result, that is either a bug you introduced or a finding worth reporting. Both need
  saying out loud in the PR.
- **A new runtime dependency that was not discussed.** The claim on the deck is now "no GPU,
  no cloud, no internet, no external dataset". "NumPy and Pillow only" was retired on
  2026-09-21 when TASK-A5 added `av` for `.mp4` input, which is 30% of the marks; the
  allowlist in `verify.py` carries the reason. Build-time tools are fine. Runtime ones change
  what we can say, and the correction goes everywhere the old claim appeared.
- **A failing result quietly dropped.** Two of our results miss ISRO's targets. They are
  published on purpose.

## The review rule, for whoever merges

Run the acceptance checks. Do not read the diff and approve on impression. A PR that cannot
demonstrate its own acceptance check does not get merged because the code looked reasonable.

## The baseline

`baseline/scenario_baseline.json` is the record of what the software measurably does. Every
scenario's acquisition time, mean error, p95, max, loss, re-acquisition, saturation and
target count live there and are compared exactly.

**Changing that file changes what we claim to ISRO.** CI blocks any pull request that edits
it unless the description contains a line starting `BASELINE CHANGE:` explaining which value
moved and why. Never edit it to make a red check go green; that is the one action that turns
a verification layer into decoration.

## Commit messages

Say what changed and what you verified. "Add GUI" tells the reviewer nothing; "Tkinter window
renders the camera view at 31 FPS measured on a Ryzen 5 5600H, headless run unchanged" tells
them what to check.
