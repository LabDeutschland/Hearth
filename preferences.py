"""Small, per-user preferences for the Hearth desktop app."""
import json
import os
from pathlib import Path
import tempfile

LANGUAGES = {"en": ("English", "gb"), "de": ("Deutsch", "de")}


def settings_file():
    config = os.environ.get("XDG_CONFIG_HOME", "")
    base = Path(config) if os.path.isabs(config) else Path.home() / ".config"
    return base / "hearth" / "settings.json"


class Preferences:
    def __init__(self, path=None):
        self.path = Path(path) if path else settings_file()
        self.language = "en"
        self.last_video = ""
        self.auto_video = False
        self.auto_audio = False
        try:
            values = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError):
            return
        if not isinstance(values, dict):
            return
        self.auto_video = values.get("auto_video") is True
        self.auto_audio = values.get("auto_audio") is True
        lang = values.get("language")
        if isinstance(lang, str) and lang in LANGUAGES:
            self.language = lang
        value = values.get("last_video")
        if isinstance(value, str) and value.startswith(("/", "https://www.youtube.com/watch?v=")):
            if not any(ord(ch) < 32 or 0xD800 <= ord(ch) <= 0xDFFF for ch in value):
                self.last_video = value

    def save(self):
        # Do not expose local filenames in a world-readable file or write partial JSON.
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        data = {"language": self.language, "last_video": self.last_video,
                "auto_video": self.auto_video, "auto_audio": self.auto_audio}
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent,
                                             delete=False) as handle:
                tmp = Path(handle.name)
                json.dump(data, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            os.replace(tmp, self.path)
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)
