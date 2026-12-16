#!/usr/bin/python3
import os
import re
import signal
import sys
import subprocess
import resource
import threading
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

ROOT = Path(__file__).resolve().parent
if __name__ == "__main__":
    if os.geteuid() == 0:
        sys.exit("Run Hearth as your desktop user.")
    sys.path.insert(0, str(ROOT))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

import components
import playback
import sandbox
import updater

VERSION = "1.0.2"
DEMO = ROOT / "alpine.mp4"


def self_test():
    sandbox.self_test()
    return components.probe() if components.state() else {}


def cli(command):
    if command == "--version":
        print("Hearth", VERSION)
        return 0
    try:
        if command == "--self-test":
            tools = self_test()
            print("OK · Bubblewrap, seccomp, libmpv, TLS settings, demo video and audio")
        elif command == "--update-tools":
            tools = components.update()
        else:
            print("hearth [--version | --self-test | --update-tools]")
            return 0 if command == "--help" else 2
        print(" · ".join(f"{name} {version}" for name, version in tools.items()) or
              "YouTube tools are optional and have not been set up.")
        return 0
    except Exception as exc:
        print("Hearth check or update failed.", type(exc).__name__, file=sys.stderr)
        return 1


if __name__ == "__main__" and len(sys.argv) > 1:
    sys.exit(cli(sys.argv[1]) if len(sys.argv) == 2 else 2)

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GLib, Gio
if __name__ == "__main__":
    GLib.set_prgname("hearth")
    GLib.set_application_name("Hearth")
from gi.repository import Gtk, Gdk, GdkPixbuf

from preferences import LANGUAGES, Preferences
from strings_hearth import TEXT

import autopause


def source(value):
    value = value.strip()
    if value.startswith("/"):
        file = Path(value)
        if file.is_file() and file.suffix.lower() in (".mp4", ".mkv", ".webm", ".mov", ".m4v"):
            return value
        raise ValueError("bad_file")
    try:
        url = urlsplit(value)
        host = url.hostname
    except ValueError:
        raise ValueError("bad_url") from None
    key = None
    if (url.scheme == "https" and host and url.netloc.lower() in (host, host + ":443")
            and not re.search(r"[\x00-\x20\\\x7f]", value) and len(value) <= 8192):
        if host == "youtu.be":
            key = url.path.strip("/")
        elif host in ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"):
            if url.path == "/watch":
                key = parse_qs(url.query).get("v", [""])[0]
            elif url.path.startswith(("/live/", "/shorts/", "/embed/")):
                key = url.path.strip("/").split("/")[-1]
    if not key or not re.fullmatch(r"[a-zA-Z0-9_-]{11}", key):
        raise ValueError("bad_url")
    return "https://www.youtube.com/watch?v=" + key


CSS = b"""
#hearth {background-color:#141923;color:#f6eee5}
#body label {color:#ebeff7}
#body #title {font-size:25px;font-weight:800;color:#ffbb83}
#body #version {color:#99a8bf;font-size:13px;font-weight:600}
#body #caption {font-size:14px;font-weight:600}
#body button, #body entry {border:1px solid #394150;border-radius:9px;background-image:none;background-color:#242a36;color:#f9f5ef;box-shadow:none;text-shadow:none;padding:7px 12px}
#body button:hover {background-color:#354052}
#body button:disabled label {color:#8390a3}
#body button.lang {padding:5px 9px;background-color:#191f2a}
#body button.lang label {color:#bfc9d7;font-size:13px}
#body button.lang:hover {background-color:#2d3542}
#body button.lang:checked {background-color:#382c28;border-color:#eaa46d}
#body button.lang:checked label {color:#ffcb9f;font-weight:bold}
#body #start {background-color:#ffb579;border-color:#ffb579}
#body #start label {color:#291809;font-weight:bold}
#body #start:hover {background-color:#ffca9d}
#body #start:disabled {background-color:#a17a60;border-color:#a17a60}
#body highlight, #body check:checked {background-image:none;background-color:#ffb579;color:#271c17}
#body entry:focus {border-color:#ffb579}
#body entry image {color:#b9c3d4}
#body scale slider {background-image:none;background-color:#ffbf88;border-color:#312a27}
#body scale value {color:#ebeff7}
#body #status {color:#ffcb9f;font-size:13px}
#body #software label {color:#bdc8da;font-size:13px}
#body #diagnostics {padding:6px 9px}
#body separator {background-color:#313c4b}
"""


