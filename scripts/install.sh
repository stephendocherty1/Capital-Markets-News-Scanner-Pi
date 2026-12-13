#!/usr/bin/env bash
# Set up the market news scanner on a Raspberry Pi:
# background service (keeps scanning when the window is closed) + desktop icon. Safe to run again.
set -euo pipefail

DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$DIR"
mkdir -p data "$HOME/.cache" "$HOME/.config/systemd/user" "$HOME/.local/share/applications"
[ -f config.json ] || cp scanner/config.json config.json
chmod +x scripts/launch.sh

echo "==> Installing background service"
sed "s#__APP_DIR__#${DIR}#g" scripts/market-news.service > "$HOME/.config/systemd/user/market-news.service"
systemctl --user daemon-reload
systemctl --user enable --now market-news.service

echo "==> Adding desktop icon"
ENTRY="[Desktop Entry]
Type=Application
Name=Market News Scanner
Comment=Free market news, tagged for capital markets
Exec=bash \"$DIR/scripts/launch.sh\"
Icon=$DIR/scripts/icon.svg
Terminal=false
Categories=Office;Finance;
"
echo "$ENTRY" > "$HOME/.local/share/applications/market-news.desktop"
if [ -d "$HOME/Desktop" ]; then
  echo "$ENTRY" > "$HOME/Desktop/market-news.desktop"
  chmod +x "$HOME/Desktop/market-news.desktop"
fi

echo
echo "Done. The first scan runs now and then every 10 minutes."
echo "Double-click 'Market News Scanner' on the desktop, or open http://localhost:8004"
echo "Edit config.json to change your watchlist, feeds or phone alerts."
