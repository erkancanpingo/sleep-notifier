#!/usr/bin/env python3
"""Ayrı, hafif bir watchdog script'i.

main.py'nin SIGKILL (kill -9) ile ya da başka bir şekilde beklenmedik
biçimde ölmesi durumunda main.py kendi kapanış bildirimini gönderemez.
Bu script launchd tarafından StartInterval ile periyodik olarak (KeepAlive
OLMADAN) çalıştırılır, state.json'daki son heartbeat zaman damgasına bakar;
heartbeat çok bayatlamışsa (config: watchdog.stale_after_sec) ana process'in
çökmüş/durmuş olabileceğini varsayıp Telegram'a uyarı gönderir.
"""
import logging
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import load_config  # noqa: E402
from state import StateStore  # noqa: E402
from telegram_notifier import TelegramNotifier  # noqa: E402


def setup_logging(log_path):
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def main():
    cfg = load_config()
    setup_logging(cfg["log_file"])
    logger = logging.getLogger("sleep-notifier.watchdog")

    state_store = StateStore(cfg["state_file"])
    notifier = TelegramNotifier(cfg["telegram"]["bot_token"], cfg["telegram"]["authorized_chat_ids"])

    state = state_store.read()
    last_heartbeat = state.get("last_heartbeat")
    stale_after = cfg["watchdog"]["stale_after_sec"]
    already_alerted = state.get("watchdog_alerted", False)

    if not last_heartbeat:
        logger.info("Henüz heartbeat kaydı yok (uygulama hiç çalışmamış olabilir), kontrol atlanıyor.")
        return

    try:
        last_dt = datetime.strptime(last_heartbeat, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        logger.error("last_heartbeat zaman formatı çözümlenemedi: %s", last_heartbeat)
        return

    age = (datetime.now() - last_dt).total_seconds()

    if age > stale_after:
        logger.warning("Ana process heartbeat'i %ss önce, eşik %ss aşıldı.", int(age), stale_after)
        if not already_alerted:
            ok = notifier.send_message(
                "🚨 [Watchdog] sleep-notifier ana process'i çalışmıyor gibi görünüyor "
                f"(son heartbeat {int(age)} saniye önce, eşik {stale_after}s). "
                "Lütfen kontrol edip gerekirse yeniden başlatın:\n"
                "launchctl unload/load ~/Library/LaunchAgents/com.sleepnotifier.main.plist"
            )
            if ok:
                state_store.update(watchdog_alerted=True)
        else:
            logger.info("Daha önce uyarı gönderilmiş, tekrar gönderilmiyor (durum düzelene kadar).")
    else:
        if already_alerted:
            notifier.send_message(
                "✅ [Watchdog] sleep-notifier ana process'i tekrar heartbeat gönderiyor, sorun çözülmüş görünüyor."
            )
            state_store.update(watchdog_alerted=False)
        logger.info("Heartbeat güncel (%ss önce). Her şey yolunda.", int(age))


if __name__ == "__main__":
    main()
