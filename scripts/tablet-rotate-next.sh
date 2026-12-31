#!/bin/bash
export DISPLAY="${DISPLAY:-:0}"
CUR=$(xrandr --query | awk '/ connected/{
  for(i=1;i<=NF;i++) {
    if($i=="left" || $i=="right" || $i=="inverted") { print $i; exit }
  }
  print "normal"
}')
case "$CUR" in
  normal)   NEXT="right" ;;
  right)    NEXT="inverted" ;;
  inverted) NEXT="left" ;;
  *)        NEXT="normal" ;;
esac
/usr/local/bin/tablet-autorotate.sh "$NEXT"
