"""Local webcam loop. Run from the dashboard or use python -m checks.mouse."""

import sys
from contextlib import ExitStack
from queue import Full, Queue
from threading import Thread
from time import monotonic

from mysql.connector import Error

from db.connection import get_connection
from gesture.mapper import GestureMapper

GUIDE = (
    "Index up = Move",
    "Index + middle close = Click",
    "Thumb + index close = Double click",
    "Index + middle + ring = Right click",
    "Open palm = Scroll up",
    "Pinky only = Scroll down",
    "Fist = Freeze",
    "Index + pinky = Screenshot",
    "Q = Quit",
)


def log_activity(user_id, action_type):
    with get_connection() as conn, conn.cursor() as cursor:
        cursor.execute(
            "INSERT INTO activity_logs (user_id, action_type) VALUES (%s, %s)",
            (user_id, action_type),
        )
        conn.commit()


class ActivityLogger:
    """Keep database latency out of the camera and keyboard loop."""

    def __init__(self, user_id):
        self.user_id = user_id
        self.pending = Queue(maxsize=16)
        self.next_scroll = 0.0
        self.worker = Thread(target=self._write, daemon=True)
        self.worker.start()

    def _write(self):
        try:
            while (action := self.pending.get()) is not None:
                log_activity(self.user_id, action)
        except (Error, RuntimeError, ValueError):
            print("Activity logging paused. Check MySQL and restart the controller.")

    def record(self, action):
        if not action or not self.worker.is_alive():
            return
        if action in ("scroll_up", "scroll_down"):
            now = monotonic()
            if now < self.next_scroll:
                return
            self.next_scroll = now + 1.0
        try:
            self.pending.put_nowait(action)
        except Full:
            print("MySQL is slow. Skipping one activity record.")

    def close(self):
        if self.worker.is_alive():
            try:
                self.pending.put(None, timeout=0.2)
            except Full:
                print("Some activity records could not be saved.")
                return
            self.worker.join(timeout=2)
            if self.worker.is_alive():
                print("Activity log still pending at shutdown.")


def run_mouse(user_id=None):
    import cv2
    import pyautogui

    from gesture.controller import MouseController
    from gesture.detector import HandDetector

    mapper = GestureMapper()
    controller = MouseController()
    window = "Virtual Mouse"
    with ExitStack() as resources:
        logger = ActivityLogger(user_id) if user_id is not None else None
        if logger:
            resources.callback(logger.close)
        detector = HandDetector()
        resources.callback(detector.detector.close)
        cap = cv2.VideoCapture(0)
        resources.callback(cap.release)
        resources.callback(cv2.destroyAllWindows)
        print("Press Q in the camera window to stop.")
        if not cap.isOpened():
            raise RuntimeError("Camera unavailable. Check permissions and close other camera apps.")
        while True:
            ok, frame = cap.read()
            if not ok:
                print("Camera stopped sending frames.")
                break
            frame = detector.find_hands(cv2.flip(frame, 1))
            height, width = frame.shape[:2]
            landmarks = detector.find_landmarks(frame)
            gesture = mapper.get_gesture(detector.fingers_up(), landmarks)
            try:
                pyautogui.failSafeCheck()
                action = controller.process(gesture, landmarks, width, height)
            except pyautogui.FailSafeException:
                print("PyAutoGUI fail-safe triggered. Stopping.")
                break
            if logger:
                logger.record(action)

            color = (0, 255, 0) if gesture != "none" else (160, 160, 160)
            cv2.putText(
                frame, f"Gesture: {gesture}", (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2
            )
            for row, line in enumerate(GUIDE):
                cv2.putText(
                    frame,
                    line,
                    (10, 75 + 22 * row),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (210, 210, 210),
                    1,
                )
            cv2.imshow(window, frame)
            key = cv2.waitKey(1) & 0xFF
            if (
                key in (ord("q"), ord("Q"), 27)
                or cv2.getWindowProperty(window, cv2.WND_PROP_VISIBLE) < 1
            ):
                break


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Start from the dashboard or run python -m checks.mouse.")
    try:
        run_mouse(int(sys.argv[1]))
    except (RuntimeError, OSError) as error:
        raise SystemExit(f"Controller stopped: {error}") from None
