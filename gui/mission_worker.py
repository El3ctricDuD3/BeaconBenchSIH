"""TASK-A40: the 3D view's renderer runs in its own process.

A render is 15 to 30 ms of Python and NumPy. On a thread of the window's process it held the GIL
and stalled the Tk loop (64 gaps over 50 ms in 20 s on the 3D tab, against 1 on the camera tab);
in a process of its own it shares nothing with the loop. The window sends plain data (a
MissionViewRenderer.state(), the pan, tilt and truth of a frame) and gets the picture back as bytes;
the Tk thread only builds the PhotoImage.

This module imports no Tk: the child process of a packaged exe starts here and must never open
a second window. Tk belongs to gui/main.py, whose `if __name__ == "__main__"` calls
multiprocessing.freeze_support() first.
"""

import multiprocessing
from multiprocessing.connection import wait

from PIL import Image

from gui.mission_view import MissionViewRenderer


def serve(conn):
    """Body of the render process: answer each request with an image or an error, until told to
    stop or until the window's end of the pipe is gone (a window that died leaves no orphan)."""
    renderer = None
    while True:
        try:
            request = conn.recv()
        except (EOFError, OSError):
            return
        if request is None:
            return
        try:
            state, pan, tilt, truth, deg_per_px, stage = request
            if renderer is None:
                renderer = MissionViewRenderer(state["width"], state["height"])
            renderer.apply_state(state)
            image = renderer.render(pan, tilt, truth, deg_per_px, stage)
            reply = ("image", image.size, image.tobytes())
        except Exception as error:     # shown by the window, which turns the view off
            reply = ("error", f"{type(error).__name__}: {error}")
        try:
            conn.send(reply)
        except OSError:
            return


class RenderJob:
    """One render in flight, with the two calls the window used on its render thread."""

    def __init__(self, worker, result):
        self.worker, self.result = worker, result

    def is_alive(self):
        """True until the answer has been written to `result`; polls without waiting."""
        return self.worker.collect(self, 0)

    def join(self, timeout=None):
        self.worker.collect(self, timeout)


class MissionWorker:
    """The window's end: one render process, started on the first render, one job at a time."""

    def __init__(self):
        self.process = self.conn = self.busy = None

    def submit(self, renderer, pan, tilt, truth, deg_per_px, result, stage=None):
        """Send one render to the process; its answer lands in `result` as "image" or "error"."""
        if self.busy is not None:
            raise RuntimeError("one 3D render at a time")
        self.busy = job = RenderJob(self, result)
        try:
            if self.process is None:
                context = multiprocessing.get_context("spawn")
                self.conn, child = context.Pipe()
                self.process = context.Process(target=serve, args=(child,), daemon=True, name="BeaconBench-3D")
                self.process.start()
                child.close()
            self.conn.send((renderer.state(), pan, tilt, truth, deg_per_px, stage))
        except OSError as error:      # the window shows it and turns the 3D view off
            self._answer(job, ("error", f"the 3D render process could not run ({error})"))
        return job

    def collect(self, job, timeout):
        """Wait up to `timeout` s (None: as long as it takes) for the answer to `job`; True while
        it is still out."""
        if self.busy is not job:
            return False
        ready = wait([self.conn, self.process.sentinel], timeout)
        if self.conn in ready:
            try:
                self._answer(job, self.conn.recv())
            except (EOFError, OSError):
                self._answer(job, ("error", "the 3D render process stopped"))
        elif ready:
            self._answer(job, ("error", "the 3D render process stopped"))
        return self.busy is job

    def _answer(self, job, reply):
        self.busy = None
        if reply[0] == "image":
            job.result["image"] = Image.frombytes("RGB", reply[1], reply[2])
        else:
            job.result["error"] = RuntimeError(reply[1])

    def close(self):
        """Ask the process to stop, and end it if it does not; no process is left behind."""
        process, conn, self.process, self.conn, self.busy = self.process, self.conn, None, None, None
        if process is None:
            return
        try:
            conn.send(None)
        except OSError:
            pass
        conn.close()        # a reply it has not yet sent cannot block it: its send fails and it ends
        process.join(1.0)
        if process.is_alive():
            process.terminate()
            process.join(1.0)
