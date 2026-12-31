#!/bin/bash
export DISPLAY="${DISPLAY:-:0}"
[ -f /usr/local/lib/edison-i18n/edison-i18n.sh ] && . /usr/local/lib/edison-i18n/edison-i18n.sh

CFG_DIR="$HOME/.config/edison-touch"
TOUCH_CFG="$CFG_DIR/touch.conf"
LANG_CFG="$CFG_DIR/lang"
ROT_LOCK_CFG="$CFG_DIR/rot_lock"
mkdir -p "$CFG_DIR"

is_rot_locked() {
  [ -f "$ROT_LOCK_CFG" ] && [ "$(tr -d ' \r\n' < "$ROT_LOCK_CFG" 2>/dev/null)" = "1" ]
}

toggle_rot_lock() {
  if is_rot_locked; then
    echo "0" > "$ROT_LOCK_CFG"
  else
    echo "1" > "$ROT_LOCK_CFG"
  fi
}

get_scroll_mode() {
  local m
  m=$(awk -F= "/^scroll_mode=/{print \$2; exit}" "$TOUCH_CFG" 2>/dev/null | tr -d " \r")
  [ "$m" = "normal" ] && echo "normal" || echo "natural"
}

set_scroll_mode() {
  local mode="$1"
  echo "scroll_mode=$mode" > "$TOUCH_CFG"
}

set_ui_lang() {
  local lang="$1"
  echo "$lang" > "$LANG_CFG"
  # Reload Conky immediately so localized labels refresh
  if pgrep -x conky >/dev/null 2>&1; then
    pkill -x conky 2>/dev/null; sleep 0.2; setsid conky </dev/null >/dev/null 2>&1 &
  fi
  # Reload OSD daemon so pills/tooltips pick up new language
  ps -eo pid,args | awk "/python3 \/usr\/local\/bin\/edison-power-osd\.py/ && !/awk/ {print \$1}" | xargs -r kill 2>/dev/null || true
  sleep 0.2
  setsid env DISPLAY="$DISPLAY" XAUTHORITY="${XAUTHORITY:-$HOME/.Xauthority}" /usr/local/bin/edison-power-osd.py </dev/null >/dev/null 2>&1 &
}

if [ "$1" = "natural" ] || [ "$1" = "normal" ]; then
  set_scroll_mode "$1"
  exit 0
elif [ "$1" = "lang" ] && [ -n "$2" ]; then
  set_ui_lang "$2"
  exit 0
fi

CUR_SCROLL=$(get_scroll_mode)
CUR_LANG=$(edison_get_lang)
ACT=$(edison_tr tcfg_active)

NAT_TAG=""; NOR_TAG=""
[ "$CUR_SCROLL" = "natural" ] && NAT_TAG=" $ACT" || NOR_TAG=" $ACT"

L_EN=""; L_ES=""; L_FR=""; L_ZH=""; L_JA=""
case "$CUR_LANG" in
  en) L_EN=" $ACT" ;;
  es) L_ES=" $ACT" ;;
  fr) L_FR=" $ACT" ;;
  zh) L_ZH=" $ACT" ;;
  ja) L_JA=" $ACT" ;;
esac

read -r SW SH < <(xdotool getdisplaygeometry 2>/dev/null || echo "1280 800")
YAD_W=460; YAD_H=420
YAD_X=$(( (SW - YAD_W) / 2 )); YAD_Y=20

ROT_LOCK_LBL=$(edison_tr tcfg_rot_unlocked)
is_rot_locked && ROT_LOCK_LBL=$(edison_tr tcfg_rot_locked)

CHOICE=$(yad --list --title="$(edison_tr tcfg_title)" \
  --geometry="${YAD_W}x${YAD_H}+${YAD_X}+${YAD_Y}" \
  --no-headers --hide-column=1 \
  --column="id" --column="$(edison_tr kbd_action)" \
  "scroll-natural" "$(edison_tr tcfg_scroll_nat)$NAT_TAG" \
  "scroll-normal"  "$(edison_tr tcfg_scroll_nor)$NOR_TAG" \
  "rot-lock"       "$ROT_LOCK_LBL" \
  "rotate"         "$(edison_tr tcfg_rotate)" \
  "bluetooth"      "$(edison_tr tcfg_bluetooth)" \
  "update-suite"   "$(edison_tr tcfg_update_suite)" \
  "lang-en"        "EN  English (Default)$L_EN" \
  "lang-es"        "ES  Español$L_ES" \
  "lang-fr"        "FR  Français$L_FR" \
  "lang-zh"        "ZH  中文 (简体)$L_ZH" \
  "lang-ja"        "JA  日本語$L_JA" \
  --button="$(edison_tr btn_close):1" --button="$(edison_tr btn_apply):0" 2>/dev/null | cut -d"|" -f1)

case "$CHOICE" in
  scroll-natural) set_scroll_mode natural ;;
  scroll-normal)  set_scroll_mode normal ;;
  rot-lock)       toggle_rot_lock ;;
  rotate)         /usr/local/bin/tablet-rotate-next.sh ;;
  bluetooth)      setsid /usr/local/bin/edison-bluetooth-ui.py </dev/null >/dev/null 2>&1 & ;;
  update-suite)   setsid /usr/local/bin/edison-update-suite.sh --gui </dev/null >/dev/null 2>&1 & ;;
  lang-en)        set_ui_lang en ;;
  lang-es)        set_ui_lang es ;;
  lang-fr)        set_ui_lang fr ;;
  lang-zh)        set_ui_lang zh ;;
  lang-ja)        set_ui_lang ja ;;
esac
