#!/bin/bash
# Ephemeral headless display and audio for the hosted CI runner.
set -euo pipefail
export XDG_RUNTIME_DIR="$(mktemp -d)"
export WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_HEADLESS_OUTPUTS=1
export WLR_LIBINPUT_NO_DEVICES=1 LIBGL_ALWAYS_SOFTWARE=1
pulseaudio --start --exit-idle-time=-1
sway -c /dev/null >"$XDG_RUNTIME_DIR/sway.log" 2>&1 &
compositor=$!
cleanup() {
  kill "$compositor" 2>/dev/null || true
  pulseaudio -k || true
  rm -rf "$XDG_RUNTIME_DIR"
}
trap cleanup EXIT
for n in {1..100}; do
  for s in "$XDG_RUNTIME_DIR"/wayland-*; do
    if [[ -S "$s" ]]; then
      export WAYLAND_DISPLAY="$(basename "$s")"
      /usr/bin/python3 wayland_smoke.py
      exit
    fi
  done
  sleep .1
done
cat "$XDG_RUNTIME_DIR/sway.log"
exit 1
