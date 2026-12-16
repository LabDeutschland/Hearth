## Hearth 1.0.2 · Sandboxed video wallpapers for COSMIC

Try the snowy Alpine demo offline, then choose a local video or a public YouTube link. You can still freeze the picture while keeping the sound on.

- The player, focus helper, YouTube resolver and update checks run in separate Bubblewrap and seccomp sandboxes. Local playback accepts one read-only file and blocks direct IP connections.
- Hearth resolves YouTube streams separately and disables mpv’s built-in YouTube hook.
- **Check for updates** offers Hearth, yt-dlp + Deno and system packages. The two optional tools are verified and tested together before activation. APT remains responsible for system libraries.
- **Diagnostics → Self-test** checks the sandbox, demo decoding and player settings offline.

Install **Hearth-1.0.2-amd64.deb** on Pop!_OS with COSMIC and Wayland. The upgrade keeps your preferences and leaves the previous Python environment unused. Confirm the new YouTube setup once. If your system blocks Bubblewrap, playback stops with an error. [English instructions](https://github.com/LabDeutschland/Hearth/blob/v1.0.2/README.md)

## Deutsch

Hearth spielt lokale Videos und YouTube-Streams jetzt in getrennten Sandboxes ab. Bei lokaler Wiedergabe kann der Player keine direkten IP-Verbindungen öffnen. Unter **Nach Updates suchen** findest du Hearth, yt-dlp und Deno sowie die Systempakete. Die beiden YouTube-Tools werden erst gemeinsam aktiviert, wenn alle Prüfungen bestanden sind.

Installiere das **DEB-Paket für amd64** und starte **Diagnose → Selbsttest**. Sprache, Autopause und letztes Video bleiben erhalten. Bestätige beim ersten YouTube-Start die neue Einrichtung. Die alte Python-Umgebung bleibt ungenutzt. [Deutsche Anleitung](https://github.com/LabDeutschland/Hearth/blob/v1.0.2/README.de.md)
