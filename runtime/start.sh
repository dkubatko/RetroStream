#!/bin/bash
set -eu
umask 077
export -n RETROSTREAM_USER RETROSTREAM_PASSWORD PROWLARR_API_KEY
mkdir -p "$XDG_RUNTIME_DIR" "$HOME"/.config/{sunshine,retroarch} "$HOME"/{saves,states,bios}
# Xvfb can leave a stale lock after a container restart.
rm -f /tmp/.X99-lock /tmp/.X11-unix/X99
Xvfb :99 -screen 0 1280x720x24 -nolisten tcp -noreset &
for i in {1..50}; do xdpyinfo >/dev/null 2>&1 && break; sleep .1; done
xdpyinfo >/dev/null
openbox &
pulseaudio --start --exit-idle-time=-1 --load="module-null-sink sink_name=retro rate=48000 channels=2"
pactl set-default-sink retro
cp retroarch.cfg "$HOME"/.config/retroarch/retroarch.cfg
python3 library.py
cd "$HOME/.config/sunshine"
cat > sunshine.conf <<'CONFIG'
sunshine_name = RetroStream
capture = x11
encoder = nvenc
minimum_fps_target = 60
audio_sink = retro
gamepad = x360
keyboard = enabled
mouse = enabled
upnp = disabled
system_tray = disabled
origin_web_ui_allowed = pc
CONFIG
if [ ! -s admin ]; then
    head -c 36 /dev/urandom | base64 > admin
fi
if [ ! -s sunshine_state.json ]; then
    sunshine --creds retro "$(cat admin)"
fi
export PREVIOUS_EVENTS="$(echo /dev/input/event*)"
sunshine &
server=$!
python3 /opt/retro/input_bridge.py relay "$server" &
relay=$!
PROWLARR_API_KEY="${PROWLARR_API_KEY:-}" RETROSTREAM_USER="${RETROSTREAM_USER:-admin}" RETROSTREAM_PASSWORD="${RETROSTREAM_PASSWORD:-admin}" python3 /opt/retro/control.py &
web=$!
trap 'kill -TERM "$server" 2>/dev/null || true' TERM INT
wait -n "$server" "$relay" "$web" || true
kill -TERM "$server" "$web" 2>/dev/null || true
wait "$server" 2>/dev/null || true
kill "$relay" 2>/dev/null || true
