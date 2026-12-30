import hashlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from gesture import detector


class VisionTests(unittest.TestCase):
    def test_thumb_is_relative_to_palm(self):
        hand = detector.HandDetector.__new__(detector.HandDetector)
        for sign in [1, -1]:
            for thumb in [0, 1]:
                with self.subTest(direction=sign, thumb=thumb):
                    hand.landmark_list = [(i, 200, 100) for i in range(21)]
                    hand.landmark_list[5] = (5, 200 - sign * 30, 100)
                    hand.landmark_list[4] = (4, 200 + sign * (15 if not thumb else -15), 100)
                    self.assertEqual(hand.fingers_up(), [thumb, 0, 0, 0, 0])

    def test_model_download_and_offline_reuse(self):
        data = b"fixture"
        with (
            TemporaryDirectory() as tmp,
            patch.object(detector, "MODEL_PATH", Path(tmp) / "hand.task"),
            patch.object(detector, "MODEL_SHA256", hashlib.sha256(data).hexdigest()),
            patch.object(
                detector.urllib.request, "urlopen", return_value=io.BytesIO(data)
            ) as fetch,
        ):
            path = Path(detector.ensure_model())
            self.assertEqual(path.read_bytes(), data)
            self.assertEqual(detector.ensure_model(), str(path))
            fetch.assert_called_once()
            path.write_bytes(b"damaged")
            with self.assertRaises(RuntimeError):
                detector.ensure_model()

    def test_bad_download_is_never_installed(self):
        with (
            TemporaryDirectory() as tmp,
            patch.object(detector, "MODEL_PATH", Path(tmp) / "hand.task"),
            patch.object(
                detector.urllib.request,
                "urlopen",
                side_effect=[io.BytesIO(b"partial"), TimeoutError()],
            ),
        ):
            for _ in range(2):
                with self.assertRaises(RuntimeError):
                    detector.ensure_model()
            self.assertFalse(list(Path(tmp).iterdir()))