def artwork(name, width, height):
    # Installed packages include prerendered PNGs. Source checkouts use the SVGs.
    path = ROOT / (name + ".png")
    if not path.is_file():
        path = ROOT / (name + ".svg")
    return GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), width, height, True)


def open_installer(window, path):
    uri = path.as_uri()
    try:
        store = Gio.DesktopAppInfo.new("com.system76.CosmicStore.desktop")
        if store and store.launch_uris([uri], window.get_display().get_app_launch_context()):
            return True
    except (GLib.Error, TypeError):
        # PyGObject may raise TypeError when the desktop file is absent.
        pass
    return Gtk.show_uri_on_window(window, uri, Gdk.CURRENT_TIME)


class Hearth(Gtk.Window):
    def __init__(self):
        super().__init__(title="Hearth  •  " + VERSION)
        self.set_name("hearth")
        self.set_icon(artwork("hearth", 128, 128))
        self.set_default_size(546, -1)
        self.set_position(Gtk.WindowPosition.CENTER)
        style = Gtk.CssProvider()
        style.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), style, 800)

        self.prefs = Preferences()
        self.proc = None
        self.pending_source = None
        self.paused = False
        self.busy = False
        self.save_error = False
        self.log = []
        self.focus = autopause.Observer(ROOT / "focus-monitor", self.focus_changed)
        self.other_active = False
        self.mode_sent = autopause.PLAY
        self.ready_seen = False
        self.update_phase = None
        self.closing = False
        self.translatable = []
        self.lang_buttons = {}
        self.status_key = "ready"
        self.status_args = {}
        self.updating = False
        self.make_controls()
        if self.prefs.last_video:
            self.entry.set_text(self.prefs.last_video)
            self.status_key = "restored"
            if self.prefs.last_video.startswith("/") and not Path(self.prefs.last_video).is_file():
                self.status_key = "missing"
        self.render_language()
        self.controls(False)
        self.connect("delete-event", self.close_app)

    def make_controls(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=21)
        box.set_margin_top(17)
        box.set_margin_bottom(17)
        box.set_name("body")
        self.add(box)

        def row():
            r = Gtk.Box(spacing=10)
            box.add(r)
            return r

        def button(r, key, callback, expand=False):
            b = Gtk.Button()
            self.translatable.append((b.set_label, key))
            b.connect("clicked", lambda _: callback())
            r.pack_start(b, expand, expand, 0)
            return b

        def label(r, key, expand=False):
            widget = Gtk.Label(xalign=0)
            self.translatable.append((widget.set_text, key))
            r.pack_start(widget, expand, expand, 0)
            return widget

        header = row()
        header.add(Gtk.Image.new_from_pixbuf(artwork("hearth", 42, 42)))
        title = Gtk.Label(label="Hearth")
        title.set_name("title")
        header.add(title)
        version = Gtk.Label(label=VERSION, xalign=0)
        version.set_name("version")
        header.pack_start(version, True, True, 0)
        for code, (name, flag) in LANGUAGES.items():
            b = Gtk.ToggleButton()
            b.get_style_context().add_class("lang")
            content = Gtk.Box(spacing=7)
            content.add(Gtk.Image.new_from_pixbuf(artwork("flags/" + flag, 25, 15)))
            content.add(Gtk.Label(label=name))
            b.add(content)
            b.get_accessible().set_name(name)
            b.set_tooltip_text(name)
            b.connect("toggled", self.select_language, code)
            header.add(b)
            self.lang_buttons[code] = b

        pic = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(ROOT / "alpine.png"), 504, -1, True)
        box.add(Gtk.Image.new_from_pixbuf(pic.new_subpixbuf(0, 27, 504, 202)))
        r = row()
        label(r, "demo_name", True).set_name("caption")
        self.demo_button = button(r, "demo", self.demo)

        r = row()
        self.entry = Gtk.Entry()
        self.entry.connect("activate", lambda _: self.play())
        self.entry.connect("icon-release", self.clear_entry)
        self.entry.connect("changed", self.update_clear)
        r.pack_start(self.entry, True, True, 0)
        self.file_button = button(r, "file", self.browse)

        r = row()
        self.loop = Gtk.CheckButton(active=True)
        self.translatable.append((self.loop.set_label, "loop"))
        r.pack_start(self.loop, True, True, 0)
        self.loop.set_halign(Gtk.Align.START)
        label(r, "quality")
        self.quality = Gtk.ComboBoxText()
        for q in ["720", "1080", "1440", "2160"]:
            self.quality.append(q, q + "p")
        self.quality.set_active(1)
        r.add(self.quality)

        r = row()
        label(r, "volume")
        self.level = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.level.set_value(30)
        self.level.set_value_pos(Gtk.PositionType.RIGHT)
        self.level.connect("value-changed", lambda s: self.send(int(s.get_value())))
        r.pack_start(self.level, True, True, 0)

        r = row()
        self.auto_row = r
        label(r, "autopause", True).set_name("caption")
        self.auto_buttons = {}
        for key in ("video", "audio"):
            label(r, key)
            switch = Gtk.ToggleButton()
            switch.set_size_request(74, -1)
            switch.get_style_context().add_class("lang")
            switch.set_active(getattr(self.prefs, "auto_" + key))
            switch.connect("toggled", self.auto_changed, key)
            self.auto_buttons[key] = switch
            r.add(switch)

        r = row()
        self.start = button(r, "play", self.play, True)
        self.start.set_name("start")
        self.pause = Gtk.Button()
        self.pause.connect("clicked", lambda _: self.toggle())
        r.add(self.pause)
        self.end = button(r, "stop", self.stop)
        self.status = Gtk.Label(xalign=0)
        self.status.set_name("status")
        self.status.set_line_wrap(True)
        self.status.set_max_width_chars(55)
        box.add(self.status)
        box.add(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))
        r = row()
        self.soft = Gtk.CheckButton()
        self.soft.set_name("software")
        self.translatable.append((self.soft.set_label, "software"))
        self.soft.set_halign(Gtk.Align.START)
        r.pack_start(self.soft, True, True, 0)
        r = row()
        self.update_button = button(r, "check_update", self.update_menu, True)
        button(r, "diagnostics", self.details).set_name("diagnostics")

    def tr(self, key):
        return TEXT[self.prefs.language][key]

    def render_language(self):
        self.updating = True
        try:
            for code, button in self.lang_buttons.items():
                button.set_active(self.prefs.language == code)
        finally:
            self.updating = False
        for setter, key in self.translatable:
            setter(self.tr(key))
        self.entry.set_placeholder_text(self.tr("source"))
        self.entry.get_accessible().set_name(self.tr("source"))
        self.quality.get_accessible().set_name(self.tr("quality"))
        self.level.get_accessible().set_name(self.tr("volume"))
        self.update_clear()
        self.render_auto()
        self.render_update()
        self.refresh_pause()
        self.render_status()

    def select_language(self, button, code):
        if self.updating:
            return
        if code != self.prefs.language:
            self.prefs.language = code
            self.persist()
        self.render_language()

    def persist(self):
        try:
            self.prefs.save()
            self.save_error = False
        except OSError as exc:
            self.save_error = True
            self.log.append(type(exc).__name__)
        self.render_status()

    def update_clear(self, *_):
        pos = Gtk.EntryIconPosition.SECONDARY
        visible = bool(self.entry.get_text() or self.prefs.last_video)
        self.entry.set_icon_from_icon_name(pos, "edit-clear-symbolic" if visible else None)
        if visible:
            self.entry.set_icon_tooltip_text(pos, self.tr("clear"))
            self.entry.set_icon_activatable(pos, True)

    def clear_entry(self, entry, position, event):
        if position != Gtk.EntryIconPosition.SECONDARY:
            return
        self.pending_source = None
        self.prefs.last_video = ""
        self.persist()
        entry.set_text("")
        self.update_clear()
        self.show_status("forgot")
        entry.grab_focus()

    def show_status(self, key, **kwargs):
        self.status_key, self.status_args = key, kwargs
        self.render_status()

    def render_status(self):
        message = self.tr(self.status_key).format(**self.status_args)
        if self.focus.failed:
            message += "\n" + self.tr("no_focus")
        if self.save_error:
            message += "\n" + self.tr("unsaved")
        self.status.set_text(message)

    def render_auto(self):
        self.auto_row.set_tooltip_text(self.tr("autotip"))
        for key, switch in self.auto_buttons.items():
            state = self.tr("yes" if switch.get_active() else "no")
            switch.set_label(state)
            switch.get_accessible().set_name(self.tr("autopause") + " " + self.tr(key) + " " + state)

    def auto_changed(self, switch, key):
        setattr(self.prefs, "auto_" + key, switch.get_active())
        self.render_auto()
        self.persist()
        self.refresh_focus()

    def refresh_focus(self):
        if self.proc is not None and (self.prefs.auto_video or self.prefs.auto_audio):
            self.focus.start()
        else:
            self.focus.stop()
            self.other_active = False
        self.apply_mode()

    def focus_changed(self, other, failed):
        self.other_active = other
        if failed:
            self.log.append("Window focus unavailable (COSMIC / wlr foreign toplevel).")
        self.apply_mode()

    def apply_mode(self):
        if self.proc is None:
            return
        mode = autopause.mode(self.paused, self.other_active, self.prefs.auto_video, self.prefs.auto_audio)
        # If focus changes during a slow stream load, let the first frame appear.
        if mode == autopause.HOLD and not self.ready_seen:
            mode = autopause.PLAY
        if mode != self.mode_sent:
            self.send(mode)
            self.mode_sent = mode
        if self.paused:
            self.show_status("paused")
        elif not self.ready_seen:
            self.show_status("loading")
        else:
            self.show_status({autopause.PLAY: "playing", autopause.PAUSE: "auto_both",
                              autopause.HOLD: "auto_hold", autopause.MUTE: "auto_mute"}[mode])

    def refresh_pause(self):
        self.pause.set_label(self.tr("resume" if self.paused else "pause"))

    def controls(self, on):
        self.paused = False
        self.ready_seen = False
        self.mode_sent = autopause.PLAY
        if not on:
            self.focus.stop()
            self.other_active = False
        self.render_update()
        self.pause.set_sensitive(on)
        self.end.set_sensitive(on)
        self.refresh_pause()
        for widget in (self.entry, self.start, self.demo_button, self.file_button):
            widget.set_sensitive(not self.busy)

    def browse(self):
        dialog = Gtk.FileChooserNative.new(self.tr("choose"), self, Gtk.FileChooserAction.OPEN,
                                           self.tr("open"), self.tr("cancel"))
        if dialog.run() == Gtk.ResponseType.ACCEPT:
            filename = dialog.get_filename()
            if filename:
                self.entry.set_text(filename)
        dialog.destroy()

    def demo(self):
        self.play(str(DEMO))

    def play(self, value=None):
        if self.busy:
            return
        try:
            value = source(value or self.entry.get_text())
        except ValueError as exc:
            self.show_status("bad_file" if str(exc) == "bad_file" else "bad_url")
            return
        if not os.getenv("WAYLAND_DISPLAY"):
            self.show_status("no_wayland")
            return
        if value.startswith("https:") and not components.installed():
            self.install(value)
            return
        self.stop()
        self.log = []
        try:
            p = playback.start(value, int(self.level.get_value()), self.loop.get_active(),
                               self.quality.get_active_id(), self.soft.get_active())
        except OSError as exc:
            self.log.append(type(exc).__name__)
            self.show_status("launch_error")
            return
        self.proc = p
        self.pending_source = None if value == str(DEMO) else value
        self.controls(True)
        self.refresh_focus()
        threading.Thread(target=self.monitor, args=(p,), daemon=True).start()

    def monitor(self, p):
        with p.stdout as pipe:
            for line in iter(lambda: pipe.readline(4096), b""):
                if line.strip() == b"HEARTH_READY":
                    GLib.idle_add(self.ready, p)
        GLib.idle_add(self.finished, p, p.wait())

    def ready(self, p):
        if self.proc is not p:
            return
        # The player also emits READY on resume and loop. Save once per successful start.
        if self.pending_source is not None:
            self.prefs.last_video = self.pending_source
            self.pending_source = None
            self.persist()
            self.update_clear()
        self.ready_seen = True
        self.apply_mode()

    def finished(self, p, code):
        if self.proc is p:
            self.proc = None
            self.pending_source = None
            self.controls(False)
            if code == 0:
                self.show_status("ended")
            else:
                self.log.append("Player " + str(code))
                self.show_status({71: "isolation_error", 72: "resolve_error",
                                  73: "tool_error"}.get(code, "failed"), code=code)

    def send(self, n):
        if self.proc:
            try:
                self.proc.stdin.write(bytes([n]))
                self.proc.stdin.flush()
            except OSError:
                pass

    def toggle(self):
        if not self.proc:
            return
        self.paused = not self.paused
        self.refresh_pause()
        self.apply_mode()

    def stop(self):
        p, self.proc = self.proc, None
        self.pending_source = None
        if p:
            try:
                os.killpg(p.pid, signal.SIGTERM)
                p.wait(timeout=.6)
            except ProcessLookupError:
                pass
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            self.controls(False)
            self.show_status("stopped")

    def close_app(self, *args):
        if self.busy:
            return True
        self.closing = True
        self.stop()
        self.focus.stop()
        Gtk.main_quit()
        return False

    def render_update(self):
        self.update_button.set_label(self.tr(self.update_phase or "check_update"))
        self.update_button.set_sensitive(not self.busy and not self.update_phase)

    def update_prompt(self, heading, body, accept=None):
        dialog = Gtk.MessageDialog(transient_for=self, modal=True, buttons=Gtk.ButtonsType.NONE,
                                   text=heading)
        dialog.format_secondary_text(body)
        dialog.add_button(self.tr("cancel" if accept else "close"), Gtk.ResponseType.CANCEL)
        if accept:
            dialog.add_button(self.tr(accept), Gtk.ResponseType.OK)
        ok = dialog.run() == Gtk.ResponseType.OK
        dialog.destroy()
        return ok

    def tool_status(self):
        try:
            versions = components.versions()
            if versions:
                return "yt-dlp " + versions["yt-dlp"] + "  ·  Deno " + versions["deno"]
            return self.tr("optional")
        except Exception:
            return self.tr("tool_error")

    def update_menu(self):
        if self.busy or self.update_phase:
            return
        dialog = Gtk.MessageDialog(transient_for=self, modal=True, buttons=Gtk.ButtonsType.NONE,
                                   text=self.tr("check_update"))
        dialog.format_secondary_text("Hearth " + VERSION + "\n" + self.tool_status() +
                                     "\n\n" + self.tr("update_info"))
        dialog.add_buttons(self.tr("close"), 0, self.tr("system"), 3, "yt-dlp + Deno", 2, "Hearth", 1)
        result = dialog.run()
        dialog.destroy()
        if result == 1:
            self.check_update()
        elif result == 2:
            self.install()
        elif result == 3:
            self.check_system()

    def check_system(self):
        self.update_phase = "apt_check"
        self.render_update()

        def run():
            try:
                packages = updater.system_updates()
            except (OSError, subprocess.SubprocessError):
                packages = None
            GLib.idle_add(finished, packages)

        def finished(packages):
            self.update_phase = None
            if self.closing:
                return
            self.render_update()
            cmd = "sudo apt update && sudo apt upgrade"
            summary = self.tr("apt_unknown" if packages is None else "apt_none")
            if packages:
                summary = self.tr("apt_found") + "\n" + ", ".join(packages)
            if self.update_prompt(self.tr("system"), summary + "\n\n" + self.tr("apt") +
                                  "\n\n" + cmd, "copy"):
                Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(cmd, -1)

        threading.Thread(target=run, daemon=True).start()

    def check_update(self, release=None):
        if self.busy or self.update_phase or self.closing:
            return
        self.update_phase = "checking" if release is None else "downloading"
        self.render_update()

        def worker():
            try:
                result = updater.check(VERSION) if release is None else updater.download(release)
            except Exception as exc:
                GLib.idle_add(self.update_result, release, None, type(exc).__name__)
            else:
                GLib.idle_add(self.update_result, release, result, None)
        threading.Thread(target=worker, daemon=True).start()

    def update_result(self, release, result, error):
        if self.closing:
            return
        self.update_phase = None
        self.render_update()
        if error:
            self.log.append("GitHub update: " + error)
            heading = self.tr("download_error" if release else "check_error")
            if self.update_prompt(heading, self.tr("retry_later"), "releases"):
                try:
                    Gtk.show_uri_on_window(self, updater.REPO, Gdk.CURRENT_TIME)
                except GLib.Error:
                    self.update_prompt("GitHub", updater.REPO)
        elif release is None:
            if result is None:
                self.update_prompt(self.tr("up_to_date"), self.tr("latest").format(version=VERSION))
            elif self.update_prompt(self.tr("available").format(version=result.version),
                                    self.tr("offer"), "get_package"):
                self.check_update(result)
        elif self.update_prompt(self.tr("verified").format(version=release.version),
                                self.tr("handoff"), "open_installer"):
            try:
                updater.verify_bytes(result, release)
            except (ValueError, OSError):
                self.update_prompt(self.tr("download_error"), self.tr("retry_later"))
                return
            try:
                if not open_installer(self, result):
                    raise OSError("No installer")
            except (GLib.Error, OSError):
                self.update_prompt(self.tr("cannot_open"), str(result))
                return
            self.close_app()

    def install(self, url=None):
        if self.busy or self.update_phase:
            return
        dialog = Gtk.MessageDialog(transient_for=self, modal=True, buttons=Gtk.ButtonsType.NONE,
                                   text=self.tr("confirm"))
        dialog.add_buttons(self.tr("cancel"), Gtk.ResponseType.CANCEL,
                           self.tr("install"), Gtk.ResponseType.OK)
        dialog.format_secondary_text(self.tr("explain"))
        ok = dialog.run() == Gtk.ResponseType.OK
        dialog.destroy()
        if not ok:
            return
        self.stop()
        self.busy = True
        self.controls(False)
        self.show_status("installing")

        def worker():
            try:
                components.update()
            except Exception as exc:
                GLib.idle_add(self.installed, url, type(exc).__name__)
            else:
                GLib.idle_add(self.installed, url, None)

        threading.Thread(target=worker, daemon=True).start()

    def installed(self, url, error):
        self.busy = False
        self.controls(False)
        if error:
            self.log.append(error)
            self.show_status("install_error")
        elif url:
            self.play(url)
        else:
            self.show_status("installed")

    def run_test(self):
        if self.busy or self.update_phase:
            return
        self.update_phase = "testing"
        self.render_update()

        def run():
            try:
                self_test()
            except Exception:
                GLib.idle_add(finished, False)
            else:
                GLib.idle_add(finished, True)

        def finished(ok):
            self.update_phase = None
            if not self.closing:
                self.render_update()
                self.update_prompt(self.tr("test"), self.tr("test_ok" if ok else "test_failed") +
                                   "\n\n" + self.tool_status())

        threading.Thread(target=run, daemon=True).start()

    def details(self):
        dialog = Gtk.Dialog(title="Hearth · " + self.tr("diagnostics"), transient_for=self, modal=True)
        dialog.add_buttons(self.tr("test"), 2, self.tr("update"), 1, self.tr("close"), 0)
        for key in (1, 2):
            dialog.set_response_sensitive(key, not self.busy and not self.update_phase)
        view = Gtk.TextView(editable=False, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        info = ["Hearth " + VERSION, self.tool_status(), "", self.tr("privacy")]
        view.get_buffer().set_text("\n".join(info + [""] + self.log[-20:]))
        scroll = Gtk.ScrolledWindow()
        scroll.set_size_request(520, 230)
        scroll.add(view)
        dialog.get_content_area().add(scroll)
        dialog.show_all()
        result = dialog.run()
        dialog.destroy()
        if result == 1:
            self.install()
        elif result == 2:
            self.run_test()


if __name__ == "__main__":
    Gdk.set_program_class("hearth")
    Gtk.Window.set_default_icon_name("hearth")
    window = Hearth()
    window.show_all()
    Gtk.main()
