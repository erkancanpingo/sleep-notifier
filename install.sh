#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLIST_DIR="$HOME/Library/LaunchAgents"

echo "=== sleep-notifier kurulumu ==="
echo "Proje dizini: $PROJECT_DIR"
echo

PYTHON_BIN="$(command -v python3 || true)"
if [ -z "$PYTHON_BIN" ]; then
  echo "HATA: python3 bulunamadı. Önce Python 3 kurun (brew install python3)."
  exit 1
fi
echo "Kullanılacak Python: $PYTHON_BIN ($($PYTHON_BIN --version))"
echo

echo "==> Python bağımlılıkları kuruluyor (bu birkaç dakika sürebilir)..."
"$PYTHON_BIN" -m pip install --upgrade pip
"$PYTHON_BIN" -m pip install -r "$PROJECT_DIR/requirements.txt"
echo

echo "--- Telegram Ayarları ---"
echo "Bot Token'ı Telegram'da @BotFather ile konuşarak alabilirsiniz."
read -rp "Telegram Bot Token: " BOT_TOKEN
while [ -z "$BOT_TOKEN" ]; do
  read -rp "Bot Token boş olamaz, tekrar girin: " BOT_TOKEN
done

echo
echo "Yetkili Telegram chat_id'lerini girin. Bu hesaplar izlemeyi başlatıp"
echo "durdurabilecek ve tüm bildirimleri alacaktır (en az 1, istediğiniz kadar ekleyebilirsiniz)."
echo "chat_id'nizi öğrenmek için Telegram'da @userinfobot ile konuşabilirsiniz."
read -rp "1. chat_id (zorunlu): " CHAT_ID_1
while [ -z "$CHAT_ID_1" ]; do
  read -rp "1. chat_id boş olamaz, tekrar girin: " CHAT_ID_1
done
read -rp "2. chat_id (opsiyonel, boş bırakabilirsiniz): " CHAT_ID_2
read -rp "3. chat_id (opsiyonel, boş bırakabilirsiniz): " CHAT_ID_3

CHAT_IDS="$CHAT_ID_1"
[ -n "$CHAT_ID_2" ] && CHAT_IDS="$CHAT_IDS,$CHAT_ID_2"
[ -n "$CHAT_ID_3" ] && CHAT_IDS="$CHAT_IDS,$CHAT_ID_3"

echo
echo "==> config.yaml güncelleniyor..."
BOT_TOKEN="$BOT_TOKEN" CHAT_IDS="$CHAT_IDS" "$PYTHON_BIN" - "$PROJECT_DIR/config.yaml" <<'PYEOF'
import os
import sys

import yaml

config_path = sys.argv[1]
with open(config_path, encoding="utf-8") as f:
    cfg = yaml.safe_load(f) or {}

cfg.setdefault("telegram", {})
cfg["telegram"]["bot_token"] = os.environ["BOT_TOKEN"]
cfg["telegram"]["authorized_chat_ids"] = [
    int(c.strip()) for c in os.environ["CHAT_IDS"].split(",") if c.strip()
]

with open(config_path, "w", encoding="utf-8") as f:
    yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)

print("config.yaml güncellendi:", cfg["telegram"]["authorized_chat_ids"])
PYEOF
echo

mkdir -p "$PLIST_DIR"
mkdir -p "$HOME/Library/Logs"
mkdir -p "$HOME/Library/Application Support/sleep-notifier"

MAIN_PLIST="$PLIST_DIR/com.sleepnotifier.main.plist"
WATCHDOG_PLIST="$PLIST_DIR/com.sleepnotifier.watchdog.plist"

echo "==> launchd plist dosyaları oluşturuluyor..."

cat > "$MAIN_PLIST" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key><string>com.sleepnotifier.main</string>
    <key>ProgramArguments</key>
    <array>
        <string>$PYTHON_BIN</string>
        <string>$PROJECT_DIR/main.py</string>
    </array>
    <key>WorkingDirectory</key><string>$PROJECT_DIR</string>
    <key>RunAtLoad</key><true/>
    <key>KeepAlive</key><true/>
    <key>StandardOutPath</key><string>$HOME/Library/Logs/sleep-notifier.out.log</string>
    <key>StandardErrorPath</key><string>$HOME/Library/Logs/sleep-notifier.err.log</string>
</dict>
</plist>
PLIST

cat > "$WATCHDOG_PLIST" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key><string>com.sleepnotifier.watchdog</string>
    <key>ProgramArguments</key>
    <array>
        <string>$PYTHON_BIN</string>
        <string>$PROJECT_DIR/watchdog.py</string>
    </array>
    <key>WorkingDirectory</key><string>$PROJECT_DIR</string>
    <key>StartInterval</key><integer>300</integer>
    <key>StandardOutPath</key><string>$HOME/Library/Logs/sleep-notifier-watchdog.out.log</string>
    <key>StandardErrorPath</key><string>$HOME/Library/Logs/sleep-notifier-watchdog.err.log</string>
</dict>
</plist>
PLIST

echo "==> launchd servisleri yükleniyor..."
launchctl unload "$MAIN_PLIST" 2>/dev/null || true
launchctl unload "$WATCHDOG_PLIST" 2>/dev/null || true
launchctl load "$MAIN_PLIST"
launchctl load "$WATCHDOG_PLIST"

echo
echo "=== Kurulum tamamlandı ==="
echo "Servis durumu: launchctl list | grep sleepnotifier"
echo "Loglar: tail -f '$HOME/Library/Logs/sleep-notifier.log'"
echo
echo "ÖNEMLİ: macOS Sistem Ayarları > Gizlilik ve Güvenlik > Kamera bölümünden"
echo "kullanılan uygulamaya (Terminal / python3) kamera izni vermeniz gerekebilir."
echo
echo "Telegram'dan bota /status yazarak bağlantıyı test edebilirsiniz."
echo "İzlemeyi başlatmak için: /start_watch, durdurmak için: /stop_watch"
