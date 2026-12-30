#!/bin/bash
export DISPLAY="${DISPLAY:-:0}"
[ -f /usr/local/lib/edison-i18n/edison-i18n.sh ] && . /usr/local/lib/edison-i18n/edison-i18n.sh

if [ -z "$DBUS_SESSION_BUS_ADDRESS" ]; then
  ICE_PID=$(pgrep -u "$(id -u)" -x icewm-session | head -n1)
  if [ -n "$ICE_PID" ] && [ -r "/proc/$ICE_PID/environ" ]; then
    DBUS_LINE=$(tr "\0" "\n" < "/proc/$ICE_PID/environ" | grep "^DBUS_SESSION_BUS_ADDRESS=" | head -n1)
    [ -n "$DBUS_LINE" ] && export "$DBUS_LINE"
  fi
fi

get_screen_wh() {
  xdotool getdisplaygeometry 2>/dev/null || echo "1280 800"
}

get_mode_schema() {
  read -r SW SH < <(get_screen_wh)
  if [ "${SW:-1280}" -ge "${SH:-800}" ]; then
    echo "org.onboard.window.landscape"
  else
    echo "org.onboard.window.portrait"
  fi
}

ensure_shown() {
  if pgrep -x onboard >/dev/null 2>&1; then
    dbus-send --type=method_call --dest=org.onboard.Onboard \
      /org/onboard/Onboard/Keyboard org.onboard.Onboard.Keyboard.Show 2>/dev/null || true
  else
    setsid onboard </dev/null >/dev/null 2>&1 &
  fi
}

move_live_window() {
  local X="$1" Y="$2" W="$3" H="$4"
  local WID
  WID=$(xdotool search --name "^Onboard$" 2>/dev/null | tail -n1)
  if [ -n "$WID" ]; then
    xdotool windowsize "$WID" "$W" "$H"
    sleep 0.08
    xdotool windowmove "$WID" "$X" "$Y"
  fi
}

apply_pos() {
  local mode="$1"
  read -r SW SH < <(get_screen_wh)
  local SCHEMA
  SCHEMA=$(get_mode_schema)
  local TASKBAR=52
  local MARGIN=12
  local WAS_DOCKED
  WAS_DOCKED=$(gsettings get org.onboard.window docking-enabled 2>/dev/null || echo "false")

  case "$mode" in
    dock-bottom)
      gsettings set org.onboard.window background-transparency 10.0
      gsettings set org.onboard.window transparency 4.0
      gsettings set org.onboard.window docking-enabled true
      gsettings set org.onboard.window docking-edge "bottom"
      gsettings set "$SCHEMA" dock-expand true
      gsettings set "$SCHEMA" dock-height 275
      ensure_shown
      ;;
    dock-transparent)
      gsettings set org.onboard.window background-transparency 95.0
      gsettings set org.onboard.window transparency 35.0
      gsettings set org.onboard.window docking-enabled true
      gsettings set org.onboard.window docking-edge "bottom"
      gsettings set "$SCHEMA" dock-expand true
      gsettings set "$SCHEMA" dock-height 275
      ensure_shown
      ;;
    float-center)
      local W=$((SW * 66 / 100))
      [ "$W" -lt 620 ] && W=$((SW - 40))
      local H=265
      local X=$(( (SW - W) / 2 ))
      local Y=$(( SH - H - TASKBAR - 20 ))
      gsettings set "$SCHEMA" width "$W"
      gsettings set "$SCHEMA" height "$H"
      gsettings set "$SCHEMA" x "$X"
      gsettings set "$SCHEMA" y "$Y"
      gsettings set org.onboard.window docking-enabled false
      ensure_shown
      if [ "$WAS_DOCKED" = "true" ]; then sleep 0.55; else sleep 0.15; fi
      move_live_window "$X" "$Y" "$W" "$H"
      ;;
    corner-bl|corner-br|corner-tl|corner-tr)
      local W=$((SW * 54 / 100))
      [ "$W" -lt 520 ] && W=$((SW - 40))
      local H=235
      local X=$MARGIN
      local Y=$MARGIN
      case "$mode" in
        corner-bl) X=$MARGIN;                Y=$(( SH - H - TASKBAR - MARGIN )) ;;
        corner-br) X=$(( SW - W - MARGIN )); Y=$(( SH - H - TASKBAR - MARGIN )) ;;
        corner-tl) X=$MARGIN;                Y=$MARGIN ;;
        corner-tr) X=$(( SW - W - MARGIN )); Y=$MARGIN ;;
      esac
      gsettings set "$SCHEMA" width "$W"
      gsettings set "$SCHEMA" height "$H"
      gsettings set "$SCHEMA" x "$X"
      gsettings set "$SCHEMA" y "$Y"
      gsettings set org.onboard.window docking-enabled false
      ensure_shown
      if [ "$WAS_DOCKED" = "true" ]; then sleep 0.55; else sleep 0.15; fi
      move_live_window "$X" "$Y" "$W" "$H"
      ;;
    toggle)
      if pgrep -x onboard >/dev/null 2>&1; then
        dbus-send --type=method_call --dest=org.onboard.Onboard \
          /org/onboard/Onboard/Keyboard org.onboard.Onboard.Keyboard.ToggleVisible 2>/dev/null \
          || pkill -x onboard
      else
        setsid onboard </dev/null >/dev/null 2>&1 &
      fi
      ;;
    quit)
      pkill -x onboard 2>/dev/null || true
      ;;
  esac
}

