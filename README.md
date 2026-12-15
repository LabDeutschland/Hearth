# Hearth 1.0.0

[Deutsch](README.de.md) · [Releases](https://github.com/LabDeutschland/Hearth/releases) · [Report a problem](https://github.com/LabDeutschland/Hearth/issues)

Play a local video or a public YouTube video with ambient sound behind your COSMIC desktop. Hearth uses the Wayland background layer and lets mouse clicks pass through to the desktop.

![Alpine Evening, a still from the included snow and wind demo](alpine.png)

## First run

For Pop!_OS 24.04 with COSMIC and Wayland on amd64. The app starts in **English**. Select **Deutsch** or **English** using the flag buttons at the top. Your selection applies immediately, even while paused. The desktop's own file picker and raw logs may follow your system language.

This build upgrades the existing hearth-wallpaper package. Close Hearth before installing. The YouTube environment from 0.1.0 stays in place.

From the directory containing the package, run

```sh
sudo apt install ./Hearth-1.0.0-amd64.deb
```

Open **Hearth** and select **Play demo** to play the included 12-second loop. Minimize the window to keep it playing. **Stop** or closing the window restores your usual wallpaper.

Select **File…** for a local video, or paste a public YouTube link and choose **Start wallpaper**. Volume changes apply immediately. Restart playback to apply loop, resolution or rendering changes. All screens show the same cropped video.

## Remembering the last video

Hearth stores only your chosen language and the last video that started successfully in `$XDG_CONFIG_HOME/hearth/settings.json` (normally `~/.config/hearth/settings.json`). Local videos are remembered by path. For YouTube, only the canonical video link is saved. The built-in demo and failed starts leave the saved source intact.

The next launch restores the entry without starting playback, opening a stream or resuming a timestamp. Click **Start wallpaper** when ready. The clear icon at the end of the entry removes the stored video without deleting the local file or stopping playback.

## YouTube and privacy

Local playback works offline. On first use of YouTube, Hearth asks permission to install yt-dlp, Deno and their dependencies from PyPI into `~/.local/share/hearth/youtube`. These packages are downloaded at setup time and may change independently of Hearth. Playback contacts online services. Hearth does not import browser cookies. Use **Diagnostics** to update the helpers. YouTube may restrict playback.

## Troubleshooting

- Black video with working audio? Stop playback, enable **Software mode** and start again. CPU use may increase.
- The player keeps running behind maximized windows. There is no automatic pause or autostart in this version.
- When reporting issues, include your desktop version, GPU and whether the demo works. Remove private URLs and paths from diagnostic output.

Remove Hearth with `sudo apt remove hearth-wallpaper`. The optional YouTube environment and settings stay in your home directory until you remove them.

## Build and test

On amd64, from the project root, run the following commands. The package is written one directory above the source tree.

```sh
sudo apt install gcc dpkg-dev libmpv-dev libegl-dev libwayland-dev libwayland-bin wayland-protocols python3-gi gir1.2-gtk-3.0 librsvg2-common
bash package.sh
/usr/bin/python3 test_hearth.py -v
/usr/bin/python3 smoke.py
```

The controller tests use stand-ins for the playback subprocess. GTK tests require a display. The smoke test checks URL handling and media decoding. Desktop integration and sound output need a real session. To regenerate the included demo, run `python3 scene.py` with Pillow and FFmpeg installed.

## Credits and license

Maintained by [LabDeutschland](https://github.com/LabDeutschland). Hearth is distributed under [GPL version 3](LICENSE). The player includes [mpvpaper by GhostNaN and contributors](https://github.com/GhostNaN/mpvpaper/tree/fc5ed285d657c31fbd063b854884ea00e72d2d51). Hearth modified `engine/src/main.c` on 2026-12-13 to isolate options, handle load errors and communicate with the GTK controller over pipes. Launch the controller instead of invoking the embedded player directly. Bundled third-party files retain their own notices.
