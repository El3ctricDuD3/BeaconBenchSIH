"""
Video ingest for Benchmark Performance-2, which is 30% of the marks.

    "Each team will be given a few video files (.mp4) @30 fps, covering a complete
     screen with noise and moving beacon spot. The software needs to bypass its PTZ
     camera and take this video as an input to the coarse pointing system."
                                                      -- PS 26169 annexure, BP-2

`ArrayFrameSource` in `fsoc_spike.py` proved the interface by handing the tracker
frames we had generated ourselves. It cannot open a file. This module can.

WHY THE DEPENDENCY IS HERE AND NOT IN fsoc_spike.py
---------------------------------------------------
The tracking path stays NumPy and Pillow. `import av` happens inside a function in
this file and nowhere else, so:

  * importing this module never fails, even with no decoder installed;
  * a missing decoder produces one readable sentence, not a traceback;
  * the simulated path, which is 11 of our 12 published runs, is untouched by it.

DECODER CHOICE: PyAV, and why
------------------------------
The finale is offline at a nodal centre. A decoder that shells out to a system
ffmpeg is therefore not safe: ffmpeg is on our development machines' PATH and will
not be on a judge's. Both candidates ship their own build, so both clear that bar:

    PyAV 18.1.0          69.9 MB   in-process, links ffmpeg 7.x as shared libraries
    imageio-ffmpeg 0.6.0 87.7 MB   spawns a bundled ffmpeg-win-x86_64-v7.1.exe

Measured on this machine, 2026-09-21, Windows x86_64, Python 3.13.5.

PyAV wins on two counts. It is 17.8 MB smaller, which matters because TASK-B5 part 2
has to fold it into a one-file executable that is 30.75 MB today. And it decodes in
process: no child process to locate after PyInstaller has unpacked itself into a
temporary directory, no console window flashing up in the middle of a live
demonstration, no pipe to deadlock on. `pyinstaller-hooks-contrib`, which
`packaging/requirements.txt` already pins at 2026.7, carries a hook for `av`.

It also encodes, so `write_gray_mp4()` below can build the round-trip test file
without a second dependency.

WHAT THIS COSTS US
------------------
The claim "NumPy and Pillow only" does not survive a video decoder and has been
corrected in README.md, CLAUDE.md, AGENTS.md, CONTRIBUTING.md and verify.py's
allowlist rather than quietly widened. What survives is the part that carried the
argument: no GPU, no cloud, no internet, no external dataset, no downloaded model.
"""

import math
from fractions import Fraction

import numpy as np

from .fsoc_spike import DEG_PER_PX, FOV_X_DEG, FPS_NOMINAL, FrameSource, H, W

#: Recorded so `verify.py`, the report and the packaging task all name the same thing.
DECODER_PACKAGE = "av"
DECODER_INSTALL_HINT = "pip install av"

_MISSING = (
    "No video decoder is installed, so .mp4 input is unavailable.\n"
    "  Install it with:  {hint}\n"
    "Everything else, including all eleven simulated scenarios, runs without it."
)


class VideoDecoderUnavailable(RuntimeError):
    """Raised when .mp4 input is asked for and the decoder is not installed."""


class VideoReadError(RuntimeError):
    """Raised when the file exists but is not a video we can read."""


_av = None


def _decoder():
    """Import the decoder on first use. Never at module import time.

    Keeping this inside a function is the whole isolation mechanism: `core.video_io`
    can be imported, inspected and unit-tested on a machine with no decoder, and only
    an actual attempt to open a file fails, with a sentence instead of a stack trace.
    """
    global _av
    if _av is None:
        try:
            import av
        except ImportError as exc:            # pragma: no cover - environment dependent
            raise VideoDecoderUnavailable(
                _MISSING.format(hint=DECODER_INSTALL_HINT)
            ) from exc
        _av = av
    return _av


def decoder_available():
    """True when .mp4 input will work. For a GUI that wants to grey out a menu item."""
    try:
        _decoder()
        return True
    except VideoDecoderUnavailable:
        return False


def decoder_version():
    """One line naming the decoder and the ffmpeg it links, for evidence and reports.

    Exists so that nothing except this module ever has to `import av`. The self-check in
    `core/test_video_io.py` asserts exactly that, against the syntax tree.
    """
    av = _decoder()
    lav = av.library_versions.get("libavcodec")
    lav = ".".join(str(x) for x in lav) if lav else "unknown"
    return f"PyAV {av.__version__}, libavcodec {lav}"


