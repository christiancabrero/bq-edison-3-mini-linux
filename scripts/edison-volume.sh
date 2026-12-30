#!/bin/bash
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
ACTION="${1:-up}"

ensure_speakers_default() {
  local def_line spk_id
  def_line=$(wpctl status 2>/dev/null | awk "/Sinks:/,/Sources:/" | grep "\*" | head -n1)
  if echo "$def_line" | grep -qiE "Graphics|HDMI|Display"; then
    spk_id=$(wpctl status 2>/dev/null | awk "/Sinks:/,/Sources:/" | grep -iE "Audio Interno|Speakers|Built-in" | head -n1 | grep -oE "[0-9]+" | head -n1)
    [ -n "$spk_id" ] && wpctl set-default "$spk_id" 2>/dev/null || true
  fi
}

if command -v wpctl >/dev/null 2>&1; then
  ensure_speakers_default
  case "$ACTION" in
    up)
      wpctl set-mute @DEFAULT_AUDIO_SINK@ 0 2>/dev/null || true
      wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 5%+ 2>/dev/null || true
      ;;
    down)
      wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%- 2>/dev/null || true
      ;;
    mute)
      wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle 2>/dev/null || true
      ;;
    init)
      ensure_speakers_default
      ;;
  esac
else
  case "$ACTION" in
    up)   amixer sset Master 5%+ unmute >/dev/null 2>&1 || true ;;
    down) amixer sset Master 5%- >/dev/null 2>&1 || true ;;
    mute) amixer sset Master toggle >/dev/null 2>&1 || true ;;
  esac
fi
