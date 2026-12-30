#!/bin/bash
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
ACTION="${1:-up}"
SOUND_FILE="/usr/local/share/sounds/edison-vol-pop.wav"
[ ! -f "$SOUND_FILE" ] && SOUND_FILE="/usr/share/sounds/freedesktop/stereo/audio-volume-change.oga"

ensure_speakers_default() {
  local def_line spk_id
  def_line=$(wpctl status 2>/dev/null | awk "/Sinks:/,/Sources:/" | grep "\*" | head -n1)
  if echo "$def_line" | grep -qiE "Graphics|HDMI|Display"; then
    spk_id=$(wpctl status 2>/dev/null | awk "/Sinks:/,/Sources:/" | grep -iE "Audio Interno|Speakers|Built-in" | head -n1 | grep -oE "[0-9]+" | head -n1)
    [ -n "$spk_id" ] && wpctl set-default "$spk_id" 2>/dev/null || true
  fi
}

play_vol_sound() {
  [ -f "$SOUND_FILE" ] || return 0
  # Debounce rapid repeats (>= 75ms between pops)
  local now_ms last_ms=0 ts_file="/tmp/edison_vol_snd.ms"
  now_ms=$(date +%s%3N 2>/dev/null || echo 0)
  [ -f "$ts_file" ] && last_ms=$(cat "$ts_file" 2>/dev/null || echo 0)
  if [ $((now_ms - last_ms)) -ge 75 ]; then
    echo "$now_ms" > "$ts_file" 2>/dev/null || true
    if command -v pw-play >/dev/null 2>&1; then
      (pw-play --volume=0.85 "$SOUND_FILE" >/dev/null 2>&1 &)
    elif command -v aplay >/dev/null 2>&1; then
      (aplay -q "$SOUND_FILE" >/dev/null 2>&1 &)
    fi
  fi
}

if command -v wpctl >/dev/null 2>&1; then
  ensure_speakers_default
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
      ensure_speakers_default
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