def probe(path):
    """Read a video's declared geometry and timing without decoding all of it.

    Returns a dict. `fps` and `n_frames` are read from the file, never assumed: the
    annexure says 30 fps, but assuming it is how a 25 fps file produces timings that
    are silently 20% wrong, and acquisition time is reported in seconds.
    """
    av = _decoder()
    try:
        container = av.open(str(path))
    except Exception as exc:                  # av raises its own error hierarchy
        raise VideoReadError(f"cannot open {path}: {exc}") from exc
    try:
        if not container.streams.video:
            raise VideoReadError(f"{path} contains no video stream")
        st = container.streams.video[0]

        rate = st.average_rate or st.guessed_rate or st.base_rate
        if rate is None or float(rate) <= 0:
            raise VideoReadError(f"{path} declares no usable frame rate")
        fps = float(rate)

        n_frames = int(st.frames or 0)
        frames_from = "container index"
        if n_frames <= 0 and st.duration is not None and st.time_base:
            n_frames = int(round(float(st.duration * st.time_base) * fps))
            frames_from = "duration x frame rate"
        if n_frames <= 0 and container.duration:
            n_frames = int(round(container.duration / 1e6 * fps))
            frames_from = "container duration x frame rate"
        if n_frames <= 0:
            n_frames = sum(1 for _ in container.decode(st))
            frames_from = "counted by decoding"

        return {
            "path": str(path),
            "width": int(st.codec_context.width),
            "height": int(st.codec_context.height),
            "fps": fps,
            "n_frames": n_frames,
            "n_frames_from": frames_from,
            "codec": st.codec_context.name,
            "pix_fmt": st.codec_context.pix_fmt,
            "duration_s": n_frames / fps if fps else None,
        }
    finally:
        container.close()


def iter_gray_frames(path):
    """Yield every frame as a 2-D uint8 monochrome array.

    CONVERSION, stated because the annexure specifies a monochrome focal plane array
    and a supplied file may well be colour: frames are reformatted to ffmpeg's `gray`
    pixel format, which is ITU-R BT.601 luma,

        Y = 0.299 R + 0.587 G + 0.114 B

    For the ordinary case of an H.264 file in yuv420p nothing is invented and nothing
    is resampled, but the result is not the stored luma plane byte for byte: ffmpeg's
    `gray` is full range, so the plane's limited-range luma is stretched. Measured on
    2026-09-28 with PyAV 18.1.0 and libavcodec 62.28.102 (TASK-A18): 16 comes back as 0,
    179 as 190 and 235 as 255, and 80 of 80 frames differ from the plane. Chroma is
    discarded, which is correct here: a beacon is a bright spot, and its colour carries
    no pointing information.

    One consequence worth knowing when reading the numbers: H.264 normally stores
    limited-range luma, 16 to 235, and the stretch to 0 to 255 is an affine map. The
    detector thresholds on a median-plus-MAD estimate and centroids over a
    background-subtracted patch, both of which are invariant to an affine map, so it
    moves the SNR figure and not the centroid.
    """
    av = _decoder()
    container = av.open(str(path))
    try:
        if not container.streams.video:
            raise VideoReadError(f"{path} contains no video stream")
        st = container.streams.video[0]
        st.thread_type = "AUTO"
        for frame in container.decode(st):
            yield frame.to_ndarray(format="gray")
    finally:
        container.close()


def write_gray_mp4(path, frames, fps=FPS_NOMINAL, crf=18):
    """Encode monochrome frames to H.264 in an .mp4. Support for the round-trip test.

    This exists so the reader can be tested against a real file before ISRO supplies
    one. It is not on the tracking path.

    `crf` is the x264 quality setting, lower being better: 18 is visually lossless by
    convention but is emphatically not numerically lossless, which is the entire point
    of the round-trip measurement.
    """
    av = _decoder()
    frames = list(frames)
    if not frames:
        raise ValueError("no frames to write")
    h, w = frames[0].shape[:2]
    if w % 2 or h % 2:
        raise ValueError(f"H.264 needs even dimensions, got {w}x{h}")

    # Exact rational rate, not int(round(fps)). Broadcast material is 30000/1001, and
    # rounding it to 30 would make probe() report timing that disagrees with what was
    # asked for here, which is precisely the class of silent 0.1% error this task exists
    # to stop.
    rate = Fraction(fps).limit_denominator(1000000)

    container = av.open(str(path), mode="w")
    try:
        stream = container.add_stream("libx264", rate=rate)
        stream.width, stream.height = w, h
        stream.pix_fmt = "yuv420p"
        stream.options = {"crf": str(crf)}
        for arr in frames:
            arr = np.ascontiguousarray(np.asarray(arr, dtype=np.uint8))
            vf = av.VideoFrame.from_ndarray(arr, format="gray")
            for packet in stream.encode(vf):
                container.mux(packet)
        for packet in stream.encode():
            container.mux(packet)
    finally:
        container.close()
    return str(path)


