import datetime
import time
from pathlib import Path

import pyautogui

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0


class MouseController:
    def __init__(self):
        self.screen_w, self.screen_h = pyautogui.size()
        self.prev_x, self.prev_y = None, None
        self.smoothening = 8
        self.last_action_time = float("-inf")

        self.click_cooldown = 0.6  # Standard 0.6 seconds between clicks
        self.screenshot_cooldown = 2.0  # Extended 2.0 seconds for screenshots

    def process(self, gesture, landmark_list, frame_w, frame_h):
        if len(landmark_list) < 21 or frame_w <= 0 or frame_h <= 0:
            self.prev_x, self.prev_y = None, None
            return None

        now = time.monotonic()

        # Choose the right timer based on the gesture being attempted
        required_cooldown = (
            self.screenshot_cooldown if gesture == "screenshot" else self.click_cooldown
        )
        can_act = (now - self.last_action_time) > required_cooldown

        if gesture in ("scroll_up", "scroll_down"):
            pyautogui.scroll(5 if gesture == "scroll_up" else -5)
            return gesture

        if gesture == "screenshot" and can_act:
            directory = Path(__file__).resolve().parents[1] / "screenshots"
            directory.mkdir(exist_ok=True)
            timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S_%f")
            pyautogui.screenshot(str(directory / f"screenshot_{timestamp}.png"))
            self.last_action_time = now
            return gesture

        moving = gesture in ("move", "move_precise")
        if not moving and (
            not can_act or gesture not in ("left_click", "right_click", "double_click")
        ):
            return None

        # Smooth only pointer actions. A frozen hand must not move the running average.
        _, ix, iy = landmark_list[8]
        margin = min(80, frame_w // 4, frame_h // 4)
        mapped_x = self._map_value(ix, margin, frame_w - margin, 0, self.screen_w - 1)
        mapped_y = self._map_value(iy, margin, frame_h - margin, 0, self.screen_h - 1)
        if self.prev_x is None:
            self.prev_x, self.prev_y = mapped_x, mapped_y
        self.prev_x += (mapped_x - self.prev_x) / self.smoothening
        self.prev_y += (mapped_y - self.prev_y) / self.smoothening
        x, y = round(self.prev_x), round(self.prev_y)
        # Reserve screen corners for PyAutoGUI's manual emergency stop.
        if x in (0, self.screen_w - 1) and y in (0, self.screen_h - 1):
            x = 1 if x == 0 else self.screen_w - 2

        if moving:
            pyautogui.moveTo(x, y)
            return None
        if gesture == "left_click":
            pyautogui.click(x, y)
        elif gesture == "right_click":
            pyautogui.rightClick(x, y)
        else:
            pyautogui.doubleClick(x, y)
        self.last_action_time = now
        return gesture

    def _map_value(self, value, in_min, in_max, out_min, out_max):
        value = max(in_min, min(in_max, value))
        return int((value - in_min) * (out_max - out_min) / (in_max - in_min) + out_min)
