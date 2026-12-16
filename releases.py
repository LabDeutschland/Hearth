"""Fixed release origins and offline validation for the optional YouTube tools."""
import base64
import hashlib
import urllib.error
import json
from pathlib import Path
import re
import shutil
import stat
import subprocess
import urllib.request
from urllib.parse import urlsplit
import zipfile

ARCHIVE = "deno-x86_64-unknown-linux-gnu.zip"
SUM = ARCHIVE + ".sha256sum"
CHECKS = "SHA2-256SUMS"
SIG = CHECKS + ".sig"
REPOS = {"yt-dlp": "yt-dlp/yt-dlp", "deno": "denoland/deno"}
ASSETS = {"yt-dlp": ("yt-dlp", CHECKS, SIG), "deno": (ARCHIVE, SUM)}
LIMITS = {"yt-dlp": 16 << 20, CHECKS: 65536, SIG: 8192, ARCHIVE: 128 << 20, SUM: 1024}
FLOOR = {"yt-dlp": "2026.12.12", "deno": "2.9.9"}
PINS = {"yt-dlp": "64dc23fcd1838b1c085d20b4e60c63add7d8847f93348f58f28dc91ddf9a07cf",
        ARCHIVE: "96d071a7efe3104f3aab665ea4cfd7be8268a9b0e1ecdb4648b0108da91dd909"}
SIGNER = "AC0CBBE6848D6A873464AF4E57CF65933B5A7581"
INPUT, WORK = Path("/input"), Path("/work")
HOSTS = {"api.github.com", "github.com", "release-assets.githubusercontent.com",
         "objects.githubusercontent.com", "github-releases.githubusercontent.com"}


def require(ok):
    if not ok:
        raise ValueError("Invalid release data")


def numbers(version):
    require(isinstance(version, str) and re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,6}){2}", version))
    return tuple(map(int, version.split(".")))


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def trusted_url(url):
    p = urlsplit(url)
    require(p.scheme == "https" and p.netloc in HOSTS and "\\" not in url and not p.fragment)


class GitHubRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        trusted_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def request(url):
    trusted_url(url)
    req = urllib.request.Request(url, headers={"User-Agent": "Hearth-Wallpaper-Updater",
                                               "Cache-Control": "no-cache"})
    return urllib.request.build_opener(GitHubRedirect).open(req, timeout=25)


def metadata(repo):
    with request(f"https://api.github.com/repos/{repo}/releases/latest") as response:
        raw = response.read((2 << 20) + 1)
    require(len(raw) <= 2 << 20)
    return json.loads(raw)


def receive(url, path, size, expected):
    sha = hashlib.sha256()
    remaining = size
    with request(url) as response, path.open("xb") as out:
        while chunk := response.read(131072):
            remaining -= len(chunk)
            require(remaining >= 0)
            sha.update(chunk)
            out.write(chunk)
    require(remaining == 0 and sha.hexdigest() == expected)


def tag(name, version):
    return ("v" if name == "deno" else "") + version


def base(name, version):
    return f"https://github.com/{REPOS[name]}/releases/download/{tag(name, version)}/"


def validate(name, item):
    version = item["version"]
    require(numbers(version) >= numbers(FLOOR[name]))
    require(set(item["files"]) == set(ASSETS[name]))
    for key, info in item["files"].items():
        require(type(info["size"]) is int and 0 < info["size"] <= LIMITS[key])
        require(re.fullmatch("[0-9a-f]{64}", info["sha"]))
        if key in PINS and numbers(version) == numbers(FLOOR[name]):
            require(info["sha"] == PINS[key])
    return item


def catalog(name, release):
    version = release["tag_name"].removeprefix("v")
    require(release["tag_name"] == tag(name, version))
    require(release["draft"] is False and release["prerelease"] is False and release["immutable"] is True)
    files = {}
    for key in ASSETS[name]:
        asset, = (a for a in release["assets"] if a["name"] == key)
        require(asset["state"] == "uploaded" and asset["browser_download_url"] == base(name, version) + key)
        require(asset["digest"].startswith("sha256:"))
        files[key] = {"size": asset["size"], "sha": asset["digest"][7:]}
    return validate(name, {"version": version, "files": files})