class VideoFrameSource(FrameSource):
    """A FrameSource backed by an .mp4 on disk. The BP-2 path.

    The tracker is never told which source it is reading from, which is the property
    the swappable interface existed to give us, and this is the class that finally
    cashes it in against a real file.
    """

    #: A recording cannot be steered. The pointing loop stays open on this path, for
    #: the reason documented on FrameSource: closing a loop around a fixed viewpoint
    #: drives the controller into permanent saturation and scores nothing meaningful.
    steerable = False

    def __init__(self, path, scale="native"):
        if scale not in ("native", "fit"):
            raise ValueError("scale must be 'native' or 'fit'")
        self.info = probe(path)
        self.path = self.info["path"]
        self.fps = self.info["fps"]
        self.n_frames = self.info["n_frames"]
        self.source_width = self.info["width"]
        self.source_height = self.info["height"]
        self.scale = scale

        # Resolution policy, stated rather than guessed. The annexure's default sensor
        # is 640x480 over 4 deg x 3 deg; a supplied file need not match it.
        if (self.source_width, self.source_height) == (W, H):
            self.scale = "native"
            self.resolution_note = f"{W}x{H}, matches the sensor geometry"
        elif self.scale == "native":
            self.resolution_note = (
                f"{self.source_width}x{self.source_height}, not the {W}x{H} sensor "
                f"geometry. Frames are passed through unresampled and every pixel "
                f"figure below is in this file's own pixels. Angular scale for this "
                f"file is {FOV_X_DEG / self.source_width:.6f} deg/px against "
                f"{DEG_PER_PX:.6f} deg/px at {W}x{H}."
            )
        else:
            self.resolution_note = (
                f"{self.source_width}x{self.source_height}, resampled to {W}x{H}. "
                f"Multiply any pixel figure by {self.source_width / W:.4f} in x and "
                f"{self.source_height / H:.4f} in y to express it in this file's own "
                f"pixels. An affine resample maps a centre of gravity to the centre of "
                f"gravity of the image, so this rescales the measurement without "
                f"biasing it."
            )

        #: x and y factors converting a pixel figure measured on a delivered frame back
        #: into the source file's pixels. Both 1.0 unless the frame was resampled.
        self.px_scale_x = self.source_width / W if self.scale == "fit" else 1.0
        self.px_scale_y = self.source_height / H if self.scale == "fit" else 1.0

        self._iter = None
        self._i = -1
        self._cur = None
        self._rewinds = 0
        self._open()

    # -- FrameSource interface ------------------------------------------------

    def frame(self, t, pan, tilt):
        """The frame at time t. pan and tilt are accepted and ignored: see steerable."""
        want = int(round(t * self.fps))
        want = max(0, min(want, self.n_frames - 1))
        if want < self._i:
            # A caller has restarted the run. Reopening is the only seek this needs,
            # and it keeps decoding strictly sequential, which is what makes a long
            # file cheap: one frame is held, never the whole video.
            self._rewinds += 1
            self._open()
        while self._i < want:
            self._advance()
        return self._cur

    def truth(self, t):
        """Always None. A supplied video contains no ground truth.

        Not zeros, not the last simulated position, not an interpolation. Downstream
        code has to be able to tell "no truth exists" from "the error was zero", and
        the per-frame log in `reporting/` omits the error column entirely on this path
        rather than filling it with a number nobody measured.
        """
        return None

    # -- internals ------------------------------------------------------------

    def _open(self):
        self.close()
        self._iter = iter_gray_frames(self.path)
        self._i = -1
        self._cur = None
        self._advance()

    def _advance(self):
        try:
            arr = next(self._iter)
        except StopIteration:
            if self._cur is None:
                raise VideoReadError(f"{self.path} decoded zero frames")
            # The container index and the decodable frames can disagree by a frame or
            # two. Holding the last frame is better than raising in the last 30 ms of
            # an evaluator's run.
            self._i += 1
            return
        if self.scale == "fit" and arr.shape[:2] != (H, W):
            from PIL import Image
            arr = np.asarray(
                Image.fromarray(arr).resize((W, H), Image.BILINEAR), dtype=np.uint8
            )
        self._cur = arr
        self._i += 1

    def close(self):
        if self._iter is not None:
            self._iter.close()
            self._iter = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False

    def describe(self):
        """One block an evaluator can read, and the report can quote."""
        i = self.info
        return (
            f"video       {i['path']}\n"
            f"codec       {i['codec']}, {i['pix_fmt']}, converted to BT.601 luma\n"
            f"geometry    {self.resolution_note}\n"
            f"frame rate  {i['fps']:.4f} fps, read from the file\n"
            f"frames      {i['n_frames']} ({i['n_frames_from']}), "
            f"{i['duration_s']:.2f} s\n"
            f"truth       none. This is a recording; error cannot be computed here.\n"
            f"steering    disabled. A recording has a fixed viewpoint."
        )


def rms(values):
    """Root mean square, which BP-2 names and a mean does not give you."""
    a = np.asarray([v for v in values if v is not None and not math.isnan(v)],
                   dtype=float)
    if a.size == 0:
        return float("nan")
    return float(np.sqrt(np.mean(a * a)))
