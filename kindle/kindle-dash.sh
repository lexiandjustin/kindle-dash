#!/bin/sh
# Kindle dashboard v3: shows a PNG rendered by GitHub, refreshed on a timer.
# Put this file in the Kindle's "documents" folder and tap it in the library.
# Wi-Fi must be ON. To stop early, create an empty file named STOP_DASH in the
# Kindle's root folder (over USB), or just let it time out.

URL="https://raw.githubusercontent.com/YOURNAME/kindle-dash/image/dash.png"
REFRESH=${REFRESH:-1800}      # seconds between updates
MAX_HOURS=${MAX_HOURS:-12}    # run this long, then return to the library
DIR=/mnt/us/dash
IMG=$DIR/dash.png
LOG=/mnt/us/dash-log.txt
mkdir -p "$DIR"
rm -f /mnt/us/STOP_DASH

log() { echo "$(date '+%F %T') $*" >> "$LOG"; }
: > "$LOG"

# Keep the Kindle awake while this runs (plugged in).
if command -v lipc-set-prop >/dev/null 2>&1; then
  lipc-set-prop com.lab126.powerd preventScreenSaver 1 2>/dev/null
  trap 'lipc-set-prop com.lab126.powerd preventScreenSaver 0 2>/dev/null' EXIT
fi

fetch() {
  TMP=$DIR/new.png
  rm -f "$TMP"
  if curl -f -s -S -m 40 -o "$TMP" "$URL?t=$(date +%s)" 2>>"$LOG" && [ -s "$TMP" ]; then
    mv "$TMP" "$IMG"; log "fetched $(wc -c < "$IMG") bytes"; return 0
  fi
  log "fetch failed"; return 1
}

show() {
  eips -f -g "$IMG" >>"$LOG" 2>&1 || log "eips -g failed"
}

END=$(( $(date +%s) + MAX_HOURS * 3600 ))
while [ "$(date +%s)" -lt "$END" ] && [ ! -f /mnt/us/STOP_DASH ]; do
  if fetch || [ -s "$IMG" ]; then
    show
  else
    eips -c; eips 2 2 "Dashboard: could not download image"; eips 2 4 "Check Wi-Fi and the URL in kindle-dash.sh"
  fi
  # sleep in short steps so STOP_DASH is noticed
  i=0; while [ $i -lt $REFRESH ] && [ ! -f /mnt/us/STOP_DASH ]; do sleep 10; i=$((i+10)); done
done
log "exiting"
