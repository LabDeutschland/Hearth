"""Offline regression tests. No network, root, compositor or personal data needed."""
import copy
import hashlib
from io import BytesIO
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import components as c
import hearth
import playback
import releases as r
import sandbox
import streams as s
import updater

LINK = "https://www.youtube.com/watch?v=0123456789A"
URL = "https://r1.example.googlevideo.com/videoplayback?sig=example"


class SourceTests(unittest.TestCase):
    def test_strict_origins(self):
        for bad in (LINK.replace("www.", "guest@www."), LINK.replace("com/", "com:8000/"),
                    LINK.replace("watch", "wa\ntch"), LINK.replace("https:", "http:")):
            with self.assertRaises(ValueError):
                hearth.source(bad)
        self.assertEqual(hearth.source(LINK + "&list=private&si=test"), LINK)

    def test_streams(self):
        msg = s.select({"requested_formats": [{"url": URL, "vcodec": "vp9", "acodec": "none"},
                                             {"url": URL+"2", "vcodec": "none", "acodec": "opus"}]})
        self.assertEqual(s.record(msg), (URL+"\n"+URL+"2\n\n").encode())
        for bad in ("http://r1.googlevideo.com/videoplayback", URL+"\nfile:///test",
                    URL.replace(".com/", ".com.example/"), URL.replace("r1.", "r1@r1."),
                    "https://127.0.0.1/videoplayback", URL.replace("videoplayback", "other")):
            with self.assertRaises(ValueError):
                s.record({"video": URL, "audio": bad})
        with self.assertRaises(ValueError):
            s.record({"video": URL, "agent": "name\r\nvalue"})
        with self.assertRaises(ValueError):
            s.select({"_type": "playlist", "entries": [{"url": URL}]})

    def test_sources_not_in_argv(self):
        with patch("playback.subprocess.Popen") as popen:
            playback.start(LINK, 35, True, "1080", True)
            self.assertNotIn(LINK, str(popen.call_args.args[0]))
            self.assertNotIn("LD_PRELOAD", popen.call_args.kwargs["env"])
        with patch("sandbox.launch") as launch:
            launch.return_value.wait.return_value = 0
            self.assertEqual(playback.play(str(hearth.DEMO), 40, True, "720", True), 0)
            self.assertEqual(launch.call_args.args[0], "local")
            self.assertEqual(launch.call_args.kwargs["files"], {"video": hearth.DEMO})
            self.assertNotIn("alpine.mp4", str(launch.call_args.args))

    def test_fail_closed(self):
        with patch("components.paths", return_value={}), patch("sandbox.worker",
                side_effect=sandbox.IsolationError()), patch("sandbox.launch") as player:
            self.assertEqual(playback.play(LINK, 25, True, "720", False), 71)
            self.assertEqual(playback.play(LINK, "60 extra", True, "720", False), 72)
            self.assertEqual(playback.play(LINK, 10, True, "--help", False), 72)
            player.assert_not_called()


class SandboxTests(unittest.TestCase):
    def test_offline_profile(self):
        with tempfile.TemporaryDirectory() as d:
            secret = Path(d)/"secret"
            secret.write_bytes(b"fixture")
            script = ("import os; from pathlib import Path; "
                      f"assert not Path({str(secret)!r}).exists(); "
                      "assert not Path('/run/user').exists(); "
                      "assert not Path('/usr/bin/bash').exists(); "
                      "assert 'GITHUB_TOKEN' not in os.environ; print('ok')")
            with patch.dict(os.environ, GITHUB_TOKEN="redacted"):
                self.assertEqual(sandbox.run("test", [sandbox.PYTHON, "-I", "-B", "-c", script]), b"ok\n")
        self.assertEqual(sandbox.worker("test", {"selftest": True}), {"ok": True})

    def test_read_only_media_descriptor(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d)/"private-name.mp4"
            src.write_bytes(b"demo")
            cmd = [sandbox.PYTHON, "-I", "-B", "-c",
                   "import os; assert os.statvfs('/input/video').f_flag & os.ST_RDONLY; "
                   "print(open('/input/video').read())"]
            self.assertEqual(sandbox.run("test", cmd, files={"video": src}), b"demo\n")
            link = Path(d)/"link"
            link.symlink_to(src)
            for invalid in (link, Path(d), Path("/dev/null")):
                with self.assertRaises(sandbox.IsolationError):
                    sandbox.launch("test", cmd, files={"video": invalid})

    def test_bound_and_mount_rules(self):
        for extra in ({"work": Path("/tmp")}, {"files": {"../video": hearth.DEMO}}):
            with self.assertRaises(sandbox.IsolationError):
                sandbox.launch("test", [], **extra)
        with self.assertRaises(sandbox.IsolationError):
            sandbox.run("test", [sandbox.PYTHON, "-I", "-c", "print('x'*256)"], max_bytes=100)

    def test_missing_policy_does_not_launch(self):
        with patch("sandbox.filter_fd", side_effect=sandbox.IsolationError()), \
                patch("sandbox.subprocess.Popen") as spawn:
            with self.assertRaises(sandbox.IsolationError):
                sandbox.launch("probe", ["test"])
            spawn.assert_not_called()


