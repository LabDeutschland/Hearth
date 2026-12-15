"""User-initiated GitHub release checks. No shell, sudo or background polling."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import urllib.request
from urllib.parse import urlsplit

API = "https://api.github.com/repos/LabDeutschland/Hearth/releases/latest"
REPO = "https://github.com/LabDeutschland/Hearth/releases"
MAX_DEB = 64 * 1024 * 1024


@dataclass(frozen=True)
class Release:
    version: str
    filename: str
    url: str
    size: int
    digest: str


def numbers(version):
    if not isinstance(version, str) or not re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,6}){2}", version):
        raise ValueError("Invalid version")
    return tuple(map(int, version.split(".")))


def parse_release(data, installed):
    tag = data["tag_name"]
    if data["draft"] or data["prerelease"] or not tag.startswith("v"):
        raise ValueError("Not a stable release")
    version = tag[1:]
    if numbers(version) <= numbers(installed):
        return None
    filename = f"Hearth-{version}-amd64.deb"
    url = f"{REPO}/download/{tag}/{filename}"
    matches = [a for a in data["assets"] if a["name"] == filename]
    if len(matches) != 1:
        raise ValueError("No matching amd64 package")
    item = matches[0]
    if item["browser_download_url"] != url or item["state"] != "uploaded":
        raise ValueError("Unexpected package URL or state")
    if type(item["size"]) is not int or not 1 <= item["size"] <= MAX_DEB:
        raise ValueError("Invalid package size")
    digest = item.get("digest") or ""
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", digest):
        raise ValueError("Missing or invalid GitHub SHA-256")
    return Release(version, filename, url, item["size"], digest[7:])


class GitHubRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parts = urlsplit(newurl)
        if parts.scheme != "https" or parts.netloc not in {
                "api.github.com", "github.com", "release-assets.githubusercontent.com",
                "objects.githubusercontent.com", "github-releases.githubusercontent.com"}:
            raise ValueError("Unexpected redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def request(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Hearth-Wallpaper-Updater",
                                              "Cache-Control": "no-cache"})
    return urllib.request.build_opener(GitHubRedirect).open(req, timeout=18)


def check(installed):
    with request(API) as response:
        payload = response.read(1024 * 1024 + 1)
    if len(payload) > 1024 * 1024:
        raise ValueError("Release metadata too large")
    return parse_release(json.loads(payload), installed)


def verify_control(path, version):
    output = subprocess.run(["/usr/bin/dpkg-deb", "-f", str(path), "Package", "Architecture", "Version"],
                            capture_output=True, check=True, timeout=10, text=True).stdout
    fields = dict(line.split(": ", 1) for line in output.splitlines())
    if (fields.get("Package") != "hearth-wallpaper" or fields.get("Architecture") != "amd64" or
            not re.fullmatch(re.escape(version) + r"(?:-[0-9]+)?", fields.get("Version", ""))):
        raise ValueError("Unexpected Debian package, version or architecture")


def download(release):
    # A private directory per download prevents concurrent checks sharing a partial file.
    cache = os.getenv("XDG_CACHE_HOME", "")
    base = Path(cache) if os.path.isabs(cache) else Path.home() / ".cache"
    folder = base / "hearth" / "updates"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / release.filename
    sha = hashlib.sha256()
    count = 0
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        dest = Path(temp) / "download.deb"
        with request(release.url) as response, dest.open("xb") as file:
            while True:
                block = response.read(131072)
                if not block:
                    break
                count += len(block)
                if count > release.size:
                    raise ValueError("Download larger than expected")
                sha.update(block)
                file.write(block)
        if count != release.size or sha.hexdigest() != release.digest:
            raise ValueError("SHA-256 or size mismatch")
        verify_control(dest, release.version)
        dest.chmod(0o600)
        os.replace(dest, path)
    return path
