"""Non-blocking window focus observer for COSMIC and wlr foreign toplevel."""
import subprocess
import threading
from gi.repository import GLib

PAUSE, PLAY, HOLD, MUTE = 101, 102, 103, 104


def mode(manual, other, video, audio):
    if manual or (other and video and audio):
        return PAUSE
    if other and video:
        return HOLD
    if other and audio:
        return MUTE
    return PLAY


class Observer:
    def __init__(self, path, changed):
        self.path = path
        self.changed = changed
        self.process = None
        self.timeout = None
        self.failed = False

    def start(self):
        if self.process is not None:
            return
        self.failed = False
        try:
            proc = subprocess.Popen([str(self.path)], stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except OSError:
            self.failed = True
            self.changed(False, True)
            return
        self.process = proc
        threading.Thread(target=self.read, args=(proc,), daemon=True).start()

    def read(self, proc):
        with proc.stdout as pipe:
            for line in pipe:
                if line in (b"0\n", b"1\n"):
                    GLib.idle_add(self.event, proc, line == b"1\n")
        proc.wait()
        GLib.idle_add(self.event, proc, None)

    def event(self, proc, active):
        if self.process is not proc:
            return
        self.cancel_timer()
        if active is None:
            self.process = None
            self.failed = True
            self.changed(False, True)
            return
        # Avoid brief resume/mute pulses between two applications.
        self.timeout = GLib.timeout_add(140, self.deliver, proc, active)

    def deliver(self, proc, active):
        self.timeout = None
        if self.process is proc:
            self.changed(active, False)
        return False

    def cancel_timer(self):
        if self.timeout is not None:
            GLib.source_remove(self.timeout)
            self.timeout = None

    def stop(self):
        self.cancel_timer()
        proc, self.process = self.process, None
        self.failed = False
        if proc is not None:
            try:
                proc.terminate()
            except ProcessLookupError:
                pass
