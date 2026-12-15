# Hearth 1.0.0

[English](README.md) · [Downloads](https://github.com/LabDeutschland/Hearth/releases) · [Fehler melden](https://github.com/LabDeutschland/Hearth/issues)

![Alpenabend – Standbild aus dem Testfilm](alpine.png)

Für Pop!_OS 24.04 amd64 mit COSMIC und Wayland. Hearth vor dem Upgrade schließen. Installation im Downloadordner mit `sudo apt install ./Hearth-1.0.0-amd64.deb`. Im App-Menü Hearth starten oder im Terminal `hearth` eingeben. Ein separat installiertes mpv-Flatpak wird nicht benötigt.

Beim ersten Start ist Englisch aktiv. Oben rechts wechseln die Flaggen zwischen **English** und **Deutsch**, auch während der Wiedergabe. Systemdialoge und technische Protokolle können die Systemsprache verwenden.

## Letztes Video

Hearth speichert die Sprache und das letzte erfolgreich gestartete Video in `$XDG_CONFIG_HOME/hearth/settings.json`, normalerweise `~/.config/hearth/settings.json`. Gespeichert wird der lokale Pfad oder ein YouTube-Link ohne Zusatzparameter. Testfilm und Fehlstarts überschreiben den Eintrag nicht. Beim Öffnen erscheint die Quelle wieder im Eingabefeld. Mit „Hintergrund starten“ beginnt die Wiedergabe von vorn. Über das Löschsymbol im Eingabefeld vergisst Hearth das Video. Die Videodatei bleibt erhalten.

## Bedienung

1. „Testfilm starten“ spielt Alpenabend mit synthetischem Windrauschen ab. Das Beispiel dauert 12 Sekunden und wiederholt sich standardmäßig. Fenster minimieren, Dock, Desktop-Symbole, Mausklicks und Ton prüfen.
2. Bei schwarzem Bild „Stopp“, Softwaremodus aktivieren und erneut starten. Das kann deutlich mehr Strom und CPU kosten. Ein unverändertes Standbild kann auch an der Reihenfolge der COSMIC-Hintergrundflächen liegen.
3. Eine Datei wählen oder einen öffentlichen YouTube-Link einfügen und „Hintergrund starten“ wählen. Beim ersten Online-Start nach Bestätigung installiert pip aktuelle Binärpakete für yt-dlp, Deno und Abhängigkeiten über PyPI in einer eigenen Umgebung im Benutzerkonto. Der Ordner bleibt nach Deinstallation erhalten. Bei Streamingfehlern über „Diagnose“ aktualisieren. YouTube kann Zugriffe blockieren. Keine Anmeldung, keine Übernahme von Browser-Cookies durch Hearth. Die Wiedergabe verwendet Netzwerk und Puffer, es wird keine dauerhafte Videodatei angelegt.
4. Minimieren lässt Bild und Ton weiterlaufen. Schließen oder Stopp beendet den Hintergrund. Einstellungen außer Lautstärke gelten beim nächsten Start. Alle Monitore zeigen denselben Film mit bildfüllendem Zuschnitt. Auflösung ist ein Wunschwert mit Rückfall auf verfügbare Formate. Kein Autostart, keine automatische Pause. Die Anwendung ändert keine COSMIC-Einstellungen.
5. Bei Fehlern das Diagnosefenster prüfen. Vor Weitergabe private Pfade und URLs entfernen. Entfernung mit `sudo apt remove hearth-wallpaper`. Bei Bedarf die verbleibenden Einstellungen und den Zusatzordner `~/.local/share/hearth/youtube` im Dateimanager löschen.

## Build
Auf amd64 mit bash, gcc, dpkg-dev, libmpv-dev, libegl-dev, libwayland-dev, libwayland-bin, wayland-protocols, python3-gi, gir1.2-gtk-3.0 und librsvg2-common im Quellordner `bash package.sh` ausführen. Für die Oberflächentests in einer grafischen Sitzung `/usr/bin/python3 test_hearth.py -v` aufrufen. Diese Tests simulieren den Playerprozess. Für den Medientest `/usr/bin/python3 smoke.py` ausführen. Optional Film neu erzeugen mit python3-pil und ffmpeg über `python3 scene.py`. Der Test prüft Dekodierung ohne Bildschirm und Audioausgabe. COSMIC, NVIDIA und Live-Streaming müssen am Zielsystem geprüft werden.

## Lizenz
Hearth 2026, GPL-3.0, Lizenztext in engine/LICENSE. Enthält mpvpaper von GhostNaN und Mitwirkenden, https://github.com/GhostNaN/mpvpaper, Commit fc5ed285d657c31fbd063b854884ea00e72d2d51. Änderungen vom 13.12.2026 in engine/src/main.c für Hearth umfassen direkte Optionen, isolierte Konfiguration, Steuerung per Pipe, Fehlerbehandlung und Statusmeldungen. Die interne Variante benötigt eine offene Steuerleitung. Für sie gelten die Startbeispiele des ursprünglichen README nicht. Hinweise der eingebetteten Protokolle und Bibliotheksquellen bleiben erhalten.
