import logging
import time

import requests

logger = logging.getLogger("sleep-notifier.listener")


class TelegramListener:
    """getUpdates (long polling) ile komutları dinler.

    Yalnızca config'de tanımlı yetkili chat_id'lerden gelen komutları işler;
    diğer tüm chat_id'lerden gelen mesajlar sessizce (sadece loglanarak) yok
    sayılır. Komut yanıtları tüm yetkili hesaplara birden gönderilir, böylece
    izlemeyi paylaşan hesapların hepsi durum değişikliklerinden haberdar olur.
    """

    def __init__(
        self,
        bot_token: str,
        authorized_chat_ids,
        state_store,
        on_start_watch,
        on_stop_watch,
        on_status,
        poll_timeout: int = 25,
    ):
        self.base_url = f"https://api.telegram.org/bot{bot_token}"
        self.authorized_chat_ids = set(str(c) for c in authorized_chat_ids)
        self.state_store = state_store
        self.handlers = {
            "/start_watch": on_start_watch,
            "/stop_watch": on_stop_watch,
            "/status": on_status,
        }
        self.poll_timeout = poll_timeout
        self._stop = False

    def stop(self):
        self._stop = True

    def _send_reply(self, text: str):
        for chat_id in self.authorized_chat_ids:
            try:
                requests.post(
                    f"{self.base_url}/sendMessage",
                    data={"chat_id": chat_id, "text": text},
                    timeout=self.poll_timeout + 10,
                )
            except requests.RequestException as e:
                logger.error("Komut yanıtı gönderilemedi (chat_id=%s): %s", chat_id, e)

    def run(self):
        offset = self.state_store.read().get("telegram_offset")
        while not self._stop:
            try:
                params = {"timeout": self.poll_timeout}
                if offset is not None:
                    params["offset"] = offset + 1
                resp = requests.get(
                    f"{self.base_url}/getUpdates",
                    params=params,
                    timeout=self.poll_timeout + 10,
                )
                resp.raise_for_status()
                data = resp.json()
            except requests.RequestException as e:
                logger.error("getUpdates hatası: %s — 5 sn sonra tekrar denenecek", e)
                time.sleep(5)
                continue
            except ValueError:
                logger.error("getUpdates yanıtı çözümlenemedi (geçersiz JSON)")
                time.sleep(5)
                continue

            for update in data.get("result", []):
                offset = update["update_id"]
                self.state_store.update(telegram_offset=offset)

                message = update.get("message") or update.get("edited_message")
                if not message:
                    continue

                chat_id = str(message.get("chat", {}).get("id", ""))
                text = (message.get("text") or "").strip()

                if chat_id not in self.authorized_chat_ids:
                    logger.warning("Yetkisiz chat_id'den mesaj yok sayıldı: %s", chat_id)
                    continue

                command = text.split()[0] if text else ""
                handler = self.handlers.get(command)
                if handler:
                    logger.info("Komut alındı (chat_id=%s): %s", chat_id, command)
                    try:
                        reply = handler()
                    except Exception:
                        logger.exception("Komut işlenirken hata: %s", command)
                        reply = "Komut işlenirken bir hata oluştu."
                    self._send_reply(reply)
                else:
                    logger.info("Bilinmeyen komut yok sayıldı (chat_id=%s): %s", chat_id, text)
