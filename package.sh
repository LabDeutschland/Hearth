#!/bin/bash
set -eu
bash compile.sh
/usr/bin/python3 artwork.py
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
chmod 755 "$d"
mkdir -p "$d/DEBIAN"
cat > "$d/DEBIAN/control" <<'EOF'
Package: hearth-wallpaper
Version: 1.0.2-1
Architecture: amd64
Section: video
Priority: optional
Maintainer: Hearth Project <368556836+LabDeutschland@users.noreply.github.com>
Depends: ca-certificates, bubblewrap (>= 0.8.0), libseccomp2 (>= 2.5.0), gpgv | gpg, python3 (>= 3.11), python3-gi, gir1.2-gtk-3.0, libmpv2 (>= 0.37), libegl1, libwayland-client0, libwayland-egl1, libc6 (>= 2.38)
Recommends: libegl-mesa0, libgl1-mesa-dri
Description: Hearth - video wallpapers with sound for COSMIC
 Sandboxed local and YouTube playback with optional verified tools.
 Bilingual GTK controller with a modified mpvpaper player for Wayland.
EOF
install -Dm755 build/player "$d/usr/lib/hearth/player"
install -Dm755 build/focus-monitor "$d/usr/lib/hearth/focus-monitor"
install -Dm755 hearth.py "$d/usr/lib/hearth/hearth.py"
install -m644 alpine.mp4 alpine.png preferences.py strings_hearth.py updater.py autopause.py sandbox.py streams.py releases.py worker.py components.py playback.py yt-dlp.asc bootstrap.json "$d/usr/lib/hearth/"
install -Dm644 build/icons/256x256/apps/hearth.png "$d/usr/lib/hearth/hearth.png"
install -d "$d/usr/lib/hearth/flags"
install -m644 build/flags/{gb,de}.png "$d/usr/lib/hearth/flags/"
mkdir -p "$d/usr/bin"
cat > "$d/usr/bin/hearth" <<'LAUNCHER'
#!/bin/sh
exec /usr/bin/python3 -I -B /usr/lib/hearth/hearth.py "$@"
LAUNCHER
chmod 755 "$d/usr/bin/hearth"
install -Dm644 hearth.desktop "$d/usr/share/applications/hearth.desktop"
install -Dm644 hearth.svg "$d/usr/share/icons/hicolor/scalable/apps/hearth.svg"
cp -r build/icons/* "$d/usr/share/icons/hicolor/"
install -Dm644 engine/LICENSE "$d/usr/share/doc/hearth-wallpaper/copyright"
install -m644 README.md README.de.md focus/cosmic-toplevel-info-unstable-v1.xml engine/proto/wlr-*.xml "$d/usr/share/doc/hearth-wallpaper/"
dpkg-deb --root-owner-group -Zxz --build "$d" ../Hearth-1.0.2-amd64.deb
