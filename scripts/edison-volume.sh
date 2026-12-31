#!/bin/bash
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
ACTION="${1:-up}"
SOUND_FILE="/usr/local/share/sounds/edison-vol-pop.wav"
[ ! -f "$SOUND_FILE" ] && SOUND_FILE="/usr/share/sounds/freedesktop/stereo/audio-volume-change.oga"

ensure_sane_default() {
  # Respect WirePlumber priority routing (Bluetooth A2DP > Internal Speakers > HDMI).
  # Never pin internal speakers over a connected Bluetooth audio sink!
  local sinks def_line bt_id spk_id
  sinks=$(wpctl status 2>/dev/null | awk '/Sinks:/,/Sources:/')
  bt_id=$(echo "$sinks" | grep -iE "bluez|bluetooth|JBL|Headset|Headphone|A2DP" | head -n1 | grep -oE "[0-9]+" | head -n1)
  def_line=$(echo "$sinks" | grep '\*' | head -n1)

  # If default is HDMI/Display (never wanted on tablet speakers), clear any bad pin
  if echo "$def_line" | grep -qiE "Graphics|HDMI|Display"; then
    if [ -n "$bt_id" ]; then
      wpctl set-default "$bt_id" 2>/dev/null || true
    else
      spk_id=$(echo "$sinks" | grep -iE "Audio Interno|Speakers|Built-in" | head -n1 | grep -oE "[0-9]+" | head -n1)
      [ -n "$spk_id" ] && wpctl set-default "$spk_id" 2>/dev/null || true
    fi
  fi
}

play_vol_sound() {
  [ -f "$SOUND_FILE" ] || return 0
  local now_ms last_ms=0 ts_file="/tmp/edison_vol_snd.ms"
  now_ms=$(date +%s%3N 2>/dev/null || echo 0)
  [ -f "$ts_file" ] && last_ms=$(cat "$ts_file" 2>/dev/null || echo 0)
  if [ $((now_ms - last_ms)) -ge 90 ]; then
    echo "$now_ms" > "$ts_file" 2>/dev/null || true
    # Cleanly stop previous feedback sound via PID file (never pkill -f!)
    local pid_file="/tmp/edison_vol_snd.pid"
    if [ -f "$pid_file" ]; then
      local old_pid
      old_pid=$(cat "$pid_file" 2>/dev/null || true)
      [ -n "$old_pid" ] && kill "$old_pid" 2>/dev/null || true
    fi
    if command -v pw-play >/dev/null 2>&1; then
      (timeout 1.5 pw-play --volume=0.80 "$SOUND_FILE" >/dev/null 2>&1 & echo $! > "$pid_file") &
    elif command -v aplay >/dev/null 2>&1; then
      (timeout 1.5 aplay -q "$SOUND_FILE" >/dev/null 2>&1 & echo $! > "$pid_file") &
    fi
  fi
}

if command -v wpctl >/dev/null 2>&1; then
  ensure_sane_default
  case "$ACTION" in
    up)
      wpctl set-mute @DEFAULT_AUDIO_SINK@ 0 2>/dev/null || true
      wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 5%+ 2>/dev/null || true
      play_vol_sound
      ;;
    down)
      wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%- 2>/dev/null || true
      play_vol_sound
      ;;
    mute)
      wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle 2>/dev/null || true
      ;;
    pop)
      play_vol_sound
      ;;
    init)
      # Clear stale pinned speaker default so WirePlumber auto-switches to Bluetooth A2DP
      rm -f "$HOME/.local/state/wireplumber/default-nodes" 2>/dev/null || true
      ensure_sane_default
      ;;
  esac
else
  case "$ACTION" in
    up)   amixer sset Master 5%+ unmute >/dev/null 2>&1 || true; play_vol_sound ;;
    down) amixer sset Master 5%- >/dev/null 2>&1 || true; play_vol_sound ;;
    mute) amixer sset Master toggle >/dev/null 2>&1 || true ;;
    pop)  play_vol_sound ;;
  esac
fi
