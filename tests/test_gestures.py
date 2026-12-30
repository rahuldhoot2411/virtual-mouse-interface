import importlib
import sys
import unittest
from unittest.mock import Mock, patch

from gesture.mapper import GestureMapper


class GestureTests(unittest.TestCase):
    def setUp(self):
        self.points = [(i, 200, 140) for i in range(21)]
        self.mapper = GestureMapper()

    def test_gesture_guide(self):
        for fingers, expected in [
            ("01000", "move"),
            ("01100", "left_click"),
            ("01110", "right_click"),
            ("11000", "double_click"),
            ("11111", "scroll_up"),
            ("00001", "scroll_down"),
            ("00000", "stop"),
            ("01001", "screenshot"),
            ("10101", "none"),
        ]:
            with self.subTest(fingers=fingers):
                self.assertEqual(
                    self.mapper.get_gesture(list(map(int, fingers)), self.points), expected
                )

    def test_fingertip_distance(self):
        self.points[8] = (8, 230, 140)
        self.assertEqual(self.mapper.get_gesture([0, 1, 1, 0, 0], self.points), "move_precise")
        self.assertEqual(self.mapper.get_gesture([1, 1, 0, 0, 0], self.points), "move")

    def test_incomplete_frame(self):
        self.assertEqual(self.mapper.get_gesture([], []), "none")
        self.assertEqual(self.mapper.get_gesture([1] * 5, self.points[:20]), "none")

    def test_click_cooldown_and_scroll(self):
        desktop = Mock()
        desktop.size.return_value = (1920, 1080)
        with patch.dict(sys.modules, {"pyautogui": desktop}):
            module = importlib.import_module("gesture.controller")
            with patch.object(module, "pyautogui", desktop), patch.object(module, "time") as clock:
                controller = module.MouseController()
                clock.monotonic.side_effect = [10, 10.2, 11, 12]
                args = (self.points, 640, 480)
                self.assertEqual(controller.process("left_click", *args), "left_click")
                self.assertIsNone(controller.process("left_click", *args))
                self.assertEqual(controller.process("left_click", *args), "left_click")
                self.assertEqual(desktop.click.call_count, 2)
                self.assertEqual(controller.process("scroll_down", *args), "scroll_down")
                desktop.scroll.assert_called_once_with(-5)
