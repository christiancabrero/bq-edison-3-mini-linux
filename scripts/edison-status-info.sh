#!/bin/bash
[ -f /usr/local/lib/edison-i18n/edison-i18n.sh ] && . /usr/local/lib/edison-i18n/edison-i18n.sh

FG="/sys/class/power_supply/axp288_fuel_gauge"
CH="/sys/class/power_supply/axp288_charger"

case "$1" in
  tr)
    edison_tr "$2"
    ;;
  bat_pct)
    cat "$FG/capacity" 2>/dev/null || echo "0"
    ;;
  bat_state)
    on=$(cat "$CH/online" 2>/dev/null || echo "0")
    st=$(cat "$FG/status" 2>/dev/null || echo "Unknown")
    if [ "$st" = "Full" ]; then edison_tr bat_full
    elif [ "$on" = "1" ] || [ "$st" = "Charging" ]; then edison_tr bat_chg
    else edison_tr bat_dis
    fi
    ;;
  bat_power)
    uv=$(cat "$FG/voltage_now" 2>/dev/null || echo "0")
    ua=$(cat "$FG/current_now" 2>/dev/null || echo "0")
    on=$(cat "$CH/online" 2>/dev/null || echo "0")
    awk -v uv="$uv" -v ua="$ua" -v on="$on" 'BEGIN {
      v = uv / 1000000.0;
      ma = ua / 1000.0;
      if (ma < 0) ma = -ma;
      sgn = (on == 1) ? "+" : "-";
      printf "%.2f V  |  %s%.0f mA\n", v, sgn, ma;
    }'
    ;;
  wifi_ssid)
    ssid=$(connmanctl services 2>/dev/null | awk '/^\*/{sub(/^\*[^ ]*[ ]+/,""); sub(/[ ]+wifi_.*$/,""); sub(/[ ]+$/,""); print; exit}')
    if [ -z "$ssid" ]; then
      ssid=$(iw dev wlan0 link 2>/dev/null | awk -F": " "/SSID:/{print \$2; exit}")
    fi
    [ -n "$ssid" ] && echo "$ssid" || edison_tr wifi_off
    ;;
  wifi_ip)
    ip=$(ip -4 addr show wlan0 2>/dev/null | awk "/inet /{sub(/\/.*/,\"\",\$2); print \$2; exit}")
    [ -n "$ip" ] && echo "$ip" || edison_tr no_ip
    ;;
  wifi_qual)
    q=$(awk '/wlan0:/{gsub(/\./,"",$3); print $3; exit}' /proc/net/wireless 2>/dev/null)
    if [ -n "$q" ] && [ "$q" -gt 0 ] 2>/dev/null; then
      [ "$q" -gt 100 ] && q=100
      echo "$q"
    else
      echo "0"
    fi
    ;;
esac
