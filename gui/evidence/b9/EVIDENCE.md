# TASK-B9: live error chart and pointing angle

Windows display custom scale: 125%; resolution: 1920 x 1080. The body scrolls. The
chart, legend, five target readouts, and footer were visible after scrolling in both
completion screenshots. No text was cut off.

![Scenario 0 at completion](scenario0-complete.jpg)

![Scenario 12 at completion](scenario12-complete.jpg)

Commands were run from the repository root with Python 3.12.14. Both scenario commands
used `--exit-on-complete --diagnostics` and completed 600 frames, exit code 0.

| Scenario 0 measurement | Processing FPS | Display FPS |
| --- | ---: | ---: |
| Before chart, main caea801a | 99.5904 | 28.8932 |
| After initial chart, this branch | 143.8964 | 30.0068 |
| After bounding chart history, this branch | 126.6464 | 30.0219 |

The current processing result is 27.17% above the before-chart run and exceeds the
required floor of 94.6109 FPS. These are individual runs on a laptop with normal
background activity, so they are not evidence that drawing the chart speeds up
processing. Chart painting runs in `_render_latest`, outside `Session.compute_seconds`.

`python -m unittest gui.test_gui gui.test_session gui.test_video`: 35 tests, OK,
74.094 s. The skipped-paint test checked that all 15 session frames entered the
chart buffer after repaint. Two more tests checked that a longer source retains at
most 302 chart samples while preserving the state before the displayed window.
Another test checked the angle value with the FOV
changed to 8 degrees; the scale was 218.166156 microradians per pixel. At the
default 4 degrees and 640 px, it is 109.083078 microradians per pixel.

Scenario 0 completion showed 4.33% target loss, 0.800 s re-acquisition, and 5/5
targets. Scenario 12 completion showed 7.17% target loss, 0.800 s re-acquisition,
and 4/5 targets. These are the displayed results, not new baseline values.
