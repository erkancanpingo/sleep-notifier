import atexit
import logging
import signal
import sys
import threading
import time

import cv2

from config import load_config
from face_tracker import FaceTracker
from presence_tracker import PresenceTracker
from state import StateStore, now_str
from telegram_listener import TelegramListener
from telegram_notifier import TelegramNotifier

logger = logging.getLogger("sleep-notifier.main")

EVENT_MESSAGES = {
    "sleep": "😴 Uyuya kalmış olabilirsiniz — gözler uzun süredir kapalı.",
    "absence": "🚶 Bilgisayar başında kimse görünmüyor.",
    "eyes_missing": "⚠️ Gözler tespit edilemiyor — pozisyon/aydınlatma kontrolü yapın.",
}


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


class App:
    def __init__(self):
        self.cfg = load_config()
        setup_logging(self.cfg["log_file"])
        self.state_store = StateStore(self.cfg["state_file"])
        self.notifier = TelegramNotifier(
            self.cfg["telegram"]["bot_token"], self.cfg["telegram"]["authorized_chat_ids"]
        )

        self.watch_thread = None
        self.watch_stop_event = threading.Event()
        self.app_stop_event = threading.Event()
        self.shutdown_notified = False
        self._lock = threading.Lock()

        prev = self.state_store.read()
        if prev.get("watching"):
            logger.warning(
                "Önceki oturumda izleme aktifken uygulama durmuş görünüyor "
                "(muhtemelen beklenmedik kapanma). Güvenlik nedeniyle izleme "
                "kapalı olarak başlatılıyor, /start_watch ile yeniden başlatılabilir."
            )
        self.state_store.update(watching=False)

    # ---- izleme kontrolü -------------------------------------------------

    def start_watch(self) -> bool:
        with self._lock:
            if self.watch_thread and self.watch_thread.is_alive():
                return False
            self.watch_stop_event = threading.Event()
            self.watch_thread = threading.Thread(target=self._watch_loop, daemon=True)
            self.watch_thread.start()
            self.state_store.update(watching=True, last_started=now_str())
            logger.info("İzleme başlatıldı")
            return True

    def stop_watch(self) -> bool:
        with self._lock:
            if not (self.watch_thread and self.watch_thread.is_alive()):
                return False
            self.watch_stop_event.set()
        self.watch_thread.join(timeout=5)
        self.state_store.update(watching=False, last_stopped=now_str())
        logger.info("İzleme durduruldu")
        return True

    def status_text(self) -> str:
        s = self.state_store.read()
        active = "AKTİF ✅" if s.get("watching") else "PASİF ⏸️"
        return (
            f"İzleme durumu: {active}\n"
            f"Son başlatma: {s.get('last_started') or '—'}\n"
            f"Son durdurma: {s.get('last_stopped') or '—'}\n"
            f"Son heartbeat: {s.get('last_heartbeat') or '—'}"
        )

    # ---- kamera / tespit döngüsü ------------------------------------------

    def _watch_loop(self):
        det = self.cfg["detection"]
        face_tracker = FaceTracker()
        presence = PresenceTracker(
            ear_threshold=det["ear_threshold"],
            eyes_closed_duration=det["eyes_closed_duration_sec"],
            absence_duration=det["absence_duration_sec"],
            cooldown=self.cfg["notifications"]["cooldown_sec"],
            on_event=self._handle_detection_event,
            movement_inactivity_sec=det.get("movement_inactivity_sec", 10),
            movement_threshold_fraction=det.get("movement_threshold_fraction", 0.01),
        )

        cap = cv2.VideoCapture(0)
        w, h = det["resolution"]
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)

        if not cap.isOpened():
            logger.error("Webcam açılamadı")
            self.notifier.send_message("⚠️ Webcam açılamadı, izleme başlatılamadı.")
            cap.release()
            face_tracker.close()
            self.state_store.update(watching=False)
            return

        frame_interval = 1.0 / max(det["fps"], 1)
        try:
            while not self.watch_stop_event.is_set():
                loop_start = time.time()
                ret, frame = cap.read()
                if not ret:
                    self.watch_stop_event.wait(frame_interval)
                    continue
                face_detected, ear = face_tracker.process(frame)
                presence.process(face_detected, ear, frame)
                elapsed = time.time() - loop_start
                self.watch_stop_event.wait(max(0.0, frame_interval - elapsed))
        except Exception:
            logger.exception("İzleme döngüsünde beklenmeyen hata")
        finally:
            cap.release()
            face_tracker.close()

    def _handle_detection_event(self, event_type, frame):
        text = EVENT_MESSAGES.get(event_type, event_type)
        self.notifier.send_message(text)
        if (
            event_type == "sleep"
            and self.cfg["notifications"].get("send_photo_on_sleep")
            and frame is not None
        ):
            ok, buf = cv2.imencode(".jpg", frame)
            if ok:
                self.notifier.send_photo(buf.tobytes(), caption=text)

    # ---- heartbeat ---------------------------------------------------------

    def heartbeat_loop(self):
        interval = self.cfg["heartbeat"]["interval_sec"]
        while not self.app_stop_event.wait(interval):
            self.state_store.update(last_heartbeat=now_str())

    # ---- kapanış -------------------------------------------------------------

    def request_shutdown(self, *_):
        if self.shutdown_notified:
            return
        self.shutdown_notified = True
        logger.info("Kapanış sinyali alındı, uygulama sonlandırılıyor")
        self.app_stop_event.set()

        try:
            if self.watch_thread and self.watch_thread.is_alive():
                self.watch_stop_event.set()
                self.watch_thread.join(timeout=3)
            self.state_store.update(watching=False)
        except Exception:
            logger.exception("Kapanışta izleme durdurulamadı")

        try:
            self.notifier.send_message(
                "⚠️ Uygulamanın tamamı kapatıldı, artık komut dinlenmiyor.", timeout=3
            )
        except Exception:
            logger.exception("Kapanış bildirimi gönderilemedi")

    def run(self):
        signal.signal(signal.SIGINT, lambda s, f: (self.request_shutdown(), sys.exit(0)))
        signal.signal(signal.SIGTERM, lambda s, f: (self.request_shutdown(), sys.exit(0)))
        atexit.register(self.request_shutdown)

        threading.Thread(target=self.heartbeat_loop, daemon=True).start()

        listener = TelegramListener(
            bot_token=self.cfg["telegram"]["bot_token"],
            authorized_chat_ids=self.cfg["telegram"]["authorized_chat_ids"],
            state_store=self.state_store,
            on_start_watch=lambda: "İzleme başlatıldı." if self.start_watch() else "İzleme zaten aktif.",
            on_stop_watch=lambda: "İzleme durduruldu." if self.stop_watch() else "İzleme zaten pasif.",
            on_status=self.status_text,
        )
        threading.Thread(target=listener.run, daemon=True).start()

        logger.info("sleep-notifier başlatıldı, komutlar bekleniyor")
        self.notifier.send_message(
            "🟢 sleep-notifier komut dinleyicisi başlatıldı. İzlemeyi başlatmak için /start_watch gönderin."
        )

        while not self.app_stop_event.is_set():
            time.sleep(1)


if __name__ == "__main__":
    App().run()
