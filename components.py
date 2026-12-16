"""Install yt-dlp and Deno as a tested pair, without sudo or pip."""
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import uuid

import releases
from releases import require, numbers, digest
import sandbox

BASE = Path.home()/".local/share/hearth/tools-v2"
TOOLS = tuple(releases.REPOS)
MAX = {"yt-dlp": releases.LIMITS["yt-dlp"], "deno": 256 << 20}


def private_file(path, maximum):
    s = path.lstat()
    require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_uid == os.getuid()
            and not (s.st_mode & 0o022) and 0 < s.st_size <= maximum)
    return path


def private_dir(path):
    s = path.lstat()
    require(stat.S_ISDIR(s.st_mode) and s.st_uid == os.getuid() and not (s.st_mode & 0o077))
    return path


def state():
    try:
        private_dir(BASE)
        pointer = private_file(BASE/"current.json", 2048)
    except FileNotFoundError:
        return None
    data = json.loads(pointer.read_bytes())
    require(re.fullmatch(r"pair-[0-9a-f]{32}", data["dir"]))
    for key in TOOLS:
        require(numbers(data["versions"][key]) >= numbers(releases.FLOOR[key]))
        require(re.fullmatch("[0-9a-f]{64}", data["sha"][key]))
    return data


def versions():
    data = state()
    return data["versions"] if data else {}


def installed():
    try:
        return bool(versions())
    except (ValueError, KeyError, TypeError, OSError):
        return False


def paths():
    data = state()
    require(data)
    folder = private_dir(BASE/data["dir"])
    files = {k: private_file(folder/k, MAX[k]) for k in TOOLS}
    for key, path in files.items():
        require(digest(path) == data["sha"][key])
    return files


def probe():
    found = sandbox.worker("probe", {}, files=paths())
    require(found == versions())
    return found


def update():
    BASE.mkdir(mode=0o700, parents=True, exist_ok=True)
    private_dir(BASE)
    fd = os.open(BASE, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        current = state()
        items = sandbox.worker("fetch", {"action": "catalog", "first_install": current is None}, limit=65)
        desired = {k: releases.validate(k, items[k])["version"] for k in TOOLS}
        if current:
            old = current["versions"]
            require(all(numbers(desired[k]) >= numbers(old[k]) for k in TOOLS))
            if desired == old:
                try:
                    return probe()
                except (ValueError, OSError, sandbox.IsolationError):
                    pass  # Reinstall a damaged pair only after checking both assets.
        with tempfile.TemporaryDirectory(dir=BASE) as root:
            tmp = Path(root)
            src, dst = tmp/"downloads", tmp/"checked"
            src.mkdir(0o700)
            dst.mkdir(0o700)
            sandbox.worker("fetch", {"action": "tools", "items": items}, work=src, limit=240)
            assets = {k: private_file(src/k, limit) for k, limit in releases.LIMITS.items()}
            require(sandbox.worker("verify", {"items": items}, files=assets, work=dst,
                                   limit=75) == {"ok": True})
            require({p.name for p in dst.iterdir()} == set(TOOLS))
            files = {k: private_file(dst/k, MAX[k]) for k in TOOLS}
            hashes = {k: digest(v) for k, v in files.items()}
            require(hashes["yt-dlp"] == items["yt-dlp"]["files"]["yt-dlp"]["sha"])
            require(sandbox.worker("probe", {}, files=files) == desired)
            name = "pair-" + uuid.uuid4().hex
            for key, path in files.items():
                path.chmod(0o500 if key == "deno" else 0o400)
                with path.open("rb") as f:
                    os.fsync(f.fileno())
            with (tmp/"pointer").open("x") as f:
                json.dump({"dir": name, "versions": desired, "sha": hashes}, f)
                f.flush()
                os.fsync(f.fileno())
            dst.rename(BASE/name)
            os.fsync(fd)
            os.replace(tmp/"pointer", BASE/"current.json")
            os.fsync(fd)
            # Retain the previous pair for readers that have just started.
            for path in BASE.glob("pair-*"):
                if (re.fullmatch(r"pair-[0-9a-f]{32}", path.name) and path.name != name
                        and (not current or path.name != current["dir"])):
                    shutil.rmtree(path, ignore_errors=True)
        return desired
    finally:
        os.close(fd)
