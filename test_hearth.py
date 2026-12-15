"""Run with /usr/bin/python3 -m unittest -v. GTK tests require a display."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
from string import Formatter

import hearth
from hearth import Gtk, TEXT, Preferences
from preferences import LANGUAGES

LINK = "https://www.youtube.com/watch?v=abcdeF12345"


class Configuration(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        env = patch.dict(os.environ, XDG_CONFIG_HOME=self.temp.name, LANG="de_DE.UTF-8")
        env.start()
        self.addCleanup(env.stop)

    def test_default_and_round_trip(self):
        p = Preferences()
        self.assertEqual(p.language, "en")
        self.assertFalse(p.last_video)
        p.language = "de"
        p.last_video = "/tmp/Hütte im Schnee 🎄.webm"
        p.save()
        self.assertEqual(p.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(vars(p), vars(Preferences()))

    def test_corrupt_config(self):
        p = Preferences()
        p.save()
        for bad in [b"{}", b"null", b"42", b"not-json", b"\xff", b'{"language": [], "last_video": 3}',
                    b'{"language":"xx","last_video":"javascript:alert()"}']:
            p.path.write_bytes(bad)
            self.assertEqual((Preferences().language, Preferences().last_video), ("en", ""))

    def test_catalogues(self):
        self.assertEqual(TEXT.keys(), LANGUAGES.keys())
        for lang, catalog in TEXT.items():
            self.assertEqual(catalog.keys(), TEXT["en"].keys())
            for key, text in catalog.items():
                self.assertTrue(text.strip())
                fields = lambda value: [t[1] for t in Formatter().parse(value) if t[1]]
                self.assertEqual(fields(text), fields(TEXT["en"][key]))
            self.assertEqual(hearth.artwork("flags/" + LANGUAGES[lang][1], 25, 15).get_width(), 25)

    def test_urls(self):
        for value in (LINK + "&list=xxx", "https://youtu.be/abcdeF12345?si=123",
                      "https://www.youtube.com/live/abcdeF12345"):
            self.assertEqual(hearth.source(value), LINK)
        for bad in ["https://[bogus", "http://example.org", "not a link", ""]:
            with self.assertRaisesRegex(ValueError, "bad_url"):
                hearth.source(bad)


@unittest.skipUnless(Gtk.init_check()[0], "GTK display required")
class Controls(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        env = patch.dict(os.environ, XDG_CONFIG_HOME=self.temp.name, WAYLAND_DISPLAY="mock")
        env.start()
        self.addCleanup(env.stop)
        self.w = self.open_window()
        self.video = Path(self.temp.name) / "Lagerfeuer mit Schnee ☃.mp4"
        self.video.touch()
        self.helpers = Path(self.temp.name) / "bin"
        self.helpers.mkdir()
        for name in ("yt-dlp", "deno"):
            (self.helpers / name).touch()

    def open_window(self):
        w = hearth.Hearth()
        self.addCleanup(w.destroy)
        self.assertIsNone(w.proc)
        return w

    def begin(self, value):
        # Exercise the actual controller, substituting only the subprocess and its I/O.
        with patch.object(hearth, "ENV", self.helpers.parent), \
             patch("hearth.subprocess.Popen") as player, patch("hearth.threading.Thread"):
            self.w.play(value)
            player.assert_called_once()
            self.assertIs(self.w.proc, player.return_value)
            return player.return_value

    def test_switch_during_playback(self):
        w = self.w
        self.assertEqual(w.start.get_label(), "Start wallpaper")
        w.entry.set_text(LINK)
        w.level.set_value(62)
        w.quality.set_active_id("720")
        p = self.begin(LINK)
        self.assertFalse(Preferences().last_video)
        w.ready(p)
        w.pause.clicked()
        w.lang_buttons["de"].clicked()
        self.assertEqual(w.pause.get_label(), "Weiter")
        self.assertEqual(w.status.get_text(), "Pausiert.")
        self.assertEqual(w.entry.get_text(), LINK)
        self.assertEqual(w.level.get_value(), 62)
        self.assertEqual(w.quality.get_active_id(), "720")
        self.assertIs(w.proc, p)
        w.pause.clicked()
        p.stdin.write.assert_called_with(bytes([102]))
        w.lang_buttons["de"].clicked()
        self.assertTrue(w.lang_buttons["de"].get_active())
        self.assertFalse(w.lang_buttons["en"].get_active())
        w.finished(p, 0)
        restored = self.open_window()
        self.assertEqual(restored.entry.get_text(), LINK)
        self.assertEqual(restored.start.get_label(), "Hintergrund starten")
        restored.lang_buttons["en"].clicked()
        self.assertEqual(Preferences().language, "en")
        self.assertEqual(restored.status.get_text(), TEXT["en"]["restored"])

    def test_local_file_and_missing_file(self):
        path = str(self.video)
        self.w.entry.set_text(path)
        p = self.begin(path)
        self.w.ready(p)
        with patch("hearth.os.killpg"), patch("hearth.Gtk.main_quit"):
            self.w.close_app()
        self.assertEqual(self.open_window().entry.get_text(), path)
        self.video.unlink()
        w = self.open_window()
        self.assertEqual(w.status_key, "missing")
        w.lang_buttons["de"].clicked()
        w.play()
        self.assertEqual(w.status.get_text(), TEXT["de"]["bad_file"])
        self.assertEqual(Preferences().last_video, path)

    def test_failure_demo_and_clear(self):
        w = self.w
        p = self.begin(LINK + "&list=private")
        w.ready(p)
        w.finished(p, 0)
        for value in (str(hearth.DEMO), str(self.video)):
            q = self.begin(value)
            w.ready(p)  # late notification from a player that has already exited
            if value == str(hearth.DEMO):
                w.ready(q)
            w.finished(q, 3)
            self.assertEqual(Preferences().last_video, LINK)
        w.lang_buttons["de"].clicked()
        self.assertIn("(3)", w.status.get_text())
        w.entry.set_text("https://broken")
        w.play()
        self.assertEqual(Preferences().last_video, LINK)
        current = self.begin(LINK)
        w.ready(current)
        w.clear_entry(w.entry, Gtk.EntryIconPosition.SECONDARY, None)
        w.ready(current)
        self.assertFalse(self.open_window().entry.get_text())

    def test_unwritable_settings(self):
        with patch.object(self.w.prefs, "save", side_effect=PermissionError()):
            self.w.lang_buttons["de"].clicked()
        self.assertIn(TEXT["de"]["unsaved"], self.w.status.get_text())

    def test_install_status(self):
        self.w.busy = True
        self.w.controls(False)
        self.w.show_status("installing")
        self.w.lang_buttons["de"].clicked()
        self.assertFalse(self.w.start.get_sensitive())
        self.assertEqual(self.w.status.get_text(), TEXT["de"]["installing"])
        self.w.installed(None, None)
        self.assertTrue(self.w.start.get_sensitive())
        self.assertEqual(self.w.status.get_text(), TEXT["de"]["installed"])


if __name__ == "__main__":
    unittest.main()
