#!/bin/bash
export DISPLAY="${DISPLAY:-:0}"
export XAUTHORITY="${XAUTHORITY:-$HOME/.Xauthority}"

LOCKFILE="/tmp/edison_autorotate.lock"
OVERLAY_PID_FILE="/tmp/edison_rot_overlay.pid"

WP_DIR="/usr/local/share/wallpapers/antix-touch"
WP_LANDSCAPE="$WP_DIR/antix-touch-landscape.jpg"
WP_PORTRAIT="$WP_DIR/antix-touch-portrait.jpg"

get_output() {
  xrandr --query 2>/dev/null | awk "/ connected/{print \$1; exit}"
}

get_current_rot() {
  xrandr --query 2>/dev/null | awk "/ connected/{
    for(i=1;i<=NF;i++) {
      if(\$i ~ /^(normal|left|right|inverted)\$/ && \$(i+1) ~ /^\(/) { print \$i; exit }
    }
    print \"normal\"
  }"
}

start_overlay() {
  if [ -x /usr/local/bin/edison-rotate-overlay.py ]; then
    if [ -f "$OVERLAY_PID_FILE" ]; then
      kill -TERM "$(cat "$OVERLAY_PID_FILE" 2>/dev/null)" 2>/dev/null || true
    fi
    rm -f /tmp/edison_rot_overlay.ready
    setsid env DISPLAY="$DISPLAY" XAUTHORITY="$XAUTHORITY" \
      /usr/local/bin/edison-rotate-overlay.py </dev/null >/dev/null 2>&1 &
    for _ in $(seq 1 25); do
      [ -f /tmp/edison_rot_overlay.ready ] && break
      sleep 0.04
    done
  fi
}

stop_overlay() {
  if [ -f "$OVERLAY_PID_FILE" ]; then
    local opid
    opid=$(cat "$OVERLAY_PID_FILE" 2>/dev/null)
    [ -n "$opid" ] && kill -USR1 "$opid" 2>/dev/null || true
  fi
}

apply_background() {
  local rot="${1:-$(get_current_rot)}"
  local wp_conf="$HOME/.desktop-session/wallpaper.conf"
  local zzz_sess="$HOME/.config/zzzfm/session"
  local wp_color="0f172a"
  local show_wp=""
  local wp_img=""

  if [ -f "$wp_conf" ]; then
    wp_color=$(awk -F= "/^COLOR=/{print \$2; exit}" "$wp_conf" | tr -d " #\r")
  fi
  if [ -f "$zzz_sess" ]; then
    show_wp=$(awk -F= "/^show_wallpaper=/{print \$2; exit}" "$zzz_sess" | tr -d " \r")
    wp_img=$(awk -F= "/^wallpaper=/{sub(/^wallpaper=/,\"\"); print; exit}" "$zzz_sess" | tr -d "\r")
  fi
  [ -z "$wp_color" ] && wp_color="0f172a"

  # Default to antiX Touch orientation-aware wallpaper pack unless user explicitly disabled wallpaper
  if [ -z "$show_wp" ] && [ -f "$WP_LANDSCAPE" ]; then
    show_wp="1"
    wp_img="$WP_LANDSCAPE"
  fi

  if [ "$show_wp" = "1" ]; then
    # Automatically swap between landscape & portrait variants for BOTH antiX Touch wallpaper packs
    if [ -z "$wp_img" ] || [[ "$wp_img" == "$WP_DIR/antix-touch-minimal-"* ]]; then
      if [[ "$wp_img" == "$WP_DIR/antix-touch-minimal-"* ]]; then
        case "$rot" in
          normal|inverted)
            [ -f "$WP_DIR/antix-touch-minimal-portrait.jpg" ] && wp_img="$WP_DIR/antix-touch-minimal-portrait.jpg"
            ;;
          *)
            [ -f "$WP_DIR/antix-touch-minimal-landscape.jpg" ] && wp_img="$WP_DIR/antix-touch-minimal-landscape.jpg"
            ;;
        esac
      else
        case "$rot" in
          normal|inverted)
            [ -f "$WP_PORTRAIT" ] && wp_img="$WP_PORTRAIT"
            ;;
          *)
            [ -f "$WP_LANDSCAPE" ] && wp_img="$WP_LANDSCAPE"
            ;;
        esac
      fi
    elif [[ "$wp_img" == "$WP_DIR/antix-touch-"* ]]; then
      case "$rot" in
        normal|inverted)
          [ -f "$WP_PORTRAIT" ] && wp_img="$WP_PORTRAIT"
          ;;
        *)
          [ -f "$WP_LANDSCAPE" ] && wp_img="$WP_LANDSCAPE"
          ;;
      esac
    fi

    if [ -n "$wp_img" ] && [ -f "$wp_img" ]; then
      if [ -f "$zzz_sess" ]; then
        if grep -q "^wallpaper=" "$zzz_sess" 2>/dev/null; then
          sed -i "s|^wallpaper=.*|wallpaper=$wp_img|" "$zzz_sess"
        else
          echo "wallpaper=$wp_img" >> "$zzz_sess"
        fi
        if grep -q "^wallpaper_mode=" "$zzz_sess" 2>/dev/null; then
          sed -i "s/^wallpaper_mode=.*/wallpaper_mode=4/" "$zzz_sess"
        else
          sed -i "/^show_wallpaper=/a wallpaper_mode=4" "$zzz_sess" 2>/dev/null || true
        fi
      fi
      if [ -f "$wp_conf" ]; then
        if grep -q "^IMAGE=" "$wp_conf" 2>/dev/null; then
          sed -i "s|^IMAGE=.*|IMAGE=$wp_img|" "$wp_conf"
        fi
      fi
      feh --bg-fill "$wp_img" 2>/dev/null || true
      return
    fi
  fi

  # Clear cached root pixmap atoms so xcompmgr never flashes stale wallpaper
  xprop -root -remove _XROOTPMAP_ID 2>/dev/null || true
  xprop -root -remove ESETROOT_PMAP_ID 2>/dev/null || true
  [ -f "$zzz_sess" ] && sed -i "s/^show_wallpaper=.*/show_wallpaper=0/" "$zzz_sess" 2>/dev/null || true
  xsetroot -solid "#$wp_color" 2>/dev/null || true
}

