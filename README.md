# Hearth 1.0.1

[Deutsch](README.de.md) · [Releases](https://github.com/LabDeutschland/Hearth/releases) · [Report a problem](https://github.com/LabDeutschland/Hearth/issues)

Play a local video or a public YouTube video with ambient sound behind your COSMIC desktop. Hearth uses the Wayland background layer and lets mouse clicks pass through to the desktop.

![Alpine Evening, a still from the included snow and wind demo](alpine.png)

## First run

For Pop!_OS 24.04 with COSMIC and Wayland on amd64. The app starts in **English**. Select **Deutsch** or **English** using the flag buttons at the top. Your selection applies immediately, even while paused. The desktop's own file picker and raw logs may follow your system language.

This build upgrades the existing hearth-wallpaper package. Close Hearth before installing. The existing YouTube environment, preferred language and last video stay in place.

From the directory containing the package, run

```sh
sudo apt install ./Hearth-1.0.1-amd64.deb
```

Open **Hearth** and select **Play demo** to play the included 12-second loop. Minimize the window to keep it playing. **Stop** or closing the window restores your usual wallpaper.

Select **File…** for a local video, or paste a public YouTube link and choose **Start wallpaper**. Volume changes apply immediately. Restart playback to apply loop, resolution or rendering changes. All screens show the same cropped video.

## Auto-pause

**Video** and **Audio** both start at **No**. Each button switches between Yes and No and takes effect immediately. The settings apply to all displays together. A focused window from another app triggers the selected behavior, even when it covers only part of the screen.

| Video | Audio | When another app has focus |
| --- | --- | --- |
| No | No | The wallpaper keeps playing with sound. |
| Yes | No | The picture freezes. Sound and playback time continue. |
| No | Yes | The video keeps playing silently. |
| Yes | Yes | Picture, sound and playback time pause together. |

Returning to Hearth or the desktop restores normal playback. A manual pause stays in effect until you click **Resume**. With only one option selected, picture and audio rejoin at the current position. Freezing the picture can still require video decoding. For a full pause, select both options.

While playback and at least one switch are active, a helper observes COSMIC toplevel events (or the wlr equivalent). It reads app IDs and focus states locally. It discards window titles and sends only a yes/no result to Hearth. If neither protocol is available, Hearth displays a warning and leaves manual playback available.

## Updates

Click **Check for updates** to contact the [Hearth releases](https://github.com/LabDeutschland/Hearth/releases) on GitHub. Hearth checks on request only. If a newer stable version is available, you can download the amd64 package. Hearth checks the release URL, byte count and GitHub SHA-256 digest, then checks the Debian package name, architecture and version. The checksum comes from GitHub and is not an independent publisher signature.

After confirmation, Hearth opens the package in COSMIC Store or the system's default .deb handler and closes. Approve the installation there and reopen Hearth. The verified package is saved in `$XDG_CACHE_HOME/hearth/updates/` (usually `~/.cache/hearth/updates/`). If your default handler is an archive viewer, open the package with your package installer.

## Remembering the last video

Hearth stores your chosen language, both auto-pause settings and the last video that started successfully in `$XDG_CONFIG_HOME/hearth/settings.json` (normally `~/.config/hearth/settings.json`). Local videos are remembered by path. For YouTube, only the canonical video link is saved. The built-in demo and failed starts leave the saved source intact.

The next launch restores the entry without starting playback, opening a stream or resuming a timestamp. Click **Start wallpaper** when ready. The clear icon at the end of the entry removes the stored video without deleting the local file or stopping playback.

## YouTube and privacy

Local playback works offline. On first use of YouTube, Hearth asks permission to install yt-dlp, Deno and their dependencies from PyPI into `~/.local/share/hearth/youtube`. These packages are downloaded at setup time and may change independently of Hearth. Playback contacts online services. Hearth does not import browser cookies. Use **Diagnostics** to update the helpers. YouTube may restrict playback.

## Troubleshooting

- Black video with working audio? Stop playback, enable **Software mode** and start again. CPU use may increase.
- To check auto-pause, start the demo, enable both switches and focus a text editor. Return to Hearth to resume playback.
- When reporting issues, include your desktop version, GPU and whether the demo works. Remove private URLs and paths from diagnostic output.

Remove Hearth with `sudo apt remove hearth-wallpaper`. The optional YouTube environment and settings stay in your home directory until you remove them.

## Build and test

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
