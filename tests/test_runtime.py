"""Exercise the webcam loop without opening a device or touching a desktop."""

import sys
import tempfile
import unittest
from contextlib import ExitStack
from importlib import import_module
from pathlib import Path
from threading import Event
from unittest.mock import Mock, call, patch

import cv2
import numpy as np

import mouse_process
from gesture import detector


class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.desktop = Mock()
        self.desktop.size.return_value = (1920, 1080)
        self.desktop.FailSafeException = type("FailSafeException", (Exception,), {})
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.dict(sys.modules, {"pyautogui": self.desktop}))
        module = import_module("gesture.controller")
        stack.enter_context(patch.object(module, "pyautogui", self.desktop))
        self.clock = stack.enter_context(patch.object(module, "time"))
        self.clock.monotonic.return_value = 10
        self.controller = module.MouseController()
        self.points = [(i, 320, 240) for i in range(21)]
        self.tempdir = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(
            patch.object(module, "__file__", str(self.tempdir / "gesture" / "controller.py"))
        )

    def act(self, name):
        return self.controller.process(name, self.points, 640, 480)

    def test_initial_pointer_position_and_freeze(self):
        self.act("move")
        self.desktop.moveTo.assert_called_once_with(959, 539)
        self.points[8] = (8, 600, 400)
        self.act("stop")
        self.assertEqual(self.desktop.moveTo.call_count, 1)
        self.assertEqual(self.controller.prev_x, 959)
        self.controller.process("none", [], 640, 480)
        self.act("move")
        x, y = self.desktop.moveTo.call_args.args
        self.assertTrue(1900 < x < 1920 and y == 1079)
        self.assertNotEqual((x, y), (1919, 1079))

    def test_click_types(self):
        self.assertEqual(self.act("right_click"), "right_click")
        self.assertIsNone(self.act("double_click"))
        self.clock.monotonic.return_value = 11
        self.assertEqual(self.act("double_click"), "double_click")
        self.desktop.rightClick.assert_called_once()
        self.desktop.doubleClick.assert_called_once()

    def test_screenshot_path_and_cooldown(self):
        self.assertEqual(self.act("screenshot"), "screenshot")
        path = Path(self.desktop.screenshot.call_args.args[0])
        self.assertEqual(path.parent, self.tempdir / "screenshots")
        self.clock.monotonic.return_value = 11.9
        self.assertIsNone(self.act("screenshot"))
        self.desktop.screenshot.assert_called_once()
        self.clock.monotonic.return_value = 12.1
        self.assertEqual(self.act("screenshot"), "screenshot")

    def test_no_action_on_missing_landmarks(self):
        self.desktop.reset_mock()
        self.controller.process("left_click", [], 640, 480)
        self.assertFalse(self.desktop.mock_calls)

    def test_cleanup_on_camera_failure_or_emergency_stop(self):
        for available in [False, True]:
            with (
                self.subTest(available=available),
                patch.object(detector, "HandDetector") as hand,
                patch.object(cv2, "VideoCapture") as camera,
                patch.object(cv2, "destroyAllWindows") as close,
                patch.object(cv2, "imshow") as show,
            ):
                cap = camera.return_value
                cap.isOpened.return_value = available
                frame = np.zeros((480, 640, 3), dtype=np.uint8)
                cap.read.return_value = (True, frame)
                hand.return_value.find_hands.return_value = frame
                hand.return_value.find_landmarks.return_value = []
                hand.return_value.fingers_up.return_value = []
                self.desktop.failSafeCheck.side_effect = self.desktop.FailSafeException
                if available:
                    mouse_process.run_mouse()
                    self.desktop.failSafeCheck.assert_called_once()
                else:
                    with self.assertRaisesRegex(RuntimeError, "Camera unavailable"):
                        mouse_process.run_mouse()
                cap.release.assert_called_once()
                close.assert_called_once()
                hand.return_value.detector.close.assert_called_once()
                show.assert_not_called()


class ActivityTests(unittest.TestCase):
    def test_scroll_throttle_and_order(self):
        with (
            patch.object(mouse_process, "log_activity") as save,
            patch.object(mouse_process, "monotonic", side_effect=[10, 10.5, 11.1]),
        ):
            logger = mouse_process.ActivityLogger(2)
            for action in (None, "scroll_up", "scroll_up", "right_click", "scroll_down"):
                logger.record(action)
            logger.close()
            self.assertEqual(
                save.call_args_list,
                [call(2, "scroll_up"), call(2, "right_click"), call(2, "scroll_down")],
            )
            self.assertFalse(logger.worker.is_alive())

    def test_stalled_database_does_not_block_capture(self):
        started, release = Event(), Event()

        def slow_save(user_id, action):
            started.set()
            release.wait(2)

        with patch.object(mouse_process, "log_activity", side_effect=slow_save) as save:
            logger = mouse_process.ActivityLogger(2)
            try:
                logger.record("double_click")
                self.assertTrue(started.wait(1))
                logger.record("left_click")
                self.assertEqual(save.call_count, 1)
            finally:
                release.set()
                logger.close()
            self.assertEqual(save.call_count, 2)

    def test_db_failure_disables_only_logging(self):
        with patch.object(mouse_process, "log_activity", side_effect=mouse_process.Error()) as save:
            logger = mouse_process.ActivityLogger(2)
            logger.record("left_click")
            logger.worker.join(2)
            self.assertFalse(logger.worker.is_alive())
            logger.record("right_click")
            logger.close()
            save.assert_called_once_with(2, "left_click")
