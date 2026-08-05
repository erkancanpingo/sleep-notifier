#!/usr/bin/env python3
"""Kaldırma (uninstall) işlemi için Telegram üzerinden telefon onayı ister.

Rastgele 6 haneli bir kod üretir, tüm yetkili chat_id'lere gönderir ve
kullanıcının Telegram'dan "/confirm_uninstall <kod>" yazmasını bekler.
"/cancel_uninstall" gelirse ya da süre dolarsa kaldırma iptal edilir.

Bu script kendi getUpdates çağrılarında HİÇBİR ZAMAN offset parametresi
göndermez; böylece ana process'in (main.py) telegram_listener.py üzerinden
takip ettiği offset'i ilerletip olası bir güncellemeyi kaçırmasına neden
olmaz. Ana process çalışıyor olsun ya da olmasın bağımsız çalışabilir.

Çıkış kodları: 0 = onaylandı, 1 = iptal edildi / zaman aşımı / hata.
"""
import random
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import load_config  # noqa: E402
from telegram_notifier import TelegramNotifier  # noqa: E402

DEFAULT_TIMEOUT_SEC = 300
POLL_TIMEOUT = 25


def wait_for_confirmation(bot_token, chat_ids, code, timeout_sec, poll_timeout=POLL_TIMEOUT):
    base_url = f"https://api.telegram.org/bot{bot_token}"
    chat_ids = {str(c) for c in chat_ids}
    confirm_cmd = f"/confirm_uninstall {code}"
    deadline = time.time() + timeout_sec
    start_ts = int(time.time())

    while time.time() < deadline:
        remaining = max(1, int(deadline - time.time()))
        this_timeout = min(poll_timeout, remaining)
        try:
            resp = requests.get(
                f"{base_url}/getUpdates",
                params={"timeout": this_timeout},
                timeout=this_timeout + 10,
            )
            resp.raise_for_status()
            data = resp.json()
        except requests.RequestException as e:
            print(f"Telegram'a bağlanırken hata: {e}", file=sys.stderr)
            time.sleep(3)
            continue
        except ValueError:
            print("getUpdates yanıtı çözümlenemedi.", file=sys.stderr)
            time.sleep(3)
            continue

        for update in data.get("result", []):
            message = update.get("message") or update.get("edited_message")
            if not message:
                continue
            if message.get("date", 0) < start_ts:
                continue
            chat_id = str(message.get("chat", {}).get("id", ""))
            text = (message.get("text") or "").strip()
            if chat_id not in chat_ids:
                continue
            if text == confirm_cmd:
                return "confirmed"
            if text == "/cancel_uninstall":
                return "cancelled"

    return "timeout"


def main():
    cfg = load_config()
    bot_token = cfg["telegram"]["bot_token"]
    chat_ids = cfg["telegram"]["authorized_chat_ids"]
    timeout_sec = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_TIMEOUT_SEC

    code = f"{random.randint(0, 999999):06d}"
    notifier = TelegramNotifier(bot_token, chat_ids)

    sent = notifier.send_message(
        "⚠️ sleep-notifier KALDIRILMAK isteniyor.\n\n"
        f"Onaylamak için şu komutu gönderin:\n/confirm_uninstall {code}\n\n"
        "İptal etmek için: /cancel_uninstall\n\n"
        f"({timeout_sec} saniye içinde onaylanmazsa işlem otomatik iptal edilir.)"
    )
    if not sent:
        print("HATA: Telegram'a onay isteği gönderilemedi (bot_token/chat_id/ağ kontrol edin).", file=sys.stderr)
        sys.exit(1)

    print(f"Onay kodu Telegram'daki yetkili hesap(lar)a gönderildi: {code}")
    print(f"{timeout_sec} saniye onay bekleniyor... (iptal: Ctrl+C)")

    try:
        result = wait_for_confirmation(bot_token, chat_ids, code, timeout_sec)
    except KeyboardInterrupt:
        result = "cancelled"

    if result == "confirmed":
        notifier.send_message("✅ Kaldırma işlemi onaylandı, uygulama kaldırılıyor...")
        print("CONFIRMED")
        sys.exit(0)
    elif result == "cancelled":
        notifier.send_message("🚫 Kaldırma işlemi iptal edildi.")
        print("CANCELLED")
        sys.exit(1)
    else:
        notifier.send_message("⏱️ Kaldırma onayı zaman aşımına uğradı, işlem iptal edildi.")
        print("TIMEOUT")
        sys.exit(1)


if __name__ == "__main__":
    main()
