"""User-initiated package checks. No shell, sudo or background polling."""
from dataclasses import dataclass, asdict
import os
from pathlib import Path
import re
import stat
import tempfile

from releases import (GitHubRedirect, WORK, digest, metadata, numbers, receive, require)

PROJECT = "LabDeutschland/Hearth"
REPO = "https://github.com/" + PROJECT + "/releases"
MAX_DEB = 64 * 1024 * 1024


@dataclass(frozen=True)
class Release:
    version: str
    filename: str
    url: str
    size: int
    digest: str


def asset(data, name, maximum):
    item, = (a for a in data["assets"] if a["name"] == name)
    expected = f"{REPO}/download/{data['tag_name']}/{name}"
    require(item["browser_download_url"] == expected and item["state"] == "uploaded")
    require(type(item["size"]) is int and 1 <= item["size"] <= maximum)
    require(re.fullmatch(r"sha256:[a-f0-9]{64}", item.get("digest") or ""))
    return expected, item["size"], item["digest"][7:]


def parse_release(data, installed):
    tag = data["tag_name"]
    require(data["draft"] is False and data["prerelease"] is False and tag.startswith("v"))
    version = tag[1:]
    if numbers(version) <= numbers(installed):
        return None
    filename = f"Hearth-{version}-amd64.deb"
    return Release(version, filename, *asset(data, filename, MAX_DEB))


def fetch_package(data):
    # Runs in the network worker, without access to the user's files.
    info = metadata(PROJECT)
    if data["action"] == "hearth":
        # Only send bounded, relevant fields back for independent validation.
        return {k: info[k] for k in ("tag_name", "draft", "prerelease")} | {
            "assets": [{k: a.get(k) for k in ("name", "state", "size", "browser_download_url", "digest")}
                       for a in info["assets"] if a["name"].endswith(".deb")]}
    require(data["action"] == "package")
    release = parse_release(info, "0.0.0")
    require(release and asdict(release) == data["release"])
    url, size, sha = asset(info, "SHA256SUMS", 4096)
    checks = WORK/"SHA256SUMS"
    receive(url, checks, size, sha)
    require(checks.read_text("ascii").split() == [release.digest, release.filename])
    receive(release.url, WORK/"download.deb", release.size, release.digest)
    return {"ok": True}


def check(installed):
    import sandbox
    return parse_release(sandbox.worker("fetch", {"action": "hearth"}), installed)


def verify_control(path, version):
    import sandbox
    fields = sandbox.worker("package", {}, files={"update.deb": path}, limit=15)
    require(fields.get("Package") == "hearth-wallpaper" and fields.get("Architecture") == "amd64"
            and re.fullmatch(re.escape(version) + r"(?:-[0-9]+)?", fields.get("Version", "")))


def verify_bytes(path, release):
    s = path.lstat()
    require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_uid == os.getuid()
            and s.st_size == release.size and digest(path) == release.digest)


def download(release):
    import sandbox
    numbers(release.version)
    require(release.filename == f"Hearth-{release.version}-amd64.deb")
    require(release.url == f"{REPO}/download/v{release.version}/{release.filename}")
    cache = os.getenv("XDG_CACHE_HOME", "")
    base = Path(cache) if os.path.isabs(cache) else Path.home()/".cache"
    folder = base/"hearth"/"updates"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    s = folder.lstat()
    require(stat.S_ISDIR(s.st_mode) and s.st_uid == os.getuid() and not (s.st_mode & 0o077))
    path = folder/release.filename
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        dest = Path(temp)/"download.deb"
        sandbox.worker("fetch", {"action": "package", "release": asdict(release)},
                       work=Path(temp), limit=150)
        verify_bytes(dest, release)
        verify_control(dest, release.version)
        dest.chmod(0o600)
        os.replace(dest, path)
    return path


# Only display known package names. Never execute commands received from APT,
# a release, a preference or a subprocess. The user approves APT in a terminal.
SYSTEM_PACKAGES = frozenset("""
    ca-certificates bubblewrap libseccomp2 gpgv gpg python3 python3-gi gir1.2-gtk-3.0
    libmpv2 libegl1 libwayland-client0 libwayland-egl1 libc6 libegl-mesa0 libgl1-mesa-dri
    libgtk-3-0t64 libavcodec60 libavformat60 libavutil58 libswscale7 libswresample4
    libpulse0 libpipewire-0.3-0t64 libssl3t64 tar dpkg
""".split())


def system_updates():
    """Query the local APT index without network access or administrative rights."""
    import subprocess
    out = subprocess.run(["/usr/bin/apt", "list", "--upgradable"], stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True,
                         timeout=15, cwd="/", env={"LC_ALL": "C", "PATH": "/usr/bin:/bin"})
    names = {line.partition("/")[0].partition(":")[0] for line in
             out.stdout.decode("utf-8", "replace").splitlines() if "/" in line}
    return sorted(names & SYSTEM_PACKAGES)
