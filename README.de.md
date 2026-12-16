![Hearth – eine leuchtende Hütte in verschneiten Bergen](docs/hearth.svg)

# Live-Hintergründe mit Ton für COSMIC

**[Hearth 1.0.2 herunterladen (.deb, amd64)](https://github.com/LabDeutschland/Hearth/releases/download/v1.0.2/Hearth-1.0.2-amd64.deb)** · [Neueste Version](https://github.com/LabDeutschland/Hearth/releases/latest) · [English](README.md)

Hearth spielt **YouTube-Videos und lokale Dateien** als animierten Hintergrund auf deinem COSMIC-Desktop ab. Du kannst weiterhin auf den Desktop klicken, Ordner öffnen und das Dock benutzen.

Angefangen hat alles mit einem dieser zehnstündigen Kaminvideos auf YouTube. Ich wollte Schneefall auf meinem Pop!_OS-Desktop und beim Arbeiten das Feuer knistern hören. Mit Hearth kannst du sogar das Bild anhalten, sobald du zu einer anderen App wechselst. Das Knistern läuft weiter.

## Installation unter Pop!_OS

Hearth ist kostenlos und quelloffen. Die App läuft unter **Linux mit COSMIC und Wayland**. Für die Installation und die Updatefunktion gibt es Debian-Pakete für amd64 (x86-64).

- **Pop!_OS 24.04 LTS** – die erste Version wurde mit COSMIC und NVIDIA getestet.
- **COSMIC auf anderen Distributionen** – siehe [Build](#build). Die Wiedergabe setzt Unterstützung für Wayland Layer Shell voraus.

Schließe Hearth, falls es läuft. Speichere das [Paket](https://github.com/LabDeutschland/Hearth/releases/download/v1.0.2/Hearth-1.0.2-amd64.deb) und [SHA256SUMS](https://github.com/LabDeutschland/Hearth/releases/download/v1.0.2/SHA256SUMS) im selben Ordner. Öffne dort ein Terminal und führe diesen Befehl aus.

```sh
sha256sum --check SHA256SUMS && sudo apt install ./Hearth-1.0.2-amd64.deb
```

**Update von 1.0.0 oder 1.0.1** · Sprache, Autopause und letztes Video bleiben erhalten. Die bisherige Python-Umgebung wird weder ausgeführt noch gelöscht. Für YouTube bestätigst du einmal die neue Einrichtung. Der Testfilm und lokale Dateien brauchen keine weiteren Downloads.

Öffne nach der Installation **Diagnose → Selbsttest** oder starte `hearth --self-test`. Der Test läuft offline und prüft die Sandbox, den Player, Bild und Ton des Testfilms und bereits installierte YouTube-Tools. Starte danach den Testfilm auf deinem Desktop, um Grafikausgabe und Lautsprecher zu prüfen.

## Den ersten Hintergrund starten

<img align="right" width="36%" src="docs/hearth-de.png" alt="Hearth auf Deutsch mit dem Testfilm Alpenabend, Lautstärkeregler und getrennten Schaltern für Video und Ton">

1. Öffne **Hearth**. Beim ersten Start ist Englisch aktiv. Klicke oben rechts auf **Deutsch** und dann auf **Testfilm starten**. Der [Alpenabend](alpine.mp4) zeigt zwölf Sekunden Schneefall mit Windrauschen in Endlosschleife. Das geht auch offline.
2. Wähle über **Datei …** ein lokales Video aus oder füge einen öffentlichen YouTube-Link ein. Klicke auf **Hintergrund starten**.
3. **Minimiere** Hearth, damit das Video weiterläuft. Mit **Stopp** oder beim Schließen des Fensters erscheint wieder dein bisheriger Hintergrund.

Die Lautstärke regelst du unabhängig von anderen Apps. Lautstärke und Autopause reagieren sofort. Änderungen an Endlosschleife, Qualität und Softwaremodus gelten ab dem nächsten Start der Wiedergabe.

Hearth unterstützt MP4, MKV, WebM, MOV und M4V sowie YouTube bis **4K (2160p)**, sofern verfügbar. Die App nutzt nach Möglichkeit Hardwarebeschleunigung. Alle Monitore zeigen dasselbe Video, jeweils bildfüllend zugeschnitten.

<br clear="both">

## Autopause

Was soll passieren, wenn du zu einer anderen App wechselst? Für **Video** und **Ton** entscheidest du getrennt. Beide Schalter stehen anfangs auf **Nein**. Auch ein kleines Fenster zählt, sobald es den Fokus hat. Hearth selbst löst die Autopause nicht aus.

| Video | Ton | Wenn eine andere App aktiv ist |
| --- | --- | --- |
| Nein | Nein | Bild und Ton laufen weiter. |
| Ja | Nein | Das Bild bleibt stehen. Ton und Wiedergabezeit laufen weiter. |
| Nein | Ja | Das Video läuft stumm weiter. |
| Ja | Ja | Bild, Ton und Wiedergabezeit pausieren gemeinsam. |

Bei der Rückkehr zu Hearth oder zum Desktop setzt die Wiedergabe wieder ein. Eine manuelle Pause bleibt bestehen, bis du **Weiter** anklickst. Bei einem Standbild kann die Videodekodierung weiterlaufen. Für eine vollständige Pause auf allen Monitoren aktiviere beide Schalter.

## Datenschutz und Updates

Hearth erfasst keine Telemetriedaten. Der Testfilm und lokale Dateien funktionieren offline. Deine COSMIC-Einstellungen für den Hintergrund bleiben erhalten.

Der GTK-Controller speichert deine Einstellungen. Bubblewrap und seccomp trennen Player, Fenstererkennung, YouTube-Auflösung, Downloads und Paketprüfung. Für lokale Videos sieht der Player die ausgewählte Datei schreibgeschützt. Direkte IPv4- und IPv6-Verbindungen sind dabei gesperrt. Die Wiedergabe benötigt Wayland, die Audioverbindung und je nach Modus Grafikgeräte. Diese Schnittstellen bleiben eine Vertrauensgrenze. Ohne funktionierende Sandbox startet Hearth keinen ungeschützten Player.

Unter **Nach Updates suchen** wählst du den Bereich aus. Es gibt keine automatische Suche beim Start.

| Bereich | Was passiert? |
| --- | --- |
| Hearth | Die App prüft die stabile GitHub-Version. Die Installation bestätigst du im System. |
| yt-dlp + Deno | Hearth prüft und aktualisiert beide optionalen Programme gemeinsam. Im Terminal geht das mit `hearth --update-tools`. |
| Systempakete | Hearth zeigt ausstehende Updates für wichtige Komponenten laut lokaler Paketliste. Du kannst den APT-Befehl für alle verfügbaren Systemupdates kopieren. Dazu gehören libmpv, Python, Bubblewrap, GnuPG und libseccomp. Prüfe die Paketliste im Terminal. Hearth nimmt kein Passwort entgegen. |

<details>
<summary>Was merkt sich Hearth?</summary>

Hearth speichert die Sprache, beide Autopause-Einstellungen und das letzte erfolgreich gestartete Video in `$XDG_CONFIG_HOME/hearth/settings.json`, normalerweise `~/.config/hearth/settings.json`. Gespeichert wird der lokale Pfad oder ein YouTube-Link ohne Zusatzparameter. Testfilm und Fehlstarts überschreiben den Eintrag nicht.

Beim nächsten Öffnen steht die Quelle wieder im Eingabefeld. Mit **Hintergrund starten** beginnt die Wiedergabe von vorn. Über das Löschsymbol im Eingabefeld vergisst Hearth das Video. Die Datei und die laufende Wiedergabe bleiben dabei erhalten.

</details>

<details>
<summary>Was passiert beim ersten YouTube-Start?</summary>

Hearth holt yt-dlp und Deno nach deiner Zustimmung aus den offiziellen GitHub-Releases. Die Dateien landen unter `~/.local/share/hearth/tools-v2`. Hearth prüft Dateigrößen, SHA-256-Werte und die signierte Prüfsummenliste von yt-dlp. Für Deno vergleicht Hearth den GitHub-Hash mit der Prüfsummendatei desselben Releases. Beide Programme müssen den Versionscheck in der Offline-Sandbox bestehen. Erst dann schaltet Hearth auf das neue Paar um. Bei einem GitHub-Limit kann die Ersteinrichtung auf die im DEB festgelegten Versionen zurückgreifen.

Hearth akzeptiert einzelne öffentliche YouTube-Videos. yt-dlp ermittelt die Streams in einer eigenen Sandbox. Der Player bekommt geprüfte HTTPS-Medienadressen von Google Video. Der YouTube-Hook von mpv ist deaktiviert. YouTube und die Auslieferungsserver sehen Verbindungsdaten wie die IP-Adresse. Hearth übernimmt keine Browser-Cookies. Altersbeschränkte, private oder regional gesperrte Videos können fehlschlagen.

</details>

<details>
<summary>Wie erkennt Hearth das aktive Fenster?</summary>

Während der Wiedergabe mit aktiver Autopause wertet ein Hilfsprogramm über das COSMIC- oder wlr-Protokoll die Anwendungskennung und den Fensterstatus lokal aus. Es verwirft Fenstertitel und meldet Hearth nur Ja oder Nein. Fehlen beide Protokolle, zeigt Hearth einen Hinweis. Die manuelle Steuerung bleibt verfügbar.

</details>

<details>
<summary>Wie aktualisiere ich Hearth?</summary>

Wähle **Nach Updates suchen → Hearth**. Vor der Übergabe an den Installer prüft Hearth die Downloadadresse, Größe und SHA-256 gegen die GitHub-Metadaten und `SHA256SUMS`. Es liest Paketnamen, Architektur und Version in einer Offline-Sandbox aus. Die App vertraut GitHub und dem Projektkonto. Mit einer aktuellen GitHub CLI kannst du den Build zusätzlich dem Repository zuordnen.

```sh
gh attestation verify Hearth-1.0.2-amd64.deb --repo LabDeutschland/Hearth
```

Nach Bestätigung öffnet Hearth das Paket im COSMIC Store oder über die Standardanwendung für .deb-Dateien und beendet sich. Bestätige dort die Installation und starte Hearth neu. Falls sich ein Archivprogramm öffnet, öffne die Datei aus `$XDG_CACHE_HOME/hearth/updates/` (normalerweise `~/.cache/hearth/updates/`) mit dem Paketinstallationsprogramm.

</details>

## Hilfe bei Problemen

- **Selbsttest fehlgeschlagen?** Prüfe zuerst die Systemupdates und ob deine Distribution Bubblewrap und Benutzer-Namensräume zulässt. Lass AppArmor und die übrigen Systemschutzfunktionen aktiv.

- **Schwarzes Bild mit Ton?** Klicke auf **Stopp**, aktiviere den **Softwaremodus** und starte die Wiedergabe erneut. Das kann die CPU stärker belasten.
- **YouTube funktioniert nicht mehr?** Aktualisiere die YouTube-Unterstützung über **Diagnose**. Prüfe mit dem Testfilm, ob die lokale Wiedergabe funktioniert.
- **Autopause testen?** Starte den Testfilm, aktiviere beide Schalter und wechsle zu einem Texteditor. Wenn du zu Hearth zurückkehrst, läuft der Film weiter.
- **Deinstallieren?** Führe `sudo apt remove hearth-wallpaper` aus. Einstellungen und die optionale YouTube-Umgebung bleiben in deinem persönlichen Ordner.

[Fehler melden](https://github.com/LabDeutschland/Hearth/issues) – Hilfreich sind Distribution, COSMIC-Version, Grafikkarte und die Info, ob der Testfilm funktioniert. Entferne vor dem Teilen private Pfade und URLs aus den Protokollen.

## Build

Die Oberfläche ist in Python mit GTK 3 geschrieben. Eine angepasste Version von mpvpaper nutzt libmpv und die Hintergrundebene von Wayland. So erreichen Mausklicks weiterhin den Desktop.

Führe auf amd64 im Quellordner die folgenden Befehle aus. Das Paket liegt danach eine Ebene darüber.

```sh
sudo apt install gcc dpkg-dev libmpv-dev libegl-dev libwayland-dev libwayland-bin wayland-protocols python3-gi gir1.2-gtk-3.0 librsvg2-common bubblewrap libseccomp2 gpgv ca-certificates
bash package.sh
/usr/bin/python3 -m unittest -v
/usr/bin/python3 smoke.py
```

Die Oberflächentests benötigen eine grafische Sitzung. `smoke.py` prüft den echten Player offline. `/usr/bin/python3 verify_tools.py` lädt die offiziellen Tools für einen Integrationstest in einen temporären Ordner. Der Wayland-Test mit virtuellem Audiogerät ist für den isolierten CI-Rechner gedacht. Prüfe COSMIC und die Grafikkarte auf deinem Zielsystem. Zum Neuerstellen des Testfilms benötigt `scene.py` Pillow und FFmpeg.

## Lizenz

Hearth wird von [LabDeutschland](https://github.com/LabDeutschland) unter der [GPL Version 3](LICENSE) veröffentlicht. Der Player enthält [mpvpaper von GhostNaN und Mitwirkenden](https://github.com/GhostNaN/mpvpaper/tree/fc5ed285d657c31fbd063b854884ea00e72d2d51). Die Änderungen vom 13.12.2026 in `engine/src/main.c` umfassen direkte Optionen, isolierte Konfiguration, Steuerung per Pipe, Fehlerbehandlung und Statusmeldungen. Die Änderungen vom 15.12.2026 in `engine/src/main.c` und `engine/inc/hearth-mode.h` ergänzen Standbild, Stummschaltung und vollständige Pause. Die XML-Dateien der [COSMIC-Protokolle](https://github.com/pop-os/cosmic-protocols) und der wlr-Protokolle enthalten die jeweiligen Lizenzhinweise. Starte die grafische Oberfläche, da der eingebettete Player eine offene Steuerleitung benötigt. Die mitgelieferten Dateien Dritter behalten ihre jeweiligen Lizenzhinweise. Am 16.12.2026 ersetzte Hearth die freie Optionsübergabe durch feste Abspielmodi und entfernte Prozessabfragen und die zweite Fenstererkennung aus dem Player. Der [öffentliche Schlüssel von yt-dlp](https://github.com/yt-dlp/yt-dlp/blob/2026.12.12/public.key) liegt in `yt-dlp.asc`.
