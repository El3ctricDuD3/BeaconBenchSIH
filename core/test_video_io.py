"""Self-check for .mp4 ingest, the Benchmark Performance-2 path.

    python core/test_video_io.py

Short scenarios, not the full 600-frame runs: this proves the reader, the isolation of
the decoder and the truth-free contract in under a minute. The published numbers are
proved by `verify.py` and by `core/video_roundtrip.py`.

Every test that needs a video makes its own by rendering a scenario and encoding it,
because that is the only honest way to exercise a decoder before ISRO supplies a file.
"""

import ast
import math
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402
from core.video_io import (  # noqa: E402
    VideoFrameSource, decoder_available, probe, write_gray_mp4,
)


def _render(sc, n=None):
    """Frames and truths straight from the simulator, before any encoding."""
    gen = fs.SceneFrameSource(sc)
    n = n if n is not None else int(sc.duration_s * fs.FPS_NOMINAL)
    frames, truths = [], []
    for i in range(n):
        t = i * fs.DT
        frames.append(gen.frame(t, 0.0, 0.0))
        truths.append(gen.truth(t))
    return frames, truths


def test_decoder_import_is_isolated():
    """`import av` appears inside a function and nowhere at module level.

    This is the property that lets every other module, the eleven scenarios and the GUI
    keep working on a machine with no decoder installed. Asserted against the syntax
    tree rather than by reading it, because a later edit could quietly move the import
    to the top of the file and nothing else would notice.
    """
    tree = ast.parse((ROOT / "core" / "video_io.py").read_text(encoding="utf-8"))
    top_level = set()
    for node in tree.body:                      # module level only, not nested
        if isinstance(node, ast.Import):
            top_level.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            top_level.add(node.module.split(".")[0])
    assert "av" not in top_level, f"decoder imported at module level: {top_level}"

    # and no other module in core/ imports it at all
    for py in (ROOT / "core").glob("*.py"):
        if py.name == "video_io.py":
            continue
        src = py.read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(src)):
            if isinstance(node, ast.Import):
                assert not any(a.name.split(".")[0] == "av" for a in node.names), py.name
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] != "av", py.name


