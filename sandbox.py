"""Small Bubblewrap profiles for Hearth on Linux x86-64. No unsandboxed fallback."""
import ctypes
import errno
import os
from pathlib import Path
import socket
import stat
import subprocess
import sys
from contextlib import ExitStack

ROOT = Path(__file__).resolve().parent
BWRAP = "/usr/bin/bwrap"
PYTHON = "/usr/bin/python3"
BIN = ROOT if (ROOT / "player").exists() else ROOT / "build"
ENV = {"LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "PATH": "/usr/bin:/bin"}
PROXY = {"http_proxy", "https_proxy", "no_proxy", "all_proxy"}
ONLINE = {"resolve", "stream", "fetch"}
DESKTOP = {"focus", "local", "stream"}
PROFILES = ONLINE | DESKTOP | {"verify", "probe", "test", "package", "media-test"}


class IsolationError(RuntimeError):
    """Only show a generic failure in the UI. Never relay raw child stderr."""


class Comparison(ctypes.Structure):
    _fields_ = [("arg", ctypes.c_uint), ("op", ctypes.c_int),
                ("a", ctypes.c_uint64), ("b", ctypes.c_uint64)]


def filter_fd(stack, profile):
    """Native libseccomp BPF. Permit only the socket families the job needs."""
    sc = ctypes.CDLL("libseccomp.so.2")
    ptr, integer, u32 = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint32
    sc.seccomp_init.argtypes = [u32]
    sc.seccomp_init.restype = ptr
    sc.seccomp_release.argtypes = [ptr]
    sc.seccomp_rule_add_array.argtypes = [ptr, u32, integer, u32, ctypes.POINTER(Comparison)]
    sc.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    sc.seccomp_export_bpf.argtypes = [ptr, integer]
    ctx = sc.seccomp_init(0x7fff0000)  # SCMP_ACT_ALLOW
    if not ctx:
        raise IsolationError()
    stack.callback(sc.seccomp_release, ctx)

    def deny(name, *args, error=errno.EPERM):
        nr = sc.seccomp_syscall_resolve_name(name.encode())
        tests = (Comparison * len(args))(*args)
        if nr < 0 or sc.seccomp_rule_add_array(ctx, 0x50000 | error, nr, len(args), tests):
            raise IsolationError()

    for name in ("bpf keyctl add_key request_key ptrace process_vm_readv process_vm_writev "
                 "userfaultfd pidfd_getfd open_by_handle_at name_to_handle_at unshare setns "
                 "mount umount2 pivot_root fsconfig fsmount fsopen fspick open_tree move_mount "
                 "perf_event_open io_uring_setup io_uring_enter io_uring_register reboot "
                 "init_module finit_module delete_module swapon swapoff kexec_load listen "
                 "accept accept4").split():
        deny(name)
    # Force libc to use clone, then reject namespace creation, not ordinary threads.
    deny("clone3", error=errno.ENOSYS)
    for mask in (0x20000, 0x2000000, 0x4000000, 0x8000000, 0x10000000, 0x20000000, 0x40000000):
        deny("clone", Comparison(0, 7, mask, mask))  # SCMP_CMP_MASKED_EQ
    allowed = set()
    if profile in ONLINE:
        allowed.update((socket.AF_INET, socket.AF_INET6))
    if profile in DESKTOP or profile == "media-test":
        allowed.add(socket.AF_UNIX)
    if not allowed:
        deny("socket")
    else:
        for family in range(max(allowed)+1):
            if family not in allowed:
                deny("socket", Comparison(0, 4, family, 0))  # EQ
        deny("socket", Comparison(0, 6, max(allowed), 0))  # GT
    fd = os.memfd_create("hearth-policy")
    stack.callback(os.close, fd)
    if sc.seccomp_export_bpf(ctx, fd):
        raise IsolationError()
    os.lseek(fd, 0, 0)
    return fd


def minimal_env(network=False):
    env = ENV.copy()
    if network:
        env.update((k, v) for k, v in os.environ.items() if k.lower() in PROXY)
    return env


def _desktop(args, profile, software):
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR", "/run/user/%d" % os.getuid()))
    display = os.environ.get("WAYLAND_DISPLAY")
    if not display or not runtime.is_absolute():
        raise IsolationError()
    def mount_sock(path, dest, required=False):
        try:
            st = path.stat()
        except FileNotFoundError:
            if required:
                raise IsolationError() from None
            return False
        if not stat.S_ISSOCK(st.st_mode) or st.st_uid != os.getuid():
            raise IsolationError()
        args.extend(("--ro-bind", str(path.resolve(strict=True)), dest))
        return True
    args += ["--perms", "0700", "--dir", "/run/hearth",
             "--setenv", "XDG_RUNTIME_DIR", "/run/hearth", "--setenv", "WAYLAND_DISPLAY", "wayland-0"]
    mount_sock(runtime / display, "/run/hearth/wayland-0", True)
    if profile == "focus":
        return
    if mount_sock(runtime / "pulse/native", "/run/hearth/pulse/native"):
        args += ["--setenv", "PULSE_SERVER", "unix:/run/hearth/pulse/native"]
    mount_sock(runtime / "pipewire-0", "/run/hearth/pipewire-0")
    for p in ("/usr/share/egl", "/usr/share/glvnd", "/usr/share/drirc.d", "/usr/share/alsa",
              "/usr/share/pipewire", "/usr/share/spa-0.2", "/usr/share/vulkan",
              "/etc/pulse/client.conf", "/etc/pulse/client.conf.d", "/etc/pipewire",
              "/etc/glvnd", "/etc/egl", "/etc/alsa"):
        args.extend(("--ro-bind-try", p, p))
    if software:
        args += ["--setenv", "LIBGL_ALWAYS_SOFTWARE", "1"]
        mesa = "/usr/share/glvnd/egl_vendor.d/50_mesa.json"
        if Path(mesa).is_file():
            args += ["--setenv", "__EGL_VENDOR_LIBRARY_FILENAMES", mesa]
        return
    for p in ("/sys/dev", "/sys/devices", "/sys/class/drm", "/sys/bus/pci", "/sys/module/nvidia"):
        args.extend(("--ro-bind-try", p, p))
    for pattern in ("dri/renderD[0-9]*", "dri/card[0-9]*", "nvidia[0-9]*",
                    "nvidiactl", "nvidia-uvm", "nvidia-modeset"):
        for node in Path("/dev").glob(pattern):
            if not node.is_symlink() and node.is_char_device():
                args.extend(("--dev-bind", str(node), str(node)))


def launch(profile, command, *, files=None, data=None, work=None, software=False,
           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL):
    if profile not in PROFILES:
        raise IsolationError()
    # Local desktop clients have their own network and abstract socket
    # namespace. Online roles use system routing. Other workers cannot
    # create any sockets.
    network = [] if profile in {"local", "focus", "media-test"} else ["--share-net"]
    args = [BWRAP, "--unshare-all", *network, "--die-with-parent", "--new-session",
            "--cap-drop", "ALL", "--hostname", "hearth", "--proc", "/proc", "--dev", "/dev",
            "--tmpfs", "/tmp", "--dir", "/tmp/home", "--dir", "/home", "--dir", "/run",
            "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
            "--symlink", "usr/bin", "/bin", "--setenv", "HOME", "/tmp/home",
            "--setenv", "DENO_NO_UPDATE_CHECK", "1", "--setenv", "DENO_NO_PROMPT", "1",
            "--setenv", "DENO_NO_PACKAGE_JSON", "1", "--setenv", "DENO_DIR", "/tmp/deno",
            "--setenv", "GNUPGHOME", "/tmp/home", "--setenv", "TMPDIR", "/tmp"]
    for p in ("/usr/lib/x86_64-linux-gnu", "/usr/lib64", "/etc/ld.so.cache"):
        args.extend(("--ro-bind", p, p))
    for p in ("/etc/alternatives", "/usr/lib/locale", "/usr/share/zoneinfo", "/etc/localtime"):
        args.extend(("--ro-bind-try", p, p))
    if profile in ONLINE:
        for p in ("/etc/hosts", "/etc/resolv.conf", "/etc/nsswitch.conf", "/etc/gai.conf"):
            args.extend(("--ro-bind-try", p, p))
    if profile in ONLINE or profile in {"probe", "media-test"}:
        for p in ("/etc/ssl/certs", "/usr/lib/ssl", "/etc/ssl/openssl.cnf",
                  "/usr/share/ca-certificates", "/usr/local/share/ca-certificates"):
            args.extend(("--ro-bind-try", p, p))
    if profile in DESKTOP:
        _desktop(args, profile, software)
    if profile in {"local", "stream", "focus", "media-test"}:
        binary = "focus-monitor" if profile == "focus" else "player"
        args.extend(("--ro-bind", str(BIN/binary), "/app/"+binary))
    else:
        for p in (PYTHON, "/usr/lib/python3", "/usr/lib/python%d.%d" % sys.version_info[:2]):
            args.extend(("--ro-bind", p, p))
        for name in ("worker.py", "streams.py", "releases.py", "updater.py", "bootstrap.json"):
            args.extend(("--ro-bind", str(ROOT/name), "/app/"+name))
    if profile == "verify":
        gpg = "/usr/bin/gpgv" if Path("/usr/bin/gpgv").exists() else "/usr/bin/gpg"
        args.extend(("--ro-bind", gpg, gpg, "--ro-bind", str(ROOT/"yt-dlp.asc"), "/app/yt-dlp.asc"))
    if profile == "package":
        args += ["--ro-bind", "/usr/bin/dpkg-deb", "/usr/bin/dpkg-deb", "--ro-bind", "/usr/bin/tar", "/usr/bin/tar"]
    if work is not None:
        if profile not in ("fetch", "verify"):
            raise IsolationError()
        args.extend(("--bind", str(work), "/work"))
    else:
        args.extend(("--tmpfs", "/work"))
    with ExitStack() as stack:
        policy = filter_fd(stack, profile)
        fds = [policy]
        for name, file in (files or {}).items():
            if not name or Path(name).name != name or name.startswith("."):
                raise IsolationError()
            # Hold the selected regular file across the spawn. Do not pass a
            # local media path to bwrap or accept a directory, FIFO or device.
            source_fd = os.open(file, os.O_PATH | os.O_NOFOLLOW)
            stack.callback(os.close, source_fd)
            if not stat.S_ISREG(os.fstat(source_fd).st_mode):
                raise IsolationError()
            fds.append(source_fd)
            args.extend(("--ro-bind", f"/proc/self/fd/{source_fd}", "/input/"+name))

        def bind_data(dest, data):
            fd = os.memfd_create("hearth-input")
            stack.callback(os.close, fd)
            if os.write(fd, data) != len(data):
                raise IsolationError()
            os.lseek(fd, 0, 0)
            args.extend(("--ro-bind-data", str(fd), dest))
            fds.append(fd)
        # Desktop libraries may need getpwuid(). Supply one synthetic record.
        if profile in DESKTOP or profile == "media-test":
            bind_data("/etc/passwd", f"hearth:x:{os.getuid()}:{os.getgid()}::/tmp/home:/bin/false\n".encode())
            bind_data("/etc/group", f"hearth:x:{os.getgid()}:\n".encode())
        if data is not None:
            bind_data("/run/source", data)
        args.extend(("--chdir", "/work", "--seccomp", str(policy), "--"))
        return subprocess.Popen(args + command, env=minimal_env(profile in ONLINE),
                                stdin=stdin, stdout=stdout, stderr=stderr, cwd="/",
                                pass_fds=fds, umask=0o077)


def run(profile, command, *, limit=45, max_bytes=131072, **options):
    # Bound output as well as time. Workers never write raw URLs to diagnostics.
    import selectors
    import time
    proc = launch(profile, command, **options)
    deadline = time.monotonic() + limit
    buf = bytearray()
    try:
        with selectors.DefaultSelector() as sel:
            sel.register(proc.stdout, selectors.EVENT_READ)
            while sel.select(max(0, deadline - time.monotonic())):
                part = os.read(proc.stdout.fileno(), 32768)
                if not part:
                    break
                buf.extend(part)
                if len(buf) > max_bytes or time.monotonic() > deadline:
                    raise IsolationError()
            else:
                raise IsolationError()
        code = proc.wait(timeout=3)
        if code:
            raise IsolationError(f"{profile} exited with code {code}")
        return bytes(buf)
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()
        proc.stdout.close()


def worker(profile, params, **options):
    import json
    raw = run(profile, [PYTHON, "-I", "-B", "/app/worker.py", profile],
              data=json.dumps(params).encode(), **options)
    reply = json.loads(raw)
    if not isinstance(reply, dict):
        raise IsolationError()
    if reply.get("error"):
        kind = reply.get("kind", "")
        if not isinstance(kind, str) or not kind.isascii() or not kind.isalpha() or len(kind) > 40:
            kind = "Error"
        raise ValueError(f"{profile} {kind} {int(reply.get('code', 0))} at {int(reply.get('line', 0))}")
    return reply


def self_test(debug=False):
    """Exercise namespace, socket policy, TLS trust store, libmpv and the demo offline."""
    from streams import record
    err = None if debug else subprocess.DEVNULL
    for role in ("test", "fetch", "resolve", "verify"):
        if worker(role, {"selftest": True}, stderr=err, limit=10) != {"ok": True}:
            raise IsolationError()
    sample = "https://test.googlevideo.com/videoplayback?"
    for mode, options in (("local", {"files": {"video": ROOT/"alpine.mp4"}}),
                          ("stream", {"data": record({"video": sample+"v", "audio": sample+"a"})})):
        cmd = ["/app/player", mode, "10", "once", "cpu", "--self-test"]
        if run("media-test", cmd, stderr=err, limit=30, **options).strip() != b"OK":
            raise IsolationError()
