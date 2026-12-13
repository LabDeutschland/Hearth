# Hearth

[Deutsch](README.de.md) · [Releases](https://github.com/LabDeutschland/Hearth/releases) · [Report a problem](https://github.com/LabDeutschland/Hearth/issues)

Play a local video or a public YouTube video with ambient sound behind your COSMIC desktop. Hearth uses the Wayland background layer and lets mouse clicks pass through to the desktop.

![Alpine Evening, a still from the included snow and wind demo](alpine.png)

## First run

Hearth 0.1.0 is a **public beta** with a German interface. Tested on Pop!_OS 24.04 with COSMIC, Wayland and NVIDIA graphics on one PC.

Download the amd64 package and SHA256SUMS from the same release. From the download directory, verify the package before installing it.

```sh
sha256sum --check --ignore-missing SHA256SUMS
sudo apt install ./Hearth-0.1.0-amd64.deb
```

Open **Hearth** and select **Testfilm starten** to play the included 12-second loop. Minimize the window to keep it playing. **Stopp** or closing the window restores your usual wallpaper.

Select **Datei …** for a local video, or paste a public YouTube link and choose **Hintergrund starten**. Volume changes apply immediately. Restart playback to apply loop, resolution or rendering changes. All screens show the same cropped video.

## YouTube and privacy

Local playback works offline. On first use of YouTube, Hearth asks permission to install yt-dlp, Deno and their dependencies from PyPI into `~/.local/share/hearth/youtube`. These packages are downloaded at setup time and may change independently of Hearth. Playback contacts online services. Hearth does not import browser cookies. Use **Diagnose** to update the helpers. YouTube may restrict playback.

## Troubleshooting

- Black video with working audio? Stop playback, enable **Softwaremodus** and start again. CPU use may increase.
- The player keeps running behind maximized windows. There is no automatic pause or autostart in this version.
- When reporting issues, include your desktop version, GPU and whether the demo works. Remove private URLs and paths from diagnostic output.

Remove Hearth with `sudo apt remove hearth-wallpaper`. The optional YouTube environment stays in your home directory until you remove it.

## Build and test

On amd64, from the project root, run the following commands. The package is written one directory above the source tree.

```sh
sudo apt install gcc dpkg-dev libmpv-dev libegl-dev libwayland-dev libwayland-bin wayland-protocols python3-gi gir1.2-gtk-3.0
bash package.sh
/usr/bin/python3 smoke.py
```

The smoke test checks URL handling and media decoding. Desktop integration and sound output need a real session. To regenerate the included demo, run `python3 scene.py` with Pillow and FFmpeg installed.

## Credits and license

Maintained by [LabDeutschland](https://github.com/LabDeutschland). Hearth is distributed under [GPL version 3](LICENSE). The player includes [mpvpaper by GhostNaN and contributors](https://github.com/GhostNaN/mpvpaper/tree/fc5ed285d657c31fbd063b854884ea00e72d2d51). Hearth modified `engine/src/main.c` on 2026-12-13 to isolate options, handle load errors and communicate with the GTK controller over pipes. Launch the controller instead of invoking the embedded player directly. Bundled third-party files retain their own notices.
