import logging
import time
from collections import deque
import statistics
import cv2
import numpy as np

logger = logging.getLogger("sleep-notifier.presence")


class PresenceTracker:
    """Göz kapanma süresine ve yüz yokluğuna göre "uyku" / "ayrılma" olayları üretir.

    Aynı olay tipi için cooldown süresi dolmadan tekrar bildirim tetiklenmez;
    böylece kişi uzun süre uyuduğunda/uzakta kaldığında spam olmadan periyodik
    hatırlatma yapılır (her cooldown süresinde bir, durum devam ediyorsa).
    """

    def __init__(
        self,
        ear_threshold,
        eyes_closed_duration,
        absence_duration,
        cooldown,
        on_event,
        movement_inactivity_sec=10,
        movement_threshold_fraction=0.01,
    ):
        self.ear_threshold = ear_threshold
        self.eyes_closed_duration = eyes_closed_duration
        self.absence_duration = absence_duration
        self.cooldown = cooldown
        self.on_event = on_event

        self.eyes_closed_since = None
        self.no_face_since = None
        self._last_sent = {}
        # rolling window to smooth EAR values and reduce noisy fluctuations
        self._ear_history = deque(maxlen=5)
        # movement detection state
        self.movement_inactivity_sec = movement_inactivity_sec
        self.movement_threshold_fraction = movement_threshold_fraction
        self._prev_gray = None
        self._last_movement = time.time()
        # eyes missing detection (if EAR not available for continuous period)
        self.eyes_missing_duration = None
        self.eyes_missing_since = None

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

        # movement detection via frame difference
        if frame is not None:
            try:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                gray = cv2.GaussianBlur(gray, (5, 5), 0)
                if self._prev_gray is not None:
                    diff = cv2.absdiff(self._prev_gray, gray)
                    _, thresh = cv2.threshold(diff, 25, 255, cv2.THRESH_BINARY)
                    changed = int(np.count_nonzero(thresh))
                    total = thresh.shape[0] * thresh.shape[1]
                    frac = changed / total if total else 0.0
                    if frac >= self.movement_threshold_fraction:
                        self._last_movement = now
                self._prev_gray = gray
            except Exception:
                logger.exception("Hareket algılama sırasında hata")

        if not face_detected:
            self.eyes_closed_since = None
            if self.no_face_since is None:
                self.no_face_since = now
            elif now - self.no_face_since >= self.absence_duration:
                self._maybe_fire("absence", frame)
            return

        self.no_face_since = None

        # append ear to rolling history (if available) and compute median
        if ear is not None:
            try:
                self._ear_history.append(float(ear))
            except Exception:
                # ignore malformed values
                pass

        median_ear = None
        if self._ear_history:
            try:
                median_ear = statistics.median(self._ear_history)
            except Exception:
                median_ear = None

        # decide eyes-closed using the smoothed median EAR
        if median_ear is not None and median_ear < self.ear_threshold:
            if self.eyes_closed_since is None:
                self.eyes_closed_since = now
            elif now - self.eyes_closed_since >= self.eyes_closed_duration:
                # only send sleep notification if movement has been absent long enough
                if now - self._last_movement >= self.movement_inactivity_sec:
                    self._maybe_fire("sleep", frame)
        else:
            # reset if eyes opened
            self.eyes_closed_since = None

        # eyes-missing: if we don't even get EAR readings for a while, alert
        if self.eyes_missing_duration is None:
            # lazy init from config default (main passes value via constructor if needed)
            # fallback to 60 seconds
            self.eyes_missing_duration = getattr(self, "movement_inactivity_sec", 60)

        if median_ear is None:
            if self.eyes_missing_since is None:
                self.eyes_missing_since = now
            elif now - self.eyes_missing_since >= self.eyes_missing_duration:
                self._maybe_fire("eyes_missing", frame)
        else:
            self.eyes_missing_since = None
