import datetime
import logging

import requests

logger = logging.getLogger("sleep-notifier.telegram")


class TelegramNotifier:
    """sendMessage / sendPhoto ile bildirim gönderir.

    Birden fazla yetkili chat_id destekler: her bildirim, konfigüre edilmiş
    tüm hesaplara gönderilir (kontrolü paylaşan hesapların birbirinden
    haberdar olması için)."""

    def __init__(self, bot_token: str, chat_ids, timeout: float = 10):
        self.base_url = f"https://api.telegram.org/bot{bot_token}"
        if isinstance(chat_ids, (list, tuple, set)):
            self.chat_ids = [str(c) for c in chat_ids]
        else:
            self.chat_ids = [str(chat_ids)]
        self.timeout = timeout

    @staticmethod
    def _ts() -> str:
        return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def send_message(self, text: str, timeout: float = None) -> bool:
        full_text = f"[{self._ts()}] {text}"
        any_ok = False
        for chat_id in self.chat_ids:
            try:
                resp = requests.post(
                    f"{self.base_url}/sendMessage",
                    data={"chat_id": chat_id, "text": full_text},
                    timeout=timeout or self.timeout,
                )
                if resp.status_code == 200:
                    any_ok = True
                else:
                    logger.error(
                        "Telegram sendMessage başarısız (chat_id=%s): %s %s",
                        chat_id, resp.status_code, resp.text,
                    )
            except requests.RequestException as e:
                logger.error("Telegram sendMessage istisnası (chat_id=%s): %s", chat_id, e)
        return any_ok

    def send_photo(self, image_bytes: bytes, caption: str = None, timeout: float = None) -> bool:
        caption_text = f"[{self._ts()}] {caption}" if caption else None
        any_ok = False
        for chat_id in self.chat_ids:
            try:
                files = {"photo": ("frame.jpg", image_bytes, "image/jpeg")}
                data = {"chat_id": chat_id}
                if caption_text:
                    data["caption"] = caption_text
                resp = requests.post(
                    f"{self.base_url}/sendPhoto",
                    data=data,
                    files=files,
                    timeout=timeout or self.timeout,
                )
                if resp.status_code == 200:
                    any_ok = True
                else:
                    logger.error(
                        "Telegram sendPhoto başarısız (chat_id=%s): %s %s",
                        chat_id, resp.status_code, resp.text,
                    )
            except requests.RequestException as e:
                logger.error("Telegram sendPhoto istisnası (chat_id=%s): %s", chat_id, e)
        return any_ok
