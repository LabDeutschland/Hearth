"""Run from ci-wayland.sh with an ephemeral compositor and virtual audio sink."""
import os
import selectors
import signal
import subprocess
import time
import playback
import sandbox


def wait_for(pipe, options):
    with selectors.DefaultSelector() as sel:
        sel.register(pipe, selectors.EVENT_READ)
        deadline = time.monotonic() + 30
        while sel.select(max(0, deadline - time.monotonic())):
            line = pipe.readline(4096)
            if not line:
                break
            if line.strip() in options:
                return
            # This job uses only the bundled offline demo in an isolated CI account.
            print(line.decode(errors="replace").strip())
    raise RuntimeError("Missing signal from Wayland client")


focus = sandbox.launch("focus", ["/app/focus-monitor"], stderr=None)
try:
    wait_for(focus.stdout, (b"0", b"1"))
finally:
    focus.terminate()
    focus.wait(timeout=5)

for software in (True, False):
    p = playback.start(str(sandbox.ROOT/"alpine.mp4"), 30, True, "1080", software)
    try:
        try:
            wait_for(p.stdout, (b"HEARTH_READY",))
        except RuntimeError:
            print("Player status", p.poll(), flush=True)
            raise
        sinks = subprocess.check_output(["pactl", "list", "short", "sink-inputs"])
        if not sinks.strip():
            raise RuntimeError("No audio stream on the test sink")
        for mode in (101, 102, 103, 104, 60, 102):
            p.stdin.write(bytes([mode]))
            p.stdin.flush()
            time.sleep(.15)
        assert p.poll() is None
        p.stdin.close()
        assert p.wait(timeout=8) == 0
        print("Wayland layer, focus observer, demo, audio stream and player controls OK")
    finally:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGTERM)
            p.wait(timeout=5)
