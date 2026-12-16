#!/bin/bash
set -eu
mkdir -p build
for f in engine/proto/*.xml "${PROTOCOLS:-/usr/share/wayland-protocols}/stable/xdg-shell/xdg-shell.xml"; do
 b=build/$(basename "$f" .xml)
 wayland-scanner private-code "$f" "$b.c"
 wayland-scanner client-header "$f" "$b-client-protocol.h"
done
gcc -D_FORTIFY_SOURCE=2 -fstack-protector-strong -fPIE -pie -Wl,-z,relro,-z,now,-z,noexecstack -O2 -pthread -Ibuild -Iengine/inc engine/src/{main,glad,cflogprinter}.c build/*.c -o build/player -l:libmpv.so.2 -l:libwayland-client.so.0 -l:libwayland-egl.so.1 -l:libEGL.so.1 -ldl -Wl,--allow-shlib-undefined

mkdir -p build/focus
xml=focus/cosmic-toplevel-info-unstable-v1.xml
wayland-scanner client-header "$xml" build/focus/cosmic.h
wayland-scanner private-code "$xml" build/focus/cosmic.c
gcc -D_FORTIFY_SOURCE=2 -fstack-protector-strong -fPIE -pie -Wl,-z,relro,-z,now,-z,noexecstack -Wall -Werror=incompatible-pointer-types -O2 -Ibuild -Ibuild/focus focus/focus.c build/focus/cosmic.c \
  build/wlr-foreign-toplevel-management-unstable-v1.c -o build/focus-monitor -l:libwayland-client.so.0
