<!--
Fill this in. A pull request missing the verify.py block or the task's evidence is sent
back without review. That is not pedantry: main is not server-protected on this plan, so
this description is the record that the work was actually checked.
-->

## Task

TASK-

## verify.py output

<!-- Paste the whole run, ending in RESULT: PASS. Not a summary of it. -->

```
```

## Evidence the task file asked for

<!--
Each task file has a "Verification checks the pull request must show" section. Answer every
numbered item here. Screenshots and recordings can be dragged into this box.
-->

1.
2.
3.

## Measured throughput

<!-- The FPS number you saw and the machine you saw it on. ISRO's target is 20 FPS.
     If yours is lower, put the real number here. A known slow number is a task;
     a hidden one is a defect. -->

FPS: on:

## Checklist

- [ ] `python verify.py --lane <b|c>` printed `RESULT: PASS`
- [ ] I only changed files inside the directories my task file says I own
- [ ] I added no runtime dependency beyond NumPy, Pillow and tkinter
- [ ] No measured number moved. If one did, I said so above and did not edit the baseline to hide it
- [ ] The headless path still works (`verify.py` proves this)
- [ ] I did not soften or omit either published failure: full-screen acquisition at 29.8% within 2 s, and the compound worst case, 53.25 px at 27.83% loss since TASK-A12 (449.33 px before)

<!--
If you edited baseline/scenario_baseline.json, CI will fail unless this description
contains a line beginning:

BASELINE CHANGE: <which value moved, and why>
-->
