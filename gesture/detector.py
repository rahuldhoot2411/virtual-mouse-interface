import hashlib
import urllib.request
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

MODEL_PATH = Path(__file__).resolve().parents[1] / "hand_landmarker.task"
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
MODEL_SHA256 = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"


def ensure_model():
    if not MODEL_PATH.is_file():
        print("Downloading the MediaPipe hand landmark model...")
        try:
            with urllib.request.urlopen(MODEL_URL, timeout=45) as response:
                data = response.read(8_000_000)
        except OSError as error:
            raise RuntimeError(
                "Model download failed. Check your connection or follow the offline setup in README.md."
            ) from error
        if hashlib.sha256(data).hexdigest() != MODEL_SHA256:
            raise RuntimeError("Unexpected download. Check the model URL in README.md.")
        with TemporaryDirectory(dir=MODEL_PATH.parent, prefix=".model-") as stage:
            temp_path = Path(stage) / MODEL_PATH.name
            temp_path.write_bytes(data)
            temp_path.replace(MODEL_PATH)
    if hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest() != MODEL_SHA256:
        raise RuntimeError("Check hand_landmarker.task or remove it and retry.")
    return str(MODEL_PATH)


HAND_CONNECTIONS = [
    (0, 1),
    (1, 2),
    (2, 3),
    (3, 4),
    (0, 5),
    (5, 6),
    (6, 7),
    (7, 8),
    (0, 9),
    (9, 10),
    (10, 11),
    (11, 12),
    (0, 13),
    (13, 14),
    (14, 15),
    (15, 16),
    (0, 17),
    (17, 18),
    (18, 19),
    (19, 20),
    (5, 9),
    (9, 13),
    (13, 17),
]


class HandDetector:
    def __init__(self):
        self.landmark_list = []
        self.results = None

        base_options = python.BaseOptions(model_asset_path=ensure_model())
        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            num_hands=1,
            min_hand_detection_confidence=0.5,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.detector = vision.HandLandmarker.create_from_options(options)

    def find_hands(self, frame, draw=True):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        self.results = self.detector.detect(mp_image)

        if draw and self.results.hand_landmarks:
            h, w, _ = frame.shape
            for hand_landmarks in self.results.hand_landmarks:
                points = [(int(lm.x * w), int(lm.y * h)) for lm in hand_landmarks]

                for start, end in HAND_CONNECTIONS:
                    cv2.line(frame, points[start], points[end], (0, 255, 0), 2)

                for point in points:
                    cv2.circle(frame, point, 5, (255, 0, 255), -1)

        return frame

    def find_landmarks(self, frame):
        self.landmark_list = []
        h, w, _ = frame.shape

        if self.results and self.results.hand_landmarks:
            for hand_landmarks in self.results.hand_landmarks:
                for index, lm in enumerate(hand_landmarks):
                    self.landmark_list.append((index, int(lm.x * w), int(lm.y * h)))

        return self.landmark_list

    def fingers_up(self):
        fingers = []
        if len(self.landmark_list) < 21:
            return fingers

        tip_ids = [4, 8, 12, 16, 20]

        # Use the palm itself as the reference. A horizontal flip reverses
        # both directions, so the thumb test works on either upright hand.
        palm_direction = self.landmark_list[5][1] - self.landmark_list[17][1]
        thumb_direction = self.landmark_list[4][1] - self.landmark_list[3][1]
        fingers.append(int(thumb_direction * palm_direction > 0))

        # 4 fingers — y axis comparison
        for tip in tip_ids[1:]:
            if self.landmark_list[tip][2] < self.landmark_list[tip - 2][2]:
                fingers.append(1)
            else:
                fingers.append(0)

        return fingers
