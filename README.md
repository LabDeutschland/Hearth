![Hearth — a warm cabin beneath a snowy mountain sky](docs/hearth.svg)

# Live wallpapers with sound for COSMIC

**[Download Hearth 1.0.2 (.deb, amd64)](https://github.com/LabDeutschland/Hearth/releases/download/v1.0.2/Hearth-1.0.2-amd64.deb)** · [Latest release](https://github.com/LabDeutschland/Hearth/releases/latest) · [Deutsch](README.de.md)

Hearth plays **YouTube videos and local files** behind your icons and dock on the COSMIC desktop. You can still click the desktop, open folders and use the dock while the video plays.

It started with a ten-hour YouTube fireplace. I wanted snow falling on my Pop!_OS desktop and the sound of a crackling fire while I worked. With Hearth you can even freeze the picture when you open another app and keep the fire crackling.

## Install on Pop!_OS

Hearth is free and open source. It runs on **Linux with COSMIC and Wayland**. The installer and in-app updater use amd64 (x86-64) Debian packages.

- **Pop!_OS 24.04 LTS** — the original version was tested with COSMIC and NVIDIA.
- **COSMIC on another distribution** — see [Build and test](#build-and-test). Playback requires Wayland layer-shell support.

Close Hearth if it's running. Save the [package](https://github.com/LabDeutschland/Hearth/releases/download/v1.0.2/Hearth-1.0.2-amd64.deb) and [SHA256SUMS](https://github.com/LabDeutschland/Hearth/releases/download/v1.0.2/SHA256SUMS) in the same folder. Open a terminal there and run

```sh
sha256sum --check SHA256SUMS && sudo apt install ./Hearth-1.0.2-amd64.deb
```

**Upgrading from 1.0.0 or 1.0.1** · Your language, auto-pause preferences and last video carry over. Hearth leaves the old Python environment untouched and never runs it. Confirm the new YouTube setup once. Local videos and the demo need no further downloads.

After installing, open **Diagnostics → Self-test** or run `hearth --self-test`. It checks the sandbox, player settings, demo video and audio decoding and any installed YouTube tools offline. Play the demo on your own desktop to check graphics and sound output.

## Try a wallpaper

<img align="right" width="36%" src="docs/hearth-en.png" alt="Hearth in English with the Alpine evening demo, volume slider and separate video and audio controls">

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

The GTK controller saves your preferences. Bubblewrap and seccomp separate playback, focus detection, YouTube resolution, downloads and package checks. During local playback, the player receives the selected file read-only and cannot open direct IPv4 or IPv6 connections. The player still needs Wayland, audio sockets and, depending on the mode, graphics devices. These interfaces remain trust boundaries. If isolation is unavailable, Hearth stops instead of launching an unrestricted player.

**Check for updates** offers three choices. Hearth makes no automatic update requests at startup.

| Component | How it updates |
| --- | --- |
| Hearth | The app checks the stable GitHub release. Your system installer asks for confirmation. |
| yt-dlp + Deno | Hearth verifies and updates the optional pair together. The terminal equivalent is `hearth --update-tools`. |
| System packages | See pending updates for core components in the local APT index. Copy the APT command to update all available system packages, including libmpv, Python, Bubblewrap, GnuPG and libseccomp. Review the list in your terminal. Hearth never collects a password. |

<details>
<summary>What does Hearth remember?</summary>

Hearth saves the language, both auto-pause switches and the last successfully started video in `$XDG_CONFIG_HOME/hearth/settings.json` (usually `~/.config/hearth/settings.json`). It stores the local path or a YouTube link stripped of extra parameters. The demo and failed starts leave the saved source intact.

The next launch restores the entry. Playback starts from the beginning when you click **Start wallpaper**. Use the clear icon in the entry to forget the source. Your file and current playback are unaffected.

</details>

<details>
<summary>What happens when I use YouTube?</summary>

With your approval Hearth downloads yt-dlp and Deno from their official GitHub releases to `~/.local/share/hearth/tools-v2`. It checks file sizes, SHA-256 digests and yt-dlp's signed checksum list. For Deno it compares GitHub's digest with the checksum file from the same release. Both programs must pass an offline version check inside the sandbox before Hearth activates the pair. If GitHub limits API requests, first-time setup can use the versions pinned in the DEB.

Hearth accepts single public YouTube links. A separate yt-dlp sandbox resolves the streams. The player receives validated Google Video HTTPS addresses with mpv's YouTube hook disabled. YouTube and its delivery servers can see connection data such as your IP address. Hearth does not import browser cookies. Age-restricted, private and region-locked videos may fail.

</details>

<details>
<summary>How does Hearth detect the active window?</summary>

During playback with auto-pause enabled, a local helper checks application IDs and focus states using the COSMIC or wlr toplevel protocol. It discards window titles and sends only a yes/no result to Hearth. If neither protocol is available, Hearth shows a warning. Manual controls still work.

</details>

<details>
<summary>How do I update Hearth?</summary>

Choose **Check for updates → Hearth**. Hearth checks the download URL, size and SHA-256 against GitHub metadata and `SHA256SUMS`. It inspects the package name, architecture and version in an offline sandbox. The updater trusts GitHub and the project account. With a recent GitHub CLI you can also verify the build provenance.

```sh
gh attestation verify Hearth-1.0.2-amd64.deb --repo LabDeutschland/Hearth
```

After confirmation, Hearth opens the package in COSMIC Store or the system's default .deb handler and closes. Approve the installation there and reopen Hearth. If an archive viewer opens, use your package installer to open the file in `$XDG_CACHE_HOME/hearth/updates/` (usually `~/.cache/hearth/updates/`).

</details>

## Troubleshooting

- **Self-test failed?** Check for system updates and make sure your distribution supports Bubblewrap and unprivileged user namespaces. Keep AppArmor and system security protections enabled.

- **Black screen with sound?** Stop playback, enable **Software mode** and start again. CPU use may increase.
- **YouTube stopped working?** Update the YouTube helpers in **Diagnostics** and try the offline demo to check local playback.
- **Testing auto-pause?** Start the demo, enable both switches and focus a text editor. Return to Hearth to resume.
- **Uninstalling?** Run `sudo apt remove hearth-wallpaper`. Settings and the optional YouTube environment stay in your home directory.

[Report a problem](https://github.com/LabDeutschland/Hearth/issues) with your distribution, COSMIC version, GPU and whether the demo works. Please remove private paths and URLs from logs before sharing them.

## Build and test

Hearth pairs a Python/GTK 3 controller with a modified mpvpaper player. The player uses libmpv and Wayland's background layer so mouse clicks reach the desktop.

On amd64, from the project root, run the following commands. The package is written one directory above the source tree.

```sh
sudo apt install gcc dpkg-dev libmpv-dev libegl-dev libwayland-dev libwayland-bin wayland-protocols python3-gi gir1.2-gtk-3.0 librsvg2-common bubblewrap libseccomp2 gpgv ca-certificates
bash package.sh
/usr/bin/python3 -m unittest -v
/usr/bin/python3 smoke.py
```

The GTK tests require a display. `smoke.py` exercises the compiled player offline. `/usr/bin/python3 verify_tools.py` downloads the official tools to a temporary directory for an integration test. The Wayland test with virtual audio is designed for an isolated CI runner. Check COSMIC and GPU compatibility on your target system. Regenerating the demo with `scene.py` requires Pillow and FFmpeg.

## Credits and license

Maintained by [LabDeutschland](https://github.com/LabDeutschland). Hearth is distributed under [GPL version 3](LICENSE). The player includes [mpvpaper by GhostNaN and contributors](https://github.com/GhostNaN/mpvpaper/tree/fc5ed285d657c31fbd063b854884ea00e72d2d51). Hearth modified `engine/src/main.c` on 2026-12-13 to isolate options, handle load errors and communicate with the GTK controller over pipes. The 2026-12-15 changes add frame holding, mute and combined pause control in `engine/src/main.c` and `engine/inc/hearth-mode.h`. The [COSMIC protocol](https://github.com/pop-os/cosmic-protocols) and wlr protocol XML files include their copyright and permission notices. Launch the controller instead of invoking the embedded player directly. Bundled third-party files retain their own notices. On 2026-12-16 Hearth replaced arbitrary option parsing with fixed playback modes and removed process lookups and duplicate window monitoring from the player. The [yt-dlp public key](https://github.com/yt-dlp/yt-dlp/blob/2026.12.12/public.key) ships as `yt-dlp.asc`.