def signature():
    # Only the key shipped in the Debian package is trusted. No keyserver.
    armor = Path("/app/yt-dlp.asc").read_text("ascii").splitlines()
    payload = "".join(s for s in armor if s and not s.startswith(("-", "=")))
    ring = Path("/tmp/yt-dlp.gpg")
    ring.write_bytes(base64.b64decode(payload, validate=True))
    args = (["/usr/bin/gpgv"] if Path("/usr/bin/gpgv").exists() else
            ["/usr/bin/gpg", "--no-options", "--batch", "--no-autostart", "--no-default-keyring"])
    args += ["--keyring", str(ring), "--status-fd", "1"]
    if args[0].endswith("gpg"):
        args.append("--verify")
    result = subprocess.check_output(args + [str(INPUT/SIG), str(INPUT/CHECKS)],
                                     stderr=subprocess.DEVNULL, timeout=15, text=True)
    records = [line.split() for line in result.splitlines() if line.startswith("[GNUPG:] VALIDSIG ")]
    require(len(records) == 1 and SIGNER in (records[0][2], records[0][-1]))
    require(not re.search(r"\[GNUPG:\] (?:EXPKEYSIG|REVKEYSIG|BADSIG|EXPSIG|ERRSIG) ", result))


def extract_deno(archive, target):
    # Never extract paths or permissions chosen by the archive.
    with zipfile.ZipFile(archive) as z:
        entry, = z.infolist()
        require(entry.filename == "deno" and not entry.is_dir() and not entry.flag_bits & 1)
        require(stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG))
        require(0 < entry.file_size <= 256 << 20)
        with z.open(entry) as src:
            header = src.read(20)
            require(header.startswith(b"\x7fELF\x02\x01") and header[18:20] == b"\x3e\x00")
            with target.open("xb") as out:
                out.write(header)
                shutil.copyfileobj(src, out, length=131072)
        require(target.stat().st_size == entry.file_size)
    target.chmod(0o500)


def verify(items):
    for name in REPOS:
        for key, info in validate(name, items[name])["files"].items():
            require((INPUT/key).stat().st_size == info["size"] and digest(INPUT/key) == info["sha"])
    signature()
    lines = (INPUT/CHECKS).read_text("ascii").splitlines()
    matches = [line.split()[0] for line in lines if re.fullmatch(r"[a-f0-9]{64}\s+\*?yt-dlp", line)]
    require(matches == [digest(INPUT/"yt-dlp")])
    checksum = (INPUT/SUM).read_text("ascii").strip().split()
    require(len(checksum) == 2 and checksum[1].removeprefix("*") == ARCHIVE)
    require(checksum[0] == digest(INPUT/ARCHIVE))
    extract_deno(INPUT/ARCHIVE, WORK/"deno")
    with (INPUT/"yt-dlp").open("rb") as src, (WORK/"yt-dlp").open("xb") as out:
        shutil.copyfileobj(src, out)
    return {"ok": True}


def probe():
    def first(cmd):
        return subprocess.check_output(cmd, timeout=12, stdin=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL, text=True).splitlines()[0]
    yt = first(["/usr/bin/python3", "-I", "-B", "/input/yt-dlp", "--ignore-config",
                "--no-plugin-dirs", "--no-update", "--version"])
    deno = first(["/input/deno", "--version"]).split()
    require(deno[0] == "deno")
    numbers(yt)
    numbers(deno[1])
    return {"yt-dlp": yt, "deno": deno[1]}


def perform(profile, data):
    if profile == "probe":
        return probe()
    if profile == "verify":
        return verify(data["items"])
    require(profile == "fetch")
    if data["action"] == "catalog":
        try:
            return {name: catalog(name, metadata(repo)) for name, repo in REPOS.items()}
        except urllib.error.HTTPError as error:
            if not data.get("first_install") or error.code not in (403, 429):
                raise
            # A shared IP can exhaust GitHub's anonymous API quota. Only on
            # first install, use the exact asset set reviewed for this DEB.
            return json.loads(Path("/app/bootstrap.json").read_bytes())
    if data["action"] == "tools":
        for name in REPOS:
            item = validate(name, data["items"][name])
            for key, info in item["files"].items():
                receive(base(name, item["version"]) + key, WORK/key, info["size"], info["sha"])
        return {"ok": True}
    from updater import fetch_package
    return fetch_package(data)
