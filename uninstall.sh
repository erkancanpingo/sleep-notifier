#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLIST_DIR="$HOME/Library/LaunchAgents"
MAIN_PLIST="$PLIST_DIR/com.sleepnotifier.main.plist"
WATCHDOG_PLIST="$PLIST_DIR/com.sleepnotifier.watchdog.plist"
PYTHON_BIN="$(command -v python3)"

TIMEOUT_SEC="${1:-300}"

echo "=== sleep-notifier kaldırma işlemi ==="
echo "Telegram'daki yetkili hesap(lar)a bir onay kodu gönderilecek."
echo "$TIMEOUT_SEC saniye içinde /confirm_uninstall <kod> ile onaylanmazsa işlem iptal edilir."
echo

set +e
"$PYTHON_BIN" "$PROJECT_DIR/uninstall_confirm.py" "$TIMEOUT_SEC"
RESULT=$?
set -e

if [ "$RESULT" -ne 0 ]; then
  echo
  echo "Kaldırma işlemi onaylanmadı, iptal edildi. Hiçbir dosya silinmedi."
  exit 1
fi

echo
echo "==> Onaylandı. launchd servisleri durduruluyor..."
launchctl unload "$MAIN_PLIST" 2>/dev/null || true
launchctl unload "$WATCHDOG_PLIST" 2>/dev/null || true

echo "==> plist dosyaları siliniyor..."
rm -f "$MAIN_PLIST" "$WATCHDOG_PLIST"

read -rp "Log dosyaları ve state (~/Library/Application Support/sleep-notifier, ~/Library/Logs/sleep-notifier*) da silinsin mi? [y/N]: " DEL_DATA
if [[ "$DEL_DATA" =~ ^[Yy]$ ]]; then
  rm -rf "$HOME/Library/Application Support/sleep-notifier"
  rm -f "$HOME/Library/Logs/sleep-notifier"*.log
  echo "Veri ve log dosyaları silindi."
else
  echo "Veri ve log dosyaları korundu."
fi

echo
echo "Not: Proje klasörünü ($PROJECT_DIR) bu script silmez, isterseniz elle silin:"
echo "  rm -rf \"$PROJECT_DIR\""
echo
echo "=== Kaldırma tamamlandı ==="
