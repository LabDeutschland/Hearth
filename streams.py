"""YouTube resolver. No playback of remote playlists through mpv's ytdl hook."""
import json
import re
import subprocess
from urllib.parse import urlsplit

VIDEO = re.compile(r"https://www\.youtube\.com/watch\?v=[A-Za-z0-9_-]{11}")
HEIGHTS = ("720", "1080", "1440", "2160")


def stream_url(value):
    if (not isinstance(value, str) or not re.fullmatch(r"[!-~]{1,32768}", value)
            or "\\" in value or "#" in value):
        raise ValueError("Malformed media URL")
    url = urlsplit(value)
    if (url.scheme != "https" or not re.fullmatch(r"(?:[a-z0-9-]+\.)+googlevideo\.com(?::443)?", url.netloc)
            or not url.path.startswith(("/videoplayback", "/api/manifest/"))):
        raise ValueError("Unexpected media origin")
    return value


def record(reply):
    # Validate again outside the resolver before crossing into the player.
    video = stream_url(reply["video"])
    audio = stream_url(reply["audio"]) if reply.get("audio") else ""
    agent = reply.get("agent") or ""
    if not isinstance(agent, str) or not re.fullmatch(r"[ -~]{0,512}", agent):
        raise ValueError("Unexpected user agent")
    return (video+"\n"+audio+"\n"+agent+"\n").encode("ascii")


def select(info):
    if info.get("_type", "video") != "video" or info.get("entries"):
        raise ValueError("Not a single video")
    parts = info.get("requested_formats") or [info]
    if len(parts) not in (1, 2):
        raise ValueError("Unexpected stream count")
    video = next(f for f in parts if f.get("vcodec") != "none")
    other = next((f for f in parts if f is not video), None)
    if other and other.get("acodec") == "none":
        raise ValueError("Missing audio")
    headers = video.get("http_headers") or info.get("http_headers") or {}
    return {"video": stream_url(video["url"]),
            "audio": stream_url(other["url"]) if other else "",
            "agent": headers.get("User-Agent", "")}


def resolve(link, quality):
    if not VIDEO.fullmatch(link) or quality not in HEIGHTS:
        raise ValueError("Invalid source")
    # Prefer regular HTTPS video + audio. Also handle muxed HLS/live streams.
    fmt = (f"bv[height<={quality}][protocol=https]+ba[protocol=https]/"
           f"b[height<={quality}]/bv[height<={quality}]+ba/b")
    args = ["/usr/bin/python3", "-I", "-B", "/input/yt-dlp", "--ignore-config",
            "--no-plugin-dirs", "--no-cache-dir", "--no-remote-components", "--no-update",
            "--no-js-runtimes", "--js-runtimes", "deno:/input/deno", "--no-playlist",
            "--socket-timeout", "14", "--retries", "2", "--extractor-retries", "2",
            "--compat-options", "no-certifi", "--no-warnings", "--skip-download",
            "--format", fmt, "--dump-single-json", "--batch-file", "-"]
    p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL)
    try:
        with p.stdin:
            p.stdin.write((link+"\n").encode())
        raw = p.stdout.read(24*1024*1024+1)
        if len(raw) > 24*1024*1024 or p.wait(timeout=5):
            raise ValueError("Resolver failed")
        return select(json.loads(raw))
    finally:
        if p.poll() is None:
            p.kill()
        p.wait()
        p.stdout.close()
