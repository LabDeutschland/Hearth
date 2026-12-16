"""Controller-to-player bridge. Only validated settings cross into the player."""
import json
import os
from pathlib import Path
import resource
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

import components
import sandbox
import streams


def start(value, volume, loop, quality, software):
    params = json.dumps([value, volume, loop, quality, software]).encode()
    fd = os.memfd_create("hearth-request")
    try:
        if len(params) > 32768 or os.write(fd, params) != len(params):
            raise OSError("Invalid playback settings")
        os.lseek(fd, 0, 0)
        env = sandbox.minimal_env(value.startswith("https:"))
        for k in ("HOME", "XDG_RUNTIME_DIR", "WAYLAND_DISPLAY"):
            if k in os.environ:
                env[k] = os.environ[k]
        return subprocess.Popen([sandbox.PYTHON, "-I", "-B", str(ROOT/"playback.py"), str(fd)],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, start_new_session=True,
                                pass_fds=(fd,), env=env, umask=0o077)
    finally:
        os.close(fd)


def play(value, volume, loop, quality, software):
    if (type(volume) is not int or not 0 <= volume <= 100 or
            type(loop) is not bool or type(software) is not bool or quality not in streams.HEIGHTS):
        return 72
    if streams.VIDEO.fullmatch(value):
        role = "stream"
        try:
            files = components.paths()
        except Exception:
            return 73
        try:
            reply = sandbox.worker("resolve", {"link": value, "quality": quality}, files=files,
                                   limit=95, max_bytes=80000)
            opts = {"data": streams.record(reply)}
        except sandbox.IsolationError:
            return 71
        except Exception:
            return 72
    else:
        role = "local"
        file = Path(value)
        if not file.is_absolute() or file.suffix.lower() not in (".mp4", ".mkv", ".webm", ".mov", ".m4v"):
            return 72
        media = file.resolve(strict=True)
        if not media.is_file():
            return 72
        opts = {"files": {"video": media}}
    cmd = ["/app/player", role, str(volume), "loop" if loop else "once", "cpu" if software else "gpu"]
    p = sandbox.launch(role, cmd, software=software, stdin=None, stdout=None, stderr=None, **opts)
    result = p.wait()
    return result if 0 <= result <= 255 else 70


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    try:
        with os.fdopen(int(sys.argv[1]), "rb") as request:
            settings = json.loads(request.read(32769))
        code = play(*settings)
    except Exception:
        code = 71
    sys.exit(code)