if [ -n "$1" ]; then
  apply_pos "$1"
  exit 0
fi

read -r SW SH < <(get_screen_wh)
YAD_W=450
YAD_H=410
YAD_X=$(( (SW - YAD_W) / 2 ))
YAD_Y=14

CHOICE=$(yad --list --title="$(edison_tr kbd_title)" \
  --geometry="${YAD_W}x${YAD_H}+${YAD_X}+${YAD_Y}" \
  --no-headers --hide-column=1 \
  --column="id" --column="$(edison_tr kbd_action)" \
  "toggle"           "$(edison_tr kbd_toggle)" \
  "dock-bottom"      "$(edison_tr kbd_dock)" \
  "dock-transparent" "$(edison_tr kbd_dock_tr)" \
  "float-center"     "$(edison_tr kbd_float)" \
  "corner-bl"        "$(edison_tr kbd_bl)" \
  "corner-br"        "$(edison_tr kbd_br)" \
  "corner-tl"        "$(edison_tr kbd_tl)" \
  "corner-tr"        "$(edison_tr kbd_tr)" \
  "lay-compact"      "$(edison_tr kbd_lay_compact)" \
  "lay-full"         "$(edison_tr kbd_lay_full)" \
  "lay-small"        "$(edison_tr kbd_lay_small)" \
  "lay-phone"        "$(edison_tr kbd_lay_phone)" \
  "lang-us"          "$(edison_tr kbd_lang_us)" \
  "lang-es"          "$(edison_tr kbd_lang_es)" \
  "lang-fr"          "$(edison_tr kbd_lang_fr)" \
  "touch-cfg"        "$(edison_tr kbd_touch_cfg)" \
  "prefs"            "$(edison_tr kbd_prefs)" \
  "quit"             "$(edison_tr kbd_quit)" \
  --button="$(edison_tr btn_close):1" --button="$(edison_tr btn_apply):0" 2>/dev/null | cut -d"|" -f1)

case "$CHOICE" in
  toggle|dock-bottom|dock-transparent|float-center|corner-bl|corner-br|corner-tl|corner-tr|quit)
    apply_pos "$CHOICE"
    ;;
  lay-compact)
    gsettings set org.onboard layout "/usr/share/onboard/layouts/Compact.onboard"
    ensure_shown
    ;;
  lay-full)
    gsettings set org.onboard layout "/usr/share/onboard/layouts/Full Keyboard.onboard"
    ensure_shown
    ;;
  lay-small)
    gsettings set org.onboard layout "/usr/share/onboard/layouts/Small.onboard"
    ensure_shown
    ;;
  lay-phone)
    gsettings set org.onboard layout "/usr/share/onboard/layouts/Phone.onboard"
    ensure_shown
    ;;
  lang-es)
    setxkbmap -layout es -variant ""
    ensure_shown
    ;;
  lang-us)
    setxkbmap -layout us -variant ""
    ensure_shown
    ;;
  lang-fr)
    setxkbmap -layout fr -variant ""
    ensure_shown
    ;;
  touch-cfg)
    setsid /usr/local/bin/edison-touch-settings.sh </dev/null >/dev/null 2>&1 &
    ;;
  prefs)
    setsid onboard-settings </dev/null >/dev/null 2>&1 &
    ;;
esac
