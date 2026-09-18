# How work gets in

Everything arrives as a pull request that Nilay reviews and merges. Nobody pushes to `main`.

**Read this part, because the rule is not enforced by the server.** GitHub Free does not
allow branch protection on a private repository. Both the branch-protection API and the
rulesets API return `403 Upgrade to GitHub Pro`, measured 2026-09-18. So `main` is protected
by agreement, not by a check that will stop you.

What does run automatically is `.github/workflows/regression.yml`. On every pull request and
every push to `main`, it re-runs the 11 disturbance scenarios and fails if the headline result
moves off 7 of 11, if the external-frame-source path stops passing 5 of 5, or if the
published worst case stops being reported. A red tick is not a suggestion.

## The loop

1. Branch from `main`. Name it `lane-b/<thing>` or `lane-c/<thing>`.
2. Work only inside the directories your brief says you own.
3. Open a pull request against `main`.
4. Paste the acceptance-check evidence from your brief into the PR description.
5. Nilay runs the checks and merges, or sends it back.

## What gets a PR sent back without review

- **No acceptance evidence.** Every brief lists what the PR must demonstrate. A PR that
  asserts it works instead of showing it works is not reviewed.
- **Files outside your lane.** If you needed something from `core/`, the answer was an issue,
  not an edit.
- **A measured number changed with no explanation.** Run the baseline diff. If your change
  moved a result, that is either a bug you introduced or a finding worth reporting. Both need
  saying out loud in the PR.
- **A new runtime dependency that was not discussed.** The claim "NumPy and Pillow only, no
  GPU, no cloud, no internet, no external dataset" is on the deck. Build-time tools are fine.
  Runtime ones change what we can say.
- **A failing result quietly dropped.** Two of our results miss ISRO's targets. They are
  published on purpose.

## The review rule, for whoever merges

Run the acceptance checks. Do not read the diff and approve on impression. A PR that cannot
demonstrate its own acceptance check does not get merged because the code looked reasonable.

## Baseline regression

`baseline/` holds committed reference outputs. Before opening a PR:

```bash
cd core && python fsoc_spike.py
```

Then confirm the scenario table still reads 7 of 11 with the same per-scenario numbers. If it
does not, say so in the PR rather than updating the baseline.

## Commit messages

Say what changed and what you verified. "Add GUI" tells the reviewer nothing; "Tkinter window
renders the camera view at 31 FPS measured on a Ryzen 5 5600H, headless run unchanged" tells
them what to check.