def release(name, version):
    return {"immutable": True, "prerelease": False, "draft": False,
            "tag_name": r.tag(name, version),
            "assets": [{"name": k, "size": 1, "digest": "sha256:"+hashlib.sha256(b"a").hexdigest(),
                        "state": "uploaded", "browser_download_url": r.base(name, version)+k}
                       for k in r.ASSETS[name]]}


class ReleaseTests(unittest.TestCase):
    def test_pins_origins_and_bounds(self):
        meta = release("deno", "2.9.10")
        self.assertEqual(r.catalog("deno", meta)["version"], "2.9.10")
        for changed in (meta | {"immutable": False}, meta | {"draft": True},
                        meta | {"prerelease": True}, release("deno", "2.9.8"),
                        release("deno", "2.9.9"), release("deno", "2.9.11-rc1")):
            with self.assertRaises(ValueError):
                r.catalog("deno", changed)
        for change in ({"size": 0}, {"size": 1 << 30}, {"browser_download_url": "https://example.org"},
                       {"digest": "sha1:123"}):
            changed = copy.deepcopy(meta)
            changed["assets"][0].update(change)
            with self.assertRaises(ValueError):
                r.catalog("deno", changed)

    def test_archive_rejects_non_binary_paths_and_links(self):
        with tempfile.TemporaryDirectory() as d:
            for name, mode in (("../deno", stat.S_IFREG), ("deno", stat.S_IFLNK),
                               ("deno", stat.S_IFREG), ("/deno", stat.S_IFREG)):
                buf = BytesIO()
                entry = zipfile.ZipInfo(name)
                entry.external_attr = (mode | 0o700) << 16
                with zipfile.ZipFile(buf, "w") as archive:
                    archive.writestr(entry, b"not a binary")
                dest = Path(d)/"deno"
                with self.assertRaises(ValueError):
                    r.extract_deno(buf, dest)
                self.assertFalse(dest.exists())

    def test_reject_bad_signature(self):
        # Even with matching hashes, a forged manifest cannot reach activation.
        with tempfile.TemporaryDirectory() as d:
            src = Path(d)
            assets = {}
            for key in r.LIMITS:
                assets[key] = src/key
                assets[key].write_bytes(b"a")
            items = {k: r.catalog(k, release(k, v)) for k, v in
                     (("yt-dlp", "2026.12.13"), ("deno", "2.9.10"))}
            with self.assertRaises(ValueError):
                sandbox.worker("verify", {"items": items}, files=assets, work=src)

    def test_atomic_update_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as d, patch.object(c, "BASE", Path(d)/"tools"):
            versions = {"yt-dlp": "2026.12.13", "deno": "2.9.10"}

            def worker(profile, params, work=None, **kw):
                if params.get("action") == "catalog":
                    return {k: r.catalog(k, release(k, v)) for k, v in versions.items()}
                if profile == "probe":
                    return dict(versions)
                for k in r.LIMITS if profile == "fetch" else c.TOOLS:
                    (work/k).write_bytes(b"a")
                return {"ok": True}

            with patch("sandbox.worker", side_effect=worker):
                self.assertEqual(c.update(), versions)
                original = c.state()
                self.assertEqual(c.probe(), versions)
                versions["deno"] = "2.9.11"
                with patch("os.replace", side_effect=OSError):
                    with self.assertRaises(OSError):
                        c.update()
                self.assertEqual(c.state(), original)
                versions["yt-dlp"] = "2026.12.12"
                with self.assertRaises(ValueError):
                    c.update()
                self.assertEqual(c.state(), original)
                deno = c.paths()["deno"]
                deno.chmod(0o600)
                deno.write_bytes(b"x")
                with self.assertRaises(ValueError):
                    c.paths()
                deno.unlink()
                deno.symlink_to(hearth.DEMO)
                with self.assertRaises(ValueError):
                    c.paths()

    def test_system_check_is_read_only(self):
        with patch("subprocess.run") as run:
            run.return_value.stdout = b"unrelated/archive 1\nlibmpv2/jammy 2\nbubblewrap:amd64/noble 3\n"
            self.assertEqual(updater.system_updates(), ["bubblewrap", "libmpv2"])
            self.assertEqual(run.call_args.args[0], ["/usr/bin/apt", "list", "--upgradable"])

    def test_changed_package_before_handoff(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d)/"package.deb"
            file.write_bytes(b"a")
            info = updater.Release("1.0.3", file.name, "", 1, r.digest(file))
            updater.verify_bytes(file, info)
            file.write_bytes(b"b")
            with self.assertRaises(ValueError):
                updater.verify_bytes(file, info)
