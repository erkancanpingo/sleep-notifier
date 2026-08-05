import logging
import time

logger = logging.getLogger("sleep-notifier.presence")


class PresenceTracker:
    """Göz kapanma süresine ve yüz yokluğuna göre "uyku" / "ayrılma" olayları üretir.

    Aynı olay tipi için cooldown süresi dolmadan tekrar bildirim tetiklenmez;
    böylece kişi uzun süre uyuduğunda/uzakta kaldığında spam olmadan periyodik
    hatırlatma yapılır (her cooldown süresinde bir, durum devam ediyorsa).
    """

    def __init__(self, ear_threshold, eyes_closed_duration, absence_duration, cooldown, on_event):
        self.ear_threshold = ear_threshold
        self.eyes_closed_duration = eyes_closed_duration
        self.absence_duration = absence_duration
        self.cooldown = cooldown
        self.on_event = on_event

        self.eyes_closed_since = None
        self.no_face_since = None
        self._last_sent = {}

    def _maybe_fire(self, event_type, frame):
        now = time.time()
        last = self._last_sent.get(event_type, 0)
        if now - last >= self.cooldown:
            self._last_sent[event_type] = now
            logger.info("Olay tetiklendi: %s", event_type)
            try:
                self.on_event(event_type, frame)
            except Exception:
                logger.exception("Olay callback'i hata verdi: %s", event_type)

    def process(self, face_detected: bool, ear, frame=None):
        now = time.time()

        if not face_detected:
            self.eyes_closed_since = None
            if self.no_face_since is None:
                self.no_face_since = now
            elif now - self.no_face_since >= self.absence_duration:
                self._maybe_fire("absence", frame)
            return

        self.no_face_since = None

        if ear is not None and ear < self.ear_threshold:
            if self.eyes_closed_since is None:
                self.eyes_closed_since = now
            elif now - self.eyes_closed_since >= self.eyes_closed_duration:
                self._maybe_fire("sleep", frame)
        else:
            self.eyes_closed_since = None
