#!/usr/bin/env bash
# Open the dashboard in its own window, starting the scanner first if needed.
DIR="$(cd "$(dirname "$0")/.." && pwd)"
URL="http://127.0.0.1:8004"
is_up() { curl -s -o /dev/null --max-time 1 "${URL}/api/status"; }

if ! is_up; then
  systemctl --user start market-news.service 2>/dev/null || \
    (cd "$DIR" && nohup python3 -m scanner.server > "${HOME}/.cache/market-news.log" 2>&1 &)
  for _ in $(seq 1 40); do is_up && break; sleep 0.25; done
fi

BROWSER="$(command -v chromium-browser || command -v chromium || command -v firefox)"
if [ -z "$BROWSER" ]; then xdg-open "$URL"; else exec "$BROWSER" --app="$URL" --window-size=1280,860 --class=MarketNews; fi