apply_xrandr() {
  local rot="$1"
  local force="${2:-0}"
  local matrix=""
  case "$rot" in
    normal)   matrix="1 0 0 0 1 0 0 0 1" ;;
    right)    matrix="0 1 0 -1 0 1 0 0 1" ;;
    left)     matrix="0 -1 1 1 0 0 0 0 1" ;;
    inverted) matrix="-1 0 1 0 -1 1 0 0 1" ;;
    *) return ;;
  esac

  local out cur_rot
  out=$(get_output)
  [ -z "$out" ] && return
  cur_rot=$(get_current_rot)

  if [ "$force" != "1" ] && [ "$cur_rot" = "$rot" ] && pgrep -f "zzzfm --desktop" >/dev/null 2>&1; then
    echo "$rot" > /tmp/edison_rot 2>/dev/null || true
    return
  fi

  # 0. Show fullscreen rotation splash overlay immediately to hide redraws
  start_overlay

  # 1. Gracefully stop zzzfm --desktop BEFORE xrandr resize to prevent GTK3/zzzfm segfault
  if pgrep -f "zzzfm --desktop" >/dev/null 2>&1; then
    pkill -TERM -f "zzzfm --desktop" 2>/dev/null || true
    for _ in 1 2 3 4 5; do
      pgrep -f "zzzfm --desktop" >/dev/null 2>&1 || break
      sleep 0.06
    done
    pkill -KILL -f "zzzfm --desktop" 2>/dev/null || true
  fi

  # 2. Update rotation state & rotate display
  echo "$rot" > /tmp/edison_rot 2>/dev/null || true
  xrandr --output "$out" --rotate "$rot" 2>/dev/null || true
  sleep 0.12

  # 3. Sync raw touchscreen matrix (fallback) and keep Edison Touch Mouse identity
  while IFS= read -r tid; do
    [ -n "$tid" ] && xinput set-prop "$tid" "Coordinate Transformation Matrix" $matrix 2>/dev/null || true
  done < <(xinput list 2>/dev/null | awk "/slave[[:space:]]+pointer/ && tolower(\$0) ~ /goodix|gt9|ftsc|silead/ { for(i=1;i<=NF;i++) if(\$i ~ /^id=/) { sub(/^id=/,\"\",\$i); print \$i } }")

  while IFS= read -r eid; do
    [ -n "$eid" ] && xinput set-prop "$eid" "Coordinate Transformation Matrix" 1 0 0 0 1 0 0 0 1 2>/dev/null || true
  done < <(xinput list 2>/dev/null | awk "/slave[[:space:]]+pointer/ && /Edison Touch Mouse/ { for(i=1;i<=NF;i++) if(\$i ~ /^id=/) { sub(/^id=/,\"\",\$i); print \$i } }")

  if ! pgrep -f "/usr/local/bin/touch-gestures.py" >/dev/null 2>&1; then
    sudo nohup env DISPLAY=:0 XAUTHORITY="$XAUTHORITY" nice -n -20 /usr/local/bin/touch-gestures.py >/tmp/touch_gestures.log 2>&1 </dev/null &
  fi

  # 4. Apply orientation-aware wallpaper (or user custom background / solid color)
  apply_background "$rot"

  # 5. Relaunch zzzfm --desktop cleanly at new dimensions
  setsid zzzfm --desktop </dev/null >/dev/null 2>&1 &

  # 6. Re-anchor Conky cleanly to the top-right corner
  pkill -x conky 2>/dev/null || true
  sleep 0.25
  setsid conky </dev/null >/dev/null 2>&1 &

  # 7. Let zzzfm & conky paint first frame, then smoothly fade out overlay
  sleep 0.25
  stop_overlay
}

is_rot_locked() {
  local lf="$HOME/.config/edison-touch/rot_lock"
  [ -f "$lf" ] && [ "$(tr -d ' \r\n' < "$lf" 2>/dev/null)" = "1" ]
}

map_sensor() {
  is_rot_locked && return 0
  case "$1" in
    right-up)  apply_xrandr normal ;;
    bottom-up) apply_xrandr left ;;
    left-up)   apply_xrandr inverted ;;
    normal)    apply_xrandr right ;;
  esac
}

if [ -n "$1" ]; then
  apply_xrandr "$1" "${2:-0}"
  exit 0
fi

exec 9>"$LOCKFILE"
flock -n 9 || exit 0

sleep 0.5
sudo stdbuf -oL monitor-sensor --accel 2>/dev/null | while IFS= read -r line; do
  case "$line" in
    *"orientation changed:"*)
      val=$(echo "$line" | awk -F": " "{print \$2}" | tr -d " \r")
      map_sensor "$val"
      ;;
    *"Has accelerometer (orientation:"*)
      val=$(echo "$line" | sed -n "s/.*orientation: \([a-z-]*\).*/\1/p")
      [ -n "$val" ] && [ "$val" != "undefined" ] && map_sensor "$val"
      ;;
  esac
done
