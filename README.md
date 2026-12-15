![Hearth — a warm cabin beneath a snowy mountain sky](docs/hearth.svg)

# Live wallpapers with sound for COSMIC

**[Download Hearth 1.0.1 (.deb, amd64)](https://github.com/LabDeutschland/Hearth/releases/download/v1.0.1/Hearth-1.0.1-amd64.deb)** · [Latest release](https://github.com/LabDeutschland/Hearth/releases/latest) · [Deutsch](README.de.md)

Hearth plays **YouTube videos and local files** behind your icons and dock on the COSMIC desktop. You can still click the desktop, open folders and use the dock while the video plays.

It started with a ten-hour YouTube fireplace. I wanted snow falling on my Pop!_OS desktop and the sound of a crackling fire while I worked. With Hearth you can even freeze the picture when you open another app and keep the fire crackling.

## Install on Pop!_OS

Hearth is free and open source. It runs on **Linux with COSMIC and Wayland**. The installer and in-app updater use amd64 (x86-64) Debian packages.

- **Pop!_OS 24.04 LTS** — the original version was tested with COSMIC and NVIDIA.
- **Pop!_OS 26.04 LTS** — expected to work, still awaiting a compatibility test.
- **COSMIC on another distribution** — see [Build and test](#build-and-test). Playback requires Wayland layer-shell support.

Close Hearth if it's running. Save the [package](https://github.com/LabDeutschland/Hearth/releases/download/v1.0.1/Hearth-1.0.1-amd64.deb) and [SHA256SUMS](https://github.com/LabDeutschland/Hearth/releases/download/v1.0.1/SHA256SUMS) in the same folder. Open a terminal there and run

```sh
sha256sum --check SHA256SUMS && sudo apt install ./Hearth-1.0.1-amd64.deb
```

Upgrading from 1.0.0? Use the same command. Your language, last video and YouTube setup carry over.

## Try a wallpaper

<img align="right" width="36%" src="docs/hearth-en.png" alt="Hearth 1.0.1 in English with the Alpine evening demo, volume slider and separate video and audio controls">

1. Open **Hearth** and click **Play demo**. The included [Alpine evening clip](alpine.mp4) is a 12-second loop with falling snow and wind. It works offline.
2. Choose **File…** for a local video or paste a public YouTube link. Click **Start wallpaper**.
3. **Minimize** Hearth to keep playing. Click **Stop** or close the window to bring back your usual wallpaper.

Adjust the volume independently of other apps. Volume and auto-pause changes take effect immediately. Restart playback after changing the loop, quality or software mode.

Local files can be MP4, MKV, WebM, MOV or M4V. YouTube quality goes up to **4K (2160p)** when available. Hearth uses hardware decoding when supported and crops the same video to fill each display.

English is the default. Use the flags to switch between **English** and **Deutsch** at any time.

<br clear="both">

## Auto-pause

What should happen when you switch to another app? Choose **Video** and **Audio** separately. Both start at **No**. Even a small window counts if it has focus. Hearth's own window doesn't trigger auto-pause.

| Video | Audio | When another app has focus |
| --- | --- | --- |
| No | No | The wallpaper keeps playing with sound. |
| Yes | No | The picture freezes. Sound and playback time continue. |
| No | Yes | The video keeps playing silently. |
| Yes | Yes | Picture, sound and playback time pause together. |

Return to Hearth or the desktop to restore playback. A manual pause stays in effect until you click **Resume**. Freezing only the picture can still use the video decoder. Turn on both switches for a full pause across all displays.

## Privacy and updates

Hearth has no telemetry. The demo and local files work offline. Hearth leaves your COSMIC wallpaper settings alone.

<details>
<summary>What does Hearth remember?</summary>

Hearth saves the language, both auto-pause switches and the last successfully started video in `$XDG_CONFIG_HOME/hearth/settings.json` (usually `~/.config/hearth/settings.json`). It stores the local path or a YouTube link stripped of extra parameters. The demo and failed starts leave the saved source intact.

The next launch restores the entry. Playback starts from the beginning when you click **Start wallpaper**. Use the clear icon in the entry to forget the source. Your file and current playback are unaffected.

</details>

<details>
<summary>What happens when I use YouTube?</summary>

On first use, Hearth asks permission to install yt-dlp, Deno and their dependencies from PyPI into `~/.local/share/hearth/youtube`. These packages can change independently of Hearth. Streaming contacts online services. Hearth doesn't import browser cookies. YouTube may restrict access to some videos.

</details>

<details>
<summary>How does Hearth detect the active window?</summary>

During playback with auto-pause enabled, a local helper checks application IDs and focus states using the COSMIC or wlr toplevel protocol. It discards window titles and sends only a yes/no result to Hearth. If neither protocol is available, Hearth shows a warning. Manual controls still work.

</details>

<details>
<summary>How do I update Hearth?</summary>

From 1.0.1 onward, **Check for updates** contacts [GitHub Releases](https://github.com/LabDeutschland/Hearth/releases) on request. For a newer stable version, you can download the amd64 package. Hearth checks the release URL, byte count and SHA-256 digest, then the Debian package name, architecture and version. The checksum comes from GitHub. Hearth doesn't check a separate publisher signature.

After confirmation, Hearth opens the package in COSMIC Store or the system's default .deb handler and closes. Approve the installation there and reopen Hearth. If an archive viewer opens, use your package installer to open the file in `$XDG_CACHE_HOME/hearth/updates/` (usually `~/.cache/hearth/updates/`).

</details>

## Troubleshooting

- **Black screen with sound?** Stop playback, enable **Software mode** and start again. CPU use may increase.
- **YouTube stopped working?** Update the YouTube helpers in **Diagnostics** and try the offline demo to check local playback.
- **Testing auto-pause?** Start the demo, enable both switches and focus a text editor. Return to Hearth to resume.
- **Uninstalling?** Run `sudo apt remove hearth-wallpaper`. Settings and the optional YouTube environment stay in your home directory.

[Report a problem](https://github.com/LabDeutschland/Hearth/issues) with your distribution, COSMIC version, GPU and whether the demo works. Please remove private paths and URLs from logs before sharing them.

## Build and test

Hearth pairs a Python/GTK 3 controller with a modified mpvpaper player. The player uses libmpv and Wayland's background layer so mouse clicks reach the desktop.

On amd64, from the project root, run the following commands. The package is written one directory above the source tree.

```sh
sudo apt install gcc dpkg-dev libmpv-dev libegl-dev libwayland-dev libwayland-bin wayland-protocols python3-gi gir1.2-gtk-3.0 librsvg2-common
bash package.sh
/usr/bin/python3 -m unittest -v
/usr/bin/python3 smoke.py
```

The controller tests use stand-ins for the playback subprocess and update service. GTK tests require a display. The smoke test checks URL handling and media decoding. Desktop integration and sound output need a real session. To regenerate the included demo, run `python3 scene.py` with Pillow and FFmpeg installed.

## Credits and license

Maintained by [LabDeutschland](https://github.com/LabDeutschland). Hearth is distributed under [GPL version 3](LICENSE). The player includes [mpvpaper by GhostNaN and contributors](https://github.com/GhostNaN/mpvpaper/tree/fc5ed285d657c31fbd063b854884ea00e72d2d51). Hearth modified `engine/src/main.c` on 2026-12-13 to isolate options, handle load errors and communicate with the GTK controller over pipes. The 2026-12-15 changes add frame holding, mute and combined pause control in `engine/src/main.c` and `engine/inc/hearth-mode.h`. The [COSMIC protocol](https://github.com/pop-os/cosmic-protocols) and wlr protocol XML files include their copyright and permission notices. Launch the controller instead of invoking the embedded player directly. Bundled third-party files retain their own notices.
