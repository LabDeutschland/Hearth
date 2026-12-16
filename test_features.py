"""Offline regression tests for focus, playback decisions and GitHub updates."""
from dataclasses import replace
import hashlib
import sandbox
import itertools
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, call, patch

import autopause as a
import hearth
import test_hearth
import updater as u


class Decisions(unittest.TestCase):
    def test_all_combinations(self):
        for video, audio in itertools.product((False, True), repeat=2):
            expected = {(False, False): a.PLAY, (True, False): a.HOLD,
                        (False, True): a.MUTE, (True, True): a.PAUSE}
            self.assertEqual(a.mode(False, True, video, audio), expected[video, audio])
            self.assertEqual(a.mode(False, False, video, audio), a.PLAY)
            for other in (False, True):
                self.assertEqual(a.mode(True, other, video, audio), a.PAUSE)

    def test_focus_changes_and_missing_compositor(self):
        changed = Mock()
        o = a.Observer('/no-such-helper', changed)
        p = o.process = Mock()
        o.event(object(), True)
        self.assertIsNone(o.timeout)
        with patch.object(a.GLib, 'timeout_add', return_value=56), \
                patch.object(a.GLib, 'source_remove') as remove:
            o.event(p, True)
            o.event(p, False)
            remove.assert_called_once_with(56)
            o.deliver(p, False)
            changed.assert_called_once_with(False, False)
        o.event(p, None)
        self.assertTrue(o.failed)
        self.assertIsNone(o.process)
        changed.assert_called_with(False, True)
        o.stop()
        self.assertFalse(o.failed)
        o.deliver(p, True)
        self.assertEqual(changed.call_count, 2)
        with patch.object(a.sandbox, 'launch', side_effect=FileNotFoundError()):
            o.start()
        self.assertTrue(o.failed)
        changed.assert_called_with(False, True)


@unittest.skipUnless(hearth.Gtk.init_check()[0], 'GTK display required')
class FeatureUI(unittest.TestCase):
    setUp = test_hearth.Controls.setUp
    open_window = test_hearth.Controls.open_window
    begin = test_hearth.Controls.begin

    def test_persistence_and_language(self):
        w = self.w
        self.assertEqual(w.auto_buttons['video'].get_label(), 'No')
        self.assertEqual(w.auto_buttons['audio'].get_label(), 'No')
        w.auto_buttons['audio'].clicked()
        w.lang_buttons['de'].clicked()
        other = self.open_window()
        self.assertEqual(other.auto_buttons['video'].get_label(), 'Nein')
        self.assertEqual(other.auto_buttons['audio'].get_label(), 'Ja')
        self.assertEqual(other.update_button.get_label(), 'Nach Updates suchen')
        other.auto_buttons['video'].clicked()
        self.assertTrue(hearth.Preferences().auto_video)
        self.assertTrue(hearth.Preferences().auto_audio)

    def test_modes_manual_pause_and_live_changes(self):
        w = self.w
        with patch.object(w.focus, 'start') as start:
            p = self.begin(test_hearth.LINK)
            start.assert_not_called()
            w.auto_buttons['video'].clicked()
            start.assert_called_once()
            w.focus_changed(True, False)
            p.stdin.write.assert_not_called()  # wait for first frame
            w.ready(p)
            self.assertEqual(w.status_key, 'auto_hold')
            w.focus_changed(True, False)
            w.auto_buttons['audio'].clicked()
            self.assertEqual(w.status_key, 'auto_both')
            w.auto_buttons['video'].clicked()
            self.assertEqual(w.status_key, 'auto_mute')
            w.level.set_value(76)
            w.pause.clicked()
            w.focus_changed(False, False)
            w.focus_changed(True, False)
            w.ready(p)
            self.assertEqual(w.status_key, 'paused')
            w.pause.clicked()
            w.focus_changed(False, False)
            self.assertEqual(w.status_key, 'playing')
            w.focus_changed(True, False)
            w.auto_buttons['audio'].clicked()
            self.assertFalse(w.other_active)
            self.assertEqual(w.status_key, 'playing')
            expected = [a.HOLD, a.PAUSE, a.MUTE, 76, a.PAUSE, a.MUTE, a.PLAY, a.MUTE, a.PLAY]
            self.assertEqual(p.stdin.write.call_args_list, [call(bytes([n])) for n in expected])
            self.assertEqual(hearth.Preferences().last_video, test_hearth.LINK)
            self.assertEqual(w.level.get_value(), 76)
            w.finished(p, 0)

    def test_cannot_watch_focus(self):
        w = self.w
        p = self.begin(str(self.video))
        w.ready(p)
        with patch.object(a.sandbox, 'launch', side_effect=OSError):
            w.auto_buttons['video'].clicked()
        self.assertIn(w.tr('no_focus'), w.status.get_text())
        self.assertEqual(w.mode_sent, a.PLAY)
        w.auto_buttons['video'].clicked()
        self.assertNotIn(w.tr('no_focus'), w.status.get_text())
        w.finished(p, 0)

    def test_update_requires_consent_and_installer(self):
        w = self.w
        r = Mock(version='1.0.2')
        path = Path(self.temp.name) / 'Hearth-1.0.2-amd64.deb'
        with patch.object(w, 'update_prompt', return_value=False) as prompt, \
                patch.object(w, 'close_app') as close, patch.object(w, 'check_update') as fetch, \
                patch.object(u, 'verify_bytes'), patch.object(hearth, 'open_installer') as launch:
            w.update_result(None, None, None)
            self.assertEqual(prompt.call_args.args[0], w.tr('up_to_date'))
            w.update_result(None, r, None)
            fetch.assert_not_called()
            w.update_result(r, None, 'ValueError')
            self.assertEqual(prompt.call_args.args[0], w.tr('download_error'))
            w.update_result(r, path, None)
            launch.assert_not_called()
            prompt.return_value = True
            w.update_result(None, r, None)
            fetch.assert_called_once_with(r)
            launch.return_value = False
            w.update_result(r, path, None)
            self.assertEqual(prompt.call_args.args, (w.tr('cannot_open'), str(path)))
            close.assert_not_called()
            launch.return_value = True
            w.update_result(r, path, None)
            launch.assert_called_with(w, path)
            close.assert_called_once()


