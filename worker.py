"""Internal worker, invoked only inside the restricted filesystem."""
import errno
import json
import os
from pathlib import Path
import resource
import socket
import subprocess
import sys

sys.path.insert(0, "/app")


def verify_profile(profile):
    fields = dict(line.split(":", 1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
    if (os.getpid() > 8 or Path.cwd() != Path("/work") or fields["NoNewPrivs"].strip() != "1"
            or int(fields["Seccomp"]) != 2 or int(fields["CapEff"], 16) != 0
            or os.environ.get("HOME") != "/tmp/home" or Path("/run/user").exists()):
        raise RuntimeError()
    for family in (socket.AF_INET, socket.AF_INET6, socket.AF_UNIX):
        allowed = profile in ("resolve", "fetch") and family != socket.AF_UNIX
        try:
            with socket.socket(family, socket.SOCK_STREAM):
                if not allowed:
                    raise RuntimeError()
        except OSError as err:
            if allowed and err.errno not in (errno.EAFNOSUPPORT, errno.EPROTONOSUPPORT):
                raise
            if not allowed and err.errno != errno.EPERM:
                raise


def work(profile):
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.umask(0o077)
    verify_profile(profile)
    data = json.loads(Path("/run/source").read_bytes())
    if data.get("selftest"):
        if profile == "fetch":
            import ssl
            if not ssl.create_default_context().get_ca_certs():
                raise RuntimeError()
        return {"ok": True}
    if profile == "resolve":
        from streams import resolve
        return resolve(data["link"], data["quality"])
    if profile == "package":
        raw = subprocess.check_output(["/usr/bin/dpkg-deb", "-f", "/input/update.deb",
                                       "Package", "Architecture", "Version"], timeout=8,
                                      stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return dict(line.split(": ", 1) for line in raw.decode().splitlines())
    from releases import perform
    return perform(profile, data)


if __name__ == "__main__":
    try:
        answer = work(sys.argv[1])
    except Exception as exc:
        # Keep diagnostics useful without forwarding URLs, server messages or paths.
        import traceback
        frames = traceback.extract_tb(exc.__traceback__)
        line = next((f.lineno for f in reversed(frames) if f.filename.startswith("/app/")), 0)
        code = getattr(exc, "code", 0)
        answer = {"error": True, "kind": type(exc).__name__, "line": line,
                  "code": code if type(code) is int else 0}
    print(json.dumps(answer))
