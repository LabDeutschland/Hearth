# Hearth 1.0.1

[English](README.md) · [Downloads](https://github.com/LabDeutschland/Hearth/releases) · [Fehler melden](https://github.com/LabDeutschland/Hearth/issues)

![Alpenabend – Standbild aus dem Testfilm](alpine.png)

Für Pop!_OS 24.04 amd64 mit COSMIC und Wayland. Hearth vor dem Upgrade schließen. Installation im Downloadordner mit `sudo apt install ./Hearth-1.0.1-amd64.deb`. Im App-Menü Hearth starten oder im Terminal `hearth` eingeben. Ein separat installiertes mpv-Flatpak wird nicht benötigt.

Beim ersten Start ist Englisch aktiv. Oben rechts wechseln die Flaggen zwischen **English** und **Deutsch**, auch während der Wiedergabe. Systemdialoge und technische Protokolle können die Systemsprache verwenden.

## Letztes Video

Hearth speichert die Sprache, beide Autopause-Einstellungen und das letzte erfolgreich gestartete Video in `$XDG_CONFIG_HOME/hearth/settings.json`, normalerweise `~/.config/hearth/settings.json`. Gespeichert wird der lokale Pfad oder ein YouTube-Link ohne Zusatzparameter. Testfilm und Fehlstarts überschreiben den Eintrag nicht. Beim Öffnen erscheint die Quelle wieder im Eingabefeld. Mit „Hintergrund starten“ beginnt die Wiedergabe von vorn. Über das Löschsymbol im Eingabefeld vergisst Hearth das Video. Die Videodatei bleibt erhalten.

## Bedienung

1. „Testfilm starten“ spielt Alpenabend mit synthetischem Windrauschen ab. Das Beispiel dauert 12 Sekunden und wiederholt sich standardmäßig. Fenster minimieren, Dock, Desktop-Symbole, Mausklicks und Ton prüfen.
2. Bei schwarzem Bild „Stopp“, Softwaremodus aktivieren und erneut starten. Das kann deutlich mehr Strom und CPU kosten. Ein unverändertes Standbild kann auch an der Reihenfolge der COSMIC-Hintergrundflächen liegen.
3. Eine Datei wählen oder einen öffentlichen YouTube-Link einfügen und „Hintergrund starten“ wählen. Beim ersten Online-Start nach Bestätigung installiert pip aktuelle Binärpakete für yt-dlp, Deno und Abhängigkeiten über PyPI in einer eigenen Umgebung im Benutzerkonto. Der Ordner bleibt nach Deinstallation erhalten. Bei Streamingfehlern über „Diagnose“ aktualisieren. YouTube kann Zugriffe blockieren. Keine Anmeldung, keine Übernahme von Browser-Cookies durch Hearth. Die Wiedergabe verwendet Netzwerk und Puffer, es wird keine dauerhafte Videodatei angelegt.
4. Hearth kann minimiert laufen. Schließen oder „Stopp“ beendet den Hintergrund. Lautstärke und Autopause lassen sich während der Wiedergabe ändern. Endlosschleife, Qualität und Softwaremodus gelten ab dem nächsten Start der Wiedergabe. Alle Monitore zeigen denselben Film mit bildfüllendem Zuschnitt. Die Auflösung hängt von den verfügbaren Formaten ab. Hearth ändert keine COSMIC-Einstellungen.
5. Bei Fehlern das Diagnosefenster prüfen. Vor Weitergabe private Pfade und URLs entfernen. Entfernung mit `sudo apt remove hearth-wallpaper`. Bei Bedarf die verbleibenden Einstellungen und den Zusatzordner `~/.local/share/hearth/youtube` im Dateimanager löschen.

## Autopause

Die Schalter **Video** und **Ton** stehen anfangs auf **Nein**. Ein Klick wechselt zwischen Ja und Nein. Die Einstellung gilt auf allen Monitoren gemeinsam, sobald das Fenster einer anderen Anwendung den Fokus hat. Auch ein kleines Fenster zählt.

| Video | Ton | Verhalten bei einem anderen aktiven Fenster |
| --- | --- | --- |
| Nein | Nein | Bild und Ton laufen weiter. |
| Ja | Nein | Das Bild bleibt stehen. Ton und Wiedergabezeit laufen weiter. |
| Nein | Ja | Das Video läuft stumm weiter. |
| Ja | Ja | Bild, Ton und Wiedergabezeit pausieren gemeinsam. |

Bei der Rückkehr zu Hearth oder zum Desktop setzt die Wiedergabe wieder ein. Eine manuelle Pause bleibt bestehen, bis du „Weiter“ anklickst. Bei nur einem aktiven Schalter laufen Bild und Ton anschließend an der aktuellen Stelle synchron weiter. Beim Standbild kann die Videodekodierung weiterlaufen. Für eine vollständige Pause beide Schalter aktivieren.

Die Fenstererkennung läuft nur während der Wiedergabe und bei eingeschalteter Autopause. Sie nutzt das COSMIC-Protokoll für Fensterinformationen oder alternativ das wlr-Protokoll. Sie wertet die Anwendungskennung und den Fensterstatus lokal aus, verwirft Fenstertitel und meldet Hearth nur Ja oder Nein. Fehlen die Protokolle, zeigt Hearth einen Hinweis. Die manuelle Steuerung bleibt verfügbar.

## Updates

„Nach Updates suchen“ fragt auf Wunsch die [Hearth-Releases bei GitHub](https://github.com/LabDeutschland/Hearth/releases) ab. Bei einer neueren stabilen Version kannst du das amd64-Paket herunterladen. Hearth kontrolliert Downloadadresse, Größe und SHA-256-Prüfsumme sowie Paketnamen, Architektur und Version. Die Prüfsumme stammt von GitHub. Eine unabhängige Signatur des Herausgebers wird nicht geprüft.

Nach Bestätigung öffnet Hearth das geprüfte Paket im COSMIC Store oder über die Standardanwendung für .deb-Dateien und beendet sich. Die Installation dort bestätigen und Hearth neu starten. Das Paket liegt in `$XDG_CACHE_HOME/hearth/updates/`, normalerweise `~/.cache/hearth/updates/`. Falls sich ein Archivprogramm öffnet, die Datei mit dem Paketinstallationsprogramm öffnen.

## Build

Auf amd64 mit bash, gcc, dpkg-dev, libmpv-dev, libegl-dev, libwayland-dev, libwayland-bin, wayland-protocols, python3-gi, gir1.2-gtk-3.0 und librsvg2-common im Quellordner `bash package.sh` ausführen. Für die Oberflächentests in einer grafischen Sitzung `/usr/bin/python3 -m unittest -v` aufrufen. Diese Tests simulieren den Playerprozess und den Update-Dienst. Für den Medientest `/usr/bin/python3 smoke.py` ausführen. Optional Film neu erzeugen mit python3-pil und ffmpeg über `python3 scene.py`. Der Test prüft Dekodierung ohne Bildschirm und Audioausgabe. COSMIC, NVIDIA und Live-Streaming müssen am Zielsystem geprüft werden.

## Lizenz

Hearth 2026, GPL-3.0, Lizenztext in engine/LICENSE. Enthält mpvpaper von GhostNaN und Mitwirkenden, https://github.com/GhostNaN/mpvpaper, Commit fc5ed285d657c31fbd063b854884ea00e72d2d51. Änderungen vom 13.12.2026 in engine/src/main.c für Hearth umfassen direkte Optionen, isolierte Konfiguration, Steuerung per Pipe, Fehlerbehandlung und Statusmeldungen. Die Änderungen vom 15.12.2026 in `engine/src/main.c` und `engine/inc/hearth-mode.h` ergänzen Standbild, Stummschaltung und vollständige Pause. Die XML-Dateien der [COSMIC-Protokolle](https://github.com/pop-os/cosmic-protocols) und der wlr-Protokolle enthalten die jeweiligen Lizenzhinweise. Die interne Variante benötigt eine offene Steuerleitung. Für sie gelten die Startbeispiele des ursprünglichen README nicht. Hinweise der eingebetteten Protokolle und Bibliotheksquellen bleiben erhalten.