class Updates(unittest.TestCase):
    def setUp(self):
        self.payload = b'fixture'
        name = 'Hearth-1.0.10-amd64.deb'
        self.asset = dict(name=name, state='uploaded', size=len(self.payload),
                          browser_download_url=f'{u.REPO}/download/v1.0.10/{name}',
                          digest='sha256:' + hashlib.sha256(self.payload).hexdigest())
        self.meta = dict(tag_name='v1.0.10', draft=False, prerelease=False, assets=[self.asset])

    def test_version_selection(self):
        self.assertIsNone(u.parse_release(self.meta, '1.0.10'))
        self.assertIsNone(u.parse_release(self.meta, '1.1.0'))
        self.assertEqual(u.parse_release(self.meta, '1.0.9').version, '1.0.10')
        for change in (dict(prerelease=True), dict(draft=True), dict(tag_name='v1.1.0-rc'),
                       dict(assets=[]), dict(assets=[self.asset, self.asset])):
            with self.assertRaises(ValueError):
                u.parse_release(self.meta | change, '1.0.1')

    def test_installer_fallback(self):
        w = Mock()
        path = Path('/tmp/Hearth 1.0.10.deb')
        with patch.object(hearth.Gio, 'DesktopAppInfo') as app, \
                patch.object(hearth.Gtk, 'show_uri_on_window', return_value=True) as fallback:
            store = app.new.return_value
            store.launch_uris.return_value = True
            self.assertTrue(hearth.open_installer(w, path))
            store.launch_uris.assert_called_once_with([path.as_uri()], w.get_display().get_app_launch_context())
            fallback.assert_not_called()
            app.new.side_effect = TypeError('constructor returned NULL')
            self.assertTrue(hearth.open_installer(w, path))
            fallback.assert_called_once_with(w, path.as_uri(), hearth.Gdk.CURRENT_TIME)

    def test_unexpected_download_rejected(self):
        for change in (dict(browser_download_url='https://example.com/package.deb'),
                       dict(size=0), dict(size=u.MAX_DEB+1), dict(digest=''), dict(state='open')):
            with self.assertRaises(ValueError):
                u.parse_release(self.meta | dict(assets=[self.asset | change]), '1.0.1')
        for url in ('http://github.com/x', 'https://github.com.example.com/x', 'file:///tmp/x'):
            with self.assertRaises(ValueError):
                u.GitHubRedirect().redirect_request(None, None, 302, '', {}, url)

    def test_integrity_before_installation(self):
        r = u.parse_release(self.meta, '1.0.1')
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, XDG_CACHE_HOME=root), \
                patch.object(u, 'verify_control') as verify, patch.object(sandbox, 'worker') as worker:
            worker.side_effect = lambda *a, work, **kw: (work/'download.deb').write_bytes(self.payload)
            out = u.download(r)
            self.assertEqual(out.read_bytes(), self.payload)
            self.assertEqual(out.stat().st_mode & 0o777, 0o600)
            verify.assert_called_once()
            verify.reset_mock()
            for data in (b'Fixture', b'fixtur', b'fixture!'):
                worker.side_effect = lambda *a, work, **kw: (work/'download.deb').write_bytes(data)
                with self.assertRaises(ValueError):
                    u.download(r)
                self.assertEqual(out.read_bytes(), self.payload)
            verify.assert_not_called()
            verify.side_effect = ValueError('Unexpected package')
            worker.side_effect = lambda *a, work, **kw: (work/'download.deb').write_bytes(self.payload)
            with self.assertRaises(ValueError):
                u.download(replace(r, version='1.0.11'))
            self.assertEqual(list(out.parent.iterdir()), [out])

    def test_control_fields(self):
        with patch.object(sandbox, 'worker') as run:
            for name, arch, version in [('other', 'amd64', '1.0.10'), ('hearth-wallpaper', 'arm64', '1.0.10'),
                                        ('hearth-wallpaper', 'amd64', '1.0.1')]:
                run.return_value = dict(Package=name, Architecture=arch, Version=version)
                with self.assertRaises(ValueError):
                    u.verify_control('test.deb', '1.0.10')
            run.return_value = dict(Package='hearth-wallpaper', Architecture='amd64', Version='1.0.10-1')
            u.verify_control('test.deb', '1.0.10')


if __name__ == '__main__':
    unittest.main()