def test_detector_searches_a_frame_larger_than_the_sensor():
    """Regression: the detector used to clamp its windows to the 640x480 constants.

    BP-2 says the supplied video "covers a complete screen", and the parameter table's
    screen size is at least 2000x2000. A frame larger than the sensor must be searched
    all the way to its corners. Before the fix this returned None: the beacon sat
    outside the region the detector was willing to look at, whatever was on screen.
    """
    h, w = 1080, 1920
    img = np.full((h, w), 18.0, dtype=np.float32)
    cx, cy = 1500.7, 900.3
    yy, xx = np.mgrid[880:921, 1480:1521]
    img[880:921, 1480:1521] += 210.0 * np.exp(
        -(((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * 2.5 ** 2))
    )
    img = np.clip(img, 0, 255).astype(np.uint8)

    d = fs.Detector().detect(img)
    assert d is not None, "detector found nothing in a 1920x1080 frame"
    assert math.hypot(d[0] - cx, d[1] - cy) < 0.5, d

    # and with a prediction, which is the path that carried the same bug
    d2 = fs.Detector().detect(img, predict=(1495.0, 895.0))
    assert d2 is not None and math.hypot(d2[0] - cx, d2[1] - cy) < 0.5, d2


def test_detector_region_smoothing_is_exact():
    """TASK-A10: smoothing only a region must equal smoothing the frame, bit for bit.

    The locked search now smooths near the prediction instead of the whole frame. That is
    an optimisation, not a change of method, only if every value it reads is identical,
    including at the frame edges, where the old np.roll version wrapped around.
    """
    rng = np.random.default_rng(3)
    for h, w in ((480, 640), (37, 53)):
        f = rng.normal(40.0, 9.0, (h, w)).astype(np.float32)
        acc = np.zeros_like(f)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                acc += np.roll(np.roll(f, dy, axis=0), dx, axis=1)
        full = acc / 9.0
        assert np.array_equal(fs._box3(f, 0, h, 0, w), full)
        for y0, y1, x0, x1 in ((0, 5, 0, 7), (h - 4, h, w - 6, w), (3, h - 2, 10, 20)):
            assert np.array_equal(fs._box3(f, y0, y1, x0, x1), full[y0:y1, x0:x1]), (y0, x0)

    # and the detector's answer, locked, with the region path on and off
    img = rng.normal(30.0, 6.0, (480, 640)).astype(np.float32)
    img[200:230, 300:330] += 150.0 * np.exp(-((np.mgrid[200:230, 300:330][1] - 314.3) ** 2
                                              + (np.mgrid[200:230, 300:330][0] - 215.6) ** 2)
                                             / (2 * 2.5 ** 2))
    for flat_top in (False, True):
        det = fs.Detector(flat_top=flat_top)
        on = det.detect(img, predict=(310.0, 212.0))
        det.ROI_SMOOTHING = False
        off = det.detect(img, predict=(310.0, 212.0))
        assert on == off, (flat_top, on, off)


def test_detector_uint8_frame_is_exact():
    """TASK-A18: a decoded (uint8) frame must be detected exactly as its float32 copy is.

    A uint8 frame skips the whole-frame float32 copy, takes its median and MAD from a 256-bin
    histogram and, unlocked, its box from integer sums. That is an optimisation, not a change of
    method, only if the answer is the float32 route's bit for bit: here on noise, a beacon, a
    frame clipped at 0 and one with salt, locked and unlocked, above and below the 4 x 640 x 480
    size where the statistics are decimated.
    """
    rng = np.random.default_rng(18)
    for h, w in ((480, 640), (1000, 1300), (37, 53)):
        yy, xx = np.mgrid[0:h, 0:w]
        for kind in ("noise", "beacon", "clipped", "salt"):
            f = rng.normal(40.0, 9.0, (h, w))
            if kind != "noise":
                f += 150.0 * np.exp(-((xx - 0.6 * w - 0.3) ** 2 + (yy - 0.4 * h - 0.7) ** 2) / 12.5)
            if kind == "clipped":
                f -= 45.0                                # most pixels at 0: the CLIP_AWARE branch
            if kind == "salt":
                f[rng.random((h, w)) < 0.02] = 255.0     # 2% at 255: the IMPULSE_MEDIAN branch
            u8 = np.clip(np.rint(f), 0, 255).astype(np.uint8)
            for predict in (None, (0.6 * w, 0.4 * h)):
                a = fs.Detector().detect(u8, predict=predict)
                b = fs.Detector().detect(u8.astype(np.float32), predict=predict)
                assert a == b, (h, w, kind, predict, a, b)


def test_detector_non_c_order_frame_is_exact():
    """Review of #67, D1: a locked frame not in C order (np.asfortranarray, a transpose, np.rot90)
    must be detected exactly as d8579dc, before TASK-A18, detected it.

    The region map takes the frame's memory layout, as it did before, so the centroid's sums add
    in the same order. At 01e2380 the map was always C order and these frames moved in the last
    bits (F order: cx 0x1.7d2d39faddec9p+3 before, 0x1.7d2d3814aec47p+3 there). The expected
    values are d8579dc's Detector on these frames, as float.hex. Decoded video is C order, so no
    published number moved either way.
    """
    i = np.arange(21 * 21, dtype=np.uint64).reshape(21, 21)
    u8 = (31 + (i + 7) * 2654435761 % 4294967296 % 19).astype(np.uint8)   # integer only: no RNG
    u8[7:12, 10:15] += np.array([[10, 30, 45, 30, 10], [30, 90, 130, 90, 30], [45, 130, 190, 130, 45],
                                 [30, 90, 130, 90, 30], [10, 30, 45, 30, 10]], np.uint8)
    snr = "0x1.8539e045ce3f1p+5"
    want = {"F order": ("0x1.7d2d39faddec9p+3", "0x1.20c9cf314824ap+3", snr),
            "transposed": ("0x1.20c9cdc0eff52p+3", "0x1.7d2d3814aec47p+3", snr),
            "rot90": ("0x1.20c9cdc0eff52p+3", "0x1.02d2c4bb0229dp+3", snr),
            "F order float32": ("0x1.7d2d39faddec9p+3", "0x1.20c9cf314824ap+3", snr)}
    for name, frame in (("F order", np.asfortranarray(u8)), ("transposed", u8.T),
                        ("rot90", np.rot90(u8)), ("F order float32", np.asfortranarray(u8.astype(np.float32)))):
        iy, ix = np.unravel_index(int(np.argmax(frame)), frame.shape)
        got = fs.Detector(k=0.0).detect(frame, predict=(float(ix), float(iy)))
        assert tuple(float(v).hex() for v in got) == want[name], (name, got)


def test_detector_finds_a_beacon_on_a_noiseless_black_frame():
    """TASK-A12's low-light correction takes the noise from the upper half of a frame mostly at 0.
    On a frame that is 0 everywhere but the beacon, that half is flat too, and the SNR divided by
    zero. It must detect the beacon instead, as the MAD branch always did.
    """
    img = np.zeros((480, 640), np.uint8)
    img[200:206, 300:306] = 200
    d = fs.Detector().detect(img)
    assert d is not None and abs(d[0] - 302.5) < 1e-3 and abs(d[1] - 202.5) < 1e-3, d
    assert np.isfinite(d[2]) and d[2] > 0, d


def test_detector_median_is_exact():
    """TASK-A12: the column-sort 3x3 median must equal np.median of the nine, edges wrapping.

    The report seeds were run on a 19-exchange network over float32 copies and the median was
    then rewritten for speed on the uint8 frame. The report stands only if every value is the
    same, so ties are forced with 2 and 3 grey levels, and odd sizes test the wrap.
    """
    rng = np.random.default_rng(5)
    for levels, (h, w) in ((2, (37, 53)), (3, (480, 640)), (256, (41, 29))):
        img = rng.integers(0, levels, (h, w)).astype(np.uint8)
        ref = np.median(np.stack([np.roll(np.roll(img, dy, axis=0), dx, axis=1)
                                  for dy in (-1, 0, 1) for dx in (-1, 0, 1)]), axis=0)
        assert np.array_equal(fs._median3(img), ref), (levels, h, w)


def test_decimated_statistics_leave_simulated_sizes_exact():
    """S1 (TASK-A10) must not touch a frame the size of a simulated scenario.

    #39 applied it to every frame above 640x480, and the 800x600 IMP-1 scenario moved from
    25.36 to 32.41 px. Up to four times the sensor, decimation must change nothing.
    """
    rng = np.random.default_rng(11)
    # the line is 4 x 640 x 480 = 1,228,800 px: 1280x768 is 3.2x the sensor, 1600x900 is 4.7x
    for h, w, exact in ((600, 800, True), (720, 960, True), (768, 1280, True),
                        (900, 1600, False), (1080, 1920, False)):
        img = rng.normal(40.0, 9.0, (h, w)).astype(np.float32)
        img[rng.random((h, w)) < 0.02] = 255.0                  # impulses, as in IMP-1
        yy, xx = np.mgrid[0:h, 0:w]
        img += 120.0 * np.exp(-((xx - 0.6 * w) ** 2 + (yy - 0.4 * h) ** 2) / (2 * 2.5 ** 2))
        det = fs.Detector()
        det.STATS_STEP = 4
        decimated = det.detect(img)
        det.STATS_STEP = 1
        full = det.detect(img)
        assert (decimated == full) == exact, (h, w, decimated, full)


def test_probe_reads_rate_and_geometry_from_the_file():
    sc = fs.Scenario("probe check", motion="circular", noise_sigma=6.0)
    frames, _ = _render(sc, n=50)
    with tempfile.TemporaryDirectory() as d:
        # 25 fps, deliberately not the annexure's 30, because assuming 30 is the bug
        path = write_gray_mp4(Path(d) / "probe.mp4", frames, fps=25)
        info = probe(path)
        assert (info["width"], info["height"]) == (fs.W, fs.H), info
        assert abs(info["fps"] - 25.0) < 1e-6, info
        assert info["n_frames"] == 50, info
        assert info["codec"] == "h264", info

        src = VideoFrameSource(path)
        assert abs(src.fps - 25.0) < 1e-6
        # run() must take its time step from the file, not from FPS_NOMINAL
        assert abs(1.0 / src.fps - 0.04) < 1e-9
        src.close()


def test_fractional_frame_rate_survives_the_encoder():
    """29.97 must come back as 29.97, not as 30.

    Broadcast and a good deal of capture hardware run at 30000/1001. Rounding that to 30
    puts every reported time 0.1% out, which nothing would ever flag and which would make
    an acquisition time quietly wrong by the same fraction.
    """
    sc = fs.Scenario("ntsc rate", motion="circular", noise_sigma=6.0)
    frames, _ = _render(sc, n=20)
    with tempfile.TemporaryDirectory() as d:
        path = write_gray_mp4(Path(d) / "ntsc.mp4", frames, fps=30000.0 / 1001.0)
        info = probe(path)
        assert abs(info["fps"] - 30000.0 / 1001.0) < 1e-4, info["fps"]
        assert info["fps"] != 30.0


def test_truth_is_none_on_every_frame():
    """The contract TASK-C8's truth-free export depends on being real."""
    sc = fs.Scenario("truth free", motion="figure8", atmosphere="haze", noise_sigma=10)
    frames, _ = _render(sc, n=40)
    with tempfile.TemporaryDirectory() as d:
        path = write_gray_mp4(Path(d) / "truthfree.mp4", frames)
        with VideoFrameSource(path) as src:
            assert src.steerable is False
            for i in range(40):
                t = i / src.fps
                src.frame(t, 0.0, 0.0)
                assert src.truth(t) is None, f"frame {i} invented a truth"


def test_roundtrip_through_a_real_file_locks_and_tracks():
    """Render, encode, decode, track. The only honest test before ISRO supplies a file.

    The truth used here comes from the generator and is used **only** to score the round
    trip. `VideoFrameSource.truth()` stays None throughout; the tracker never sees it.
    """
    sc = fs.Scenario("roundtrip", motion="circular", noise_sigma=6.0, duration_s=6.0)
    frames, truths = _render(sc)
    with tempfile.TemporaryDirectory() as d:
        path = write_gray_mp4(Path(d) / "roundtrip.mp4", frames)
        with VideoFrameSource(path) as src:
            assert src.n_frames == len(frames), (src.n_frames, len(frames))
            det, trk = fs.Detector(), fs.Tracker(dt=1.0 / src.fps)
            errs, locked = [], 0
            for i in range(src.n_frames):
                img = src.frame(i / src.fps, 0.0, 0.0)
                assert img.shape == (fs.H, fs.W) and img.dtype == np.uint8
                d_ = det.detect(img, predict=trk.pos if trk.locked else None)
                trk.step((d_[0], d_[1]) if d_ else None, d_[2] if d_ else 0.0)
                if trk.locked:
                    locked += 1
                    gt = truths[i]
                    errs.append(math.hypot(trk.pos[0] - gt[0], trk.pos[1] - gt[1]))

    assert locked > 0.9 * len(frames), f"locked on {locked} of {len(frames)}"
    mean = float(np.mean(errs))
    assert mean < 10.0, f"mean error {mean:.3f} px through the file, target 10"
    print(f"        round trip: {locked}/{len(frames)} locked, mean {mean:.3f} px")


def test_rewind_replays_from_the_first_frame():
    """The GUI restarts runs. A second pass must not silently hold the last frame."""
    sc = fs.Scenario("rewind", motion="straight", noise_sigma=6.0)
    frames, _ = _render(sc, n=30)
    with tempfile.TemporaryDirectory() as d:
        path = write_gray_mp4(Path(d) / "rewind.mp4", frames)
        with VideoFrameSource(path) as src:
            first = src.frame(0.0, 0.0, 0.0).copy()
            src.frame(25 / src.fps, 0.0, 0.0)
            again = src.frame(0.0, 0.0, 0.0)
            assert np.array_equal(first, again), "rewound frame differs from the first"
            assert src._rewinds == 1


def test_frames_past_the_end_do_not_raise():
    sc = fs.Scenario("overrun", motion="circular", noise_sigma=6.0)
    frames, _ = _render(sc, n=20)
    with tempfile.TemporaryDirectory() as d:
        path = write_gray_mp4(Path(d) / "overrun.mp4", frames)
        with VideoFrameSource(path) as src:
            last = src.frame((src.n_frames - 1) / src.fps, 0.0, 0.0)
            beyond = src.frame(60.0, 0.0, 0.0)
            assert beyond is not None and beyond.shape == last.shape


def test_fit_reports_the_factor_that_converts_back_to_source_pixels():
    """A file that is not 640x480 must say what was done to it, in both modes."""
    sc = fs.Scenario("oversize", motion="circular", noise_sigma=6.0)
    frames, _ = _render(sc, n=12)
    big = [np.asarray(np.kron(f, np.ones((2, 2), dtype=np.uint8)), dtype=np.uint8)
           for f in frames]                        # 1280x960, twice the sensor
    with tempfile.TemporaryDirectory() as d:
        path = write_gray_mp4(Path(d) / "big.mp4", big)

        with VideoFrameSource(path, scale="native") as src:
            assert src.frame(0.0, 0, 0).shape == (2 * fs.H, 2 * fs.W)
            assert src.px_scale_x == 1.0 and src.px_scale_y == 1.0
            assert "passed through unresampled" in src.resolution_note

        with VideoFrameSource(path, scale="fit") as src:
            assert src.frame(0.0, 0, 0).shape == (fs.H, fs.W)
            assert abs(src.px_scale_x - 2.0) < 1e-9
            assert abs(src.px_scale_y - 2.0) < 1e-9
            assert "resampled" in src.resolution_note


def main():
    if not decoder_available():
        print("no decoder installed; .mp4 tests cannot run")
        print("  pip install av")
        return 1
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"\n{len(tests)} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
