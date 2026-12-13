#!/bin/bash
set -eu
bash compile.sh
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
chmod 755 "$d"
mkdir -p "$d/DEBIAN"
cat > "$d/DEBIAN/control" <<'EOF'
Package: hearth-wallpaper
Version: 0.1.0-1
Architecture: amd64
Section: video
Priority: optional
Maintainer: Hearth Project <368556836+LabDeutschland@users.noreply.github.com>
Depends: python3, python3-venv, python3-gi, gir1.2-gtk-3.0, libmpv2, libegl1, libwayland-client0, libwayland-egl1, libc6 (>= 2.38)
Recommends: libegl-mesa0, libgl1-mesa-dri
Description: Hearth - Video-Hintergrund mit Ton fuer COSMIC
 GTK controller and modified mpvpaper for Wayland layer shell.
EOF
install -Dm755 build/player "$d/usr/lib/hearth/player"
install -Dm755 hearth.py "$d/usr/lib/hearth/hearth.py"
install -m644 alpine.* "$d/usr/lib/hearth/"
mkdir -p "$d/usr/bin"
ln -s ../lib/hearth/hearth.py "$d/usr/bin/hearth"
install -Dm644 hearth.desktop "$d/usr/share/applications/hearth.desktop"
install -Dm644 hearth.svg "$d/usr/share/icons/hicolor/scalable/apps/hearth.svg"
install -Dm644 engine/LICENSE "$d/usr/share/doc/hearth-wallpaper/copyright"
install -m644 README.md "$d/usr/share/doc/hearth-wallpaper/"
dpkg-deb --root-owner-group -Zxz --build "$d" ../Hearth-0.1.0-amd64.deb
