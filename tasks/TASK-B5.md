# TASK-B5: make the display frame rate survive a live demonstration

Lane B. Unblocked, TASK-B1 through B4 merged in #12.

## First, the thing that changes how urgent this is

The annexure has **two** frame-rate numbers and they are not the same requirement:

- **Processing Speed, 20 FPS or more** (Performance Specifications, row 20). This is the
  scored one. It measures the detect, track and control loop.
- **Update Interval, 20 Hz or more** (Camera Motion Constraints, row 15). This is the
  simulated camera's own cadence.

Neither is "the rate at which a Tk window repaints". Your own evidence already reports
headless processing throughput at **24.7 to 34.5 FPS**, which clears the scored target, and
you were right to keep the two separate in `EVIDENCE.md`.

**So this is a demonstration-quality problem, not a specification failure, and the brief
should be read that way.** Do not let it be written up as a failed target, and do not let
anyone quote the display number as though it were the ISRO one.

## Why it still matters

Functional Verification is 20% of the marks and the annexure describes it as *"Teams are
given 10-15 minutes to demonstrate the software and its functionality"*. It is a live demo
in a room. Your measured display rates:

| run | display FPS | context |
|---|---:|---|
| source GUI, baseline | 18.38 | full headless verification running concurrently |
| source GUI, recording | 20.52 | recording overlapped the verification run |
| EXE, clean-venv smoke | **12.90** | hidden startup, desktop approval pending |
| EXE, salt-and-pepper, foreground | 21.17 | foreground, nothing else running |

A window updating at 12.90 FPS looks like a program struggling, whatever the log says. The
gap between 12.90 and 21.17 is also load-dependent, and a demonstration machine is never as
quiet as a test machine.

## Goal

A display rate that holds at or above 20 FPS in the foreground on a laptop doing other
things, and never degrades the processing loop to get there.

## Definition of done

- **Profile first, and commit the profile.** Split the per-frame cost into simulation,
  detection and tracking, array-to-image conversion, and Tk blit. Guessing which one
  dominates is how the wrong thing gets optimised. In this kind of loop the array-to-
  PhotoImage conversion is usually the largest single cost, but measure it rather than
  assume it.
- **Decouple display cadence from processing cadence** if the profile supports it. The
  processing loop is what is scored and it must keep its rate; the display may drop frames
  without affecting any measured number. Dropping display frames is legitimate and should be
  stated in the manual. Dropping *processing* frames is not.
- Re-measure all four rows of the table above, plus one new row: **foreground, with a
  browser and a video call running**, which is what a demonstration laptop actually looks
  like.
- If the target still cannot be held, say so with the number. A known 17 FPS that is
  explained is better than an unexplained stutter in the room.

## Verification checks the pull request must show

1. `python verify.py --lane b` ending in `RESULT: PASS`, with **no measured value moved**.
2. The per-frame profile, before and after, as a breakdown not a total.
3. The re-measured display FPS table including the loaded-machine row.
4. Explicit confirmation that **processing throughput did not fall**. If display improved by
   starving the loop that is scored, that is a regression dressed as a fix.

## You own

`gui/`, `packaging/`.

## Notes

Two traps worth naming.

**Do not raise the display rate by reducing what is drawn** until the profile says the
drawing is the cost. Removing the detection overlay would help the number and hurt the demo,
which is backwards: the overlay disagreeing with the beacon under salt-and-pepper noise is
one of the more persuasive things a juror can watch.

**Do not tune on an idle machine.** Your 21.17 FPS row was measured foreground with nothing
else running. That is the best case and it is not the room.
