#!/bin/bash
# Cached weather for tmux status bar — updates every 15 minutes.
# After dark, a clear sky shows the current moon phase instead of a sun.

CACHE="${WEATHER_CACHE:-/tmp/tmux_weather.txt}"  # icon+temperature_sunrise_sunset_moon
MAX_AGE=900  # 15 minutes

show() {
    local text rise set moon now
    IFS=_ read -r text rise set moon < "$CACHE" || return
    now=${WEATHER_NOW:-$(date +%H:%M:%S)}
    if [ -n "$moon" ] && { [[ "$now" < "$rise" ]] || [[ "$now" > "$set" ]]; }; then
        case "$text" in
            ☀*)  text="$moon ${text#* }" ;;
            ⛅*) text="☁️ ${text#* }" ;;
        esac
    fi
    printf '%s' "$text" | tr -s ' '
}

# Use cache if fresh
if [ -f "$CACHE" ] && (( $(date +%s) - $(stat -f %m "$CACHE") < MAX_AGE )); then
    show
    exit 0
fi

# Fetch compact weather
result=$(curl -s --max-time 3 "wttr.in/?format=%c%t_%S_%s_%m" 2>/dev/null | tr -d '+')
text=${result%%_*}

# Validate: a real response is short, contains a degree sign, and has no
# HTML. This rejects captive-portal splash pages, error blobs, and "Unknown".
if [ "${#text}" -lt 30 ] \
    && [ "${#result}" -lt 80 ] \
    && [[ "$text" == *"°"* ]] \
    && [[ "$result" != *"<"* ]] \
    && ! echo "$result" | grep -qiE "unknown|html|redirect"; then
    echo "$result" > "$CACHE"
fi
# Bad fetch (e.g. captive portal): keep showing the last good one
[ -f "$CACHE" ] && show
