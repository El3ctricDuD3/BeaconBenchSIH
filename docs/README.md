# docs/ — lane C

Owned by lane C, see `briefs/BRIEF-lane-C-report-and-logs.md`.

Holds the 10 to 15 page technical report and the user manual, both mandatory deliverables.

| file | what |
|---|---|
| `technical-report.md` | the report, written in full as of TASK-C3. ISRO's eight sections in ISRO's order, plus the provenance table as Appendix A |
| `user-manual.md` | installation, running, the scenario file format, every parameter with unit and range, the graphical interface, and how to read the performance log |
| `check_provenance.py` | verifies every numeric claim has a source file that exists |
| `page_count.py` | renders the report to a paginated PDF and checks the count is 10 to 15 |
| `submission/check_freeze.py` | the freeze pass: every number the deck and the portal text quote is traced in `submission/FREEZE-TABLE.md`, and the freeze's mechanical limits hold |
| `sources/` | committed script output for numbers that have no file in `baseline/` |

## Checking the report

```bash
python docs/check_provenance.py              # every number has a source
python docs/check_provenance.py --self-test  # the checker's own three regressions
python docs/page_count.py                    # rendered page count, must be 10 to 15
```

`check_provenance.py` prints how many numeric claims the report makes and how many have a
traced source. Those two must be equal; it exits non-zero if they are not, if a cited file is
missing, or if a claim ID is reused. Run it after adding any number to the report.

It also checks the other direction, which is the one that matters more. Counting rows only
proves that every claim *you listed* has a source; it cannot catch a number typed straight
into the prose and never listed, because that leaves the counts equal and the check green.
So it scans sections 1 to 8 and reports any decimal value that appears neither in the
provenance table nor in a file the table cites. A figure quoted from the scenario table is
therefore covered by the table-level `PERF-TABLE` claim without needing its own row, because
the value is in `baseline/scenario_baseline.json`. Integers are not scanned: section numbers
and ordinary counts would drown a real finding. It is a net, not a proof, and the docstring
says so.

`--self-test` pins three things that have already been wrong once each. Two are subtleties
in that scan: decimals are matched **whole** rather than as substrings, since an untraced
`6.8` would otherwise pass on the strength of a `6.88` somewhere in the sources; and the
evidence slice stops at Appendix B, because Appendix B lists claims dropped **for having no
source** and counting its numbers as evidence would invert its meaning. The third is in
reading the table: a claim ID may start with a task name, as `A9-1` does. The row pattern
once skipped such a row silently, taking it out of both counts, so they stayed equal and the
check stayed green while its cited file went unchecked.

`--self-test` runs against a fixed fixture inside the script, not against the report. That
matters: an earlier version injected into the live report, so the probes depended on `6.88`
and `113.95` staying where they were, and an unrelated edit could have left the assertions
passing while they tested nothing. It needs no files and works while the report is mid-edit.

`page_count.py` lays the document out at A4 with Pillow, which measures real glyph advances,
and writes `docs/out/technical-report.pdf`. No PDF toolchain is installed and none is worth a
dependency argument, so this is the paginator: faithful enough that the page count is
measured rather than assumed, and it prints its page geometry and its font so the number can
be checked. A LaTeX build would differ by about a page either way.

**The font is the one Pillow carries inside itself, Aileron Regular, on every machine.** It
used to take the first system font it found, DejaVu before Segoe UI, so the same report was
15 pages on Windows and 19 on Ubuntu, where CI failed it while every Windows run passed. One
built-in face makes the count the same wherever the same Pillow runs.

It prints two counts: ISRO's eight sections alone, and the full document including the
provenance appendices. **The gate uses the full document**, which is the conservative choice,
but both are shown so nobody has to take on trust which one is being checked. Table rows wrap
rather than being clipped; an earlier version trimmed them, which lost text from the PDF and
understated the count by a page.

## Checking the submission

```bash
python docs/submission/check_freeze.py              # the freeze pass: every quoted number traced
python docs/submission/check_freeze.py --self-test  # its rounding and number matching
```

`submission/FREEZE-TABLE.md` is the one list the PDF, the three portal text blocks and the
video may quote (checklist K4). Every number in the deck, slide text and chart values, and in
the three blocks of `SUBMISSION-TEXT.md` needs a row naming the place that quotes it: traced
to the line of a committed file that holds it, or listed as not a measurement, such as a slide
number, an identifier or a year. A traced line must hold the number as quoted, allowing for
rounding and for a fraction quoted as a percentage, so `89.2%` passes against `0.8917` and
`449.34` fails against `449.33`. The same run checks the freeze's mechanical limits: 6 slides
with the template's headings, at most 150 words on a content slide by TASK-C10's own count,
the PDF under 10 MB with 6 pages, each block inside its character cap, ASCII only. It reads
the `.pptx` with the standard library, because `python-pptx` is not on the allowlist.

It cannot see a number written as a word or drawn inside an image, or tell whether a number
means what its key says. Rows whose number is a word are traced by hand.

## Why `sources/` exists

The lane C brief requires every number in the report to be regenerated from a committed
output file rather than typed from memory. Most generating scripts have committed output in
`baseline/`, which is lane A's and read-only to us. These four only print, so their output is
captured here:

| file | generated by | seed |
|---|---|---|
| `sources/turbulence-finite-screen.txt` | `core/test_finite_screen.py` | `default_rng(23)` |
| `sources/turbulence-subharmonics.txt` | `core/tune_subharmonics.py` | `default_rng(11)` |
| `sources/atmosphere-scales.txt` | `core/atmosphere_scales.py` | none; arithmetic |
| `sources/shape-motion-results.txt` | `python -m core.shape_motion_results`, after TASK-A9 | every scenario seeded |
| `sources/shape-motion-results-a11.txt` | the same, 2026-09-23, after TASK-A11 and before TASK-A9 | kept for the figures A9 moved |
| `sources/shape-motion-results-a7.txt` | the same, 2026-09-22, before TASK-A11 | kept for the figures A11 moved |

All six are deterministic, so re-running a script at the commit that produced its file
reproduces that file. A run today reproduces only the current `shape-motion-results.txt`: the
`-a11` file is from main `c625f79`, the `-a7` file from TASK-A7's merge (#22), each with the
tracker as it was then. The throughput verdicts in the three shape files are the one exception,
and their headers say so. Five files carry a header naming the script, the run date and the
interpreter; `atmosphere-scales.txt` is the script's output verbatim.

If lane A would rather these lived in `baseline/` alongside the others, that is a better home
and lane C will drop them; it needs a lane A commit, which is why they are here for now.
