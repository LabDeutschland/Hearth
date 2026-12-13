#!/bin/bash
set -eu
mkdir -p build
for f in engine/proto/*.xml "${PROTOCOLS:-/usr/share/wayland-protocols}/stable/xdg-shell/xdg-shell.xml"; do
 b=build/$(basename "$f" .xml)
 wayland-scanner private-code "$f" "$b.c"
 wayland-scanner client-header "$f" "$b-client-protocol.h"
done
gcc -O2 -pthread -Ibuild -Iengine/inc engine/src/{main,glad,cflogprinter}.c build/*.c -o build/player -l:libmpv.so.2 -l:libwayland-client.so.0 -l:libwayland-egl.so.1 -l:libEGL.so.1 -ldl -Wl,--allow-shlib-undefined
