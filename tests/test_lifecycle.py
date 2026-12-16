import importlib.util
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


class LifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = Path(__file__).resolve().parents[1] / "main.py"
        spec = importlib.util.spec_from_file_location("virtual_mouse_app", source)
        cls.app = importlib.util.module_from_spec(spec)
        modules = {
            "cv2": Mock(),
            "mediapipe": Mock(),
            "mediapipe.tasks": SimpleNamespace(python=Mock()),
            "mediapipe.tasks.python": SimpleNamespace(vision=Mock()),
            "numpy": Mock(),
            "pynput.mouse": SimpleNamespace(Controller=Mock(), Button=Mock()),
        }
        with patch.dict(sys.modules, modules), patch.dict(os.environ):
            spec.loader.exec_module(cls.app)

    def test_camera_open_failure_releases_device(self):
        capture = Mock()
        capture.isOpened.return_value = False
        with patch.object(self.app.cv2, "VideoCapture", return_value=capture):
            with self.assertRaisesRegex(RuntimeError, "webcam"):
                self.app.VideoStream()
        capture.release.assert_called_once_with()

    def test_failed_frame_releases_camera_once(self):
        capture = Mock()
        capture.read.return_value = (False, None)
        with patch.object(self.app.cv2, "VideoCapture", return_value=capture):
            stream = self.app.VideoStream().start()
            try:
                self.assertTrue(stream.ready.wait(1))
                self.assertIsNone(stream.read())
            finally:
                stream.stop()
        capture.release.assert_called_once_with()

    def test_reset_releases_held_left_button_once(self):
        mouse = self.app.VirtualMouse.__new__(self.app.VirtualMouse)
        mouse.mouse_ctrl = Mock()
        mouse.is_clicking = mouse.is_right_clicking = True
        mouse.scroll_anchor_y = 0.3
        mouse.reset_actions()
        mouse.reset_actions()
        mouse.mouse_ctrl.release.assert_called_once_with(self.app.Button.left)
        self.assertFalse(mouse.is_clicking)
        self.assertFalse(mouse.is_right_clicking)
        self.assertIsNone(mouse.scroll_anchor_y)

    def test_camera_backend_exception_is_reported_and_device_closed(self):
        capture = Mock()
        failure = OSError("camera backend")
        capture.read.side_effect = failure
        with patch.object(self.app.cv2, "VideoCapture", return_value=capture):
            stream = self.app.VideoStream().start()
            try:
                self.assertTrue(stream.ready.wait(1))
                with self.assertRaisesRegex(RuntimeError, "lettura") as error:
                    stream.read()
                self.assertIs(error.exception.__cause__, failure)
            finally:
                stream.stop()
        capture.release.assert_called_once_with()

    def test_missing_model_fails_before_initializing_input(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(self.app, "VirtualMouse") as mouse:
                with self.assertRaises(FileNotFoundError):
                    self.app.AdvancedSystem(Path(directory) / "missing.task")
                mouse.assert_not_called()

    def test_shutdown_reports_a_blocked_driver(self):
        stream = self.app.VideoStream.__new__(self.app.VideoStream)
        stream.stopped = Mock()
        stream.thread = Mock()
        stream.thread.is_alive.return_value = True
        with self.assertRaisesRegex(RuntimeError, "chiusura"):
            stream.stop()
        stream.stopped.set.assert_called_once()
        stream.thread.join.assert_called_once_with(timeout=self.app.CAMERA_TIMEOUT)
