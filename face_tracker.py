import logging

import cv2
import mediapipe as mp
import numpy as np

logger = logging.getLogger("sleep-notifier.face")

# mediapipe FaceMesh 468 landmark indeksleri - standart EAR hesaplama noktaları
LEFT_EYE = [362, 385, 387, 263, 373, 380]
RIGHT_EYE = [33, 160, 158, 133, 153, 144]


class FaceTracker:
    """mediapipe face_mesh ile yüz/göz landmark tespiti ve EAR hesaplaması."""

    def __init__(self, max_num_faces=1, min_detection_confidence=0.5, min_tracking_confidence=0.5):
        self._mp_face_mesh = mp.solutions.face_mesh
        self.face_mesh = self._mp_face_mesh.FaceMesh(
            max_num_faces=max_num_faces,
            refine_landmarks=False,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )

    @staticmethod
    def _dist(a, b) -> float:
        return float(np.linalg.norm(np.array(a) - np.array(b)))

    def _ear(self, points) -> float:
        p1, p2, p3, p4, p5, p6 = points
        vertical = self._dist(p2, p6) + self._dist(p3, p5)
        horizontal = self._dist(p1, p4)
        if horizontal == 0:
            return None
        return vertical / (2.0 * horizontal)

    def process(self, frame_bgr):
        """Bir kare işler. Döner: (face_detected: bool, ear: float|None)."""
        h, w = frame_bgr.shape[:2]
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        results = self.face_mesh.process(rgb)

        if not results.multi_face_landmarks:
            return False, None

        landmarks = results.multi_face_landmarks[0].landmark

        def pt(idx):
            lm = landmarks[idx]
            return (lm.x * w, lm.y * h)

        try:
            left_ear = self._ear([pt(i) for i in LEFT_EYE])
            right_ear = self._ear([pt(i) for i in RIGHT_EYE])
        except Exception:
            logger.exception("EAR hesaplama hatası")
            return True, None

        ears = [e for e in (left_ear, right_ear) if e is not None]
        if not ears:
            return True, None
        return True, sum(ears) / len(ears)

    def close(self):
        self.face_mesh.close()
