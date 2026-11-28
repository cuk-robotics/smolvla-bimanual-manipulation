import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cuk_robotics import video_runtime


class VideoRuntimeTests(unittest.TestCase):
    def test_non_windows_and_missing_configuration_do_not_register_dlls(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(video_runtime.os, "add_dll_directory", create=True) as add:
            with patch.object(video_runtime.sys, "platform", "linux"):
                self.assertIsNone(video_runtime.configure_video_runtime(directory))
            with patch.object(video_runtime.sys, "platform", "win32"):
                self.assertIsNone(video_runtime.configure_video_runtime(directory))
            add.assert_not_called()

    def test_relative_directory_is_registered_once_and_handle_retained(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "configs/local/video_runtime.json"
            config.parent.mkdir(parents=True)
            runtime = root / "private/bin"
            runtime.mkdir(parents=True)
            config.write_text(json.dumps({"ffmpeg_bin_dir": "private/bin"}), encoding="utf-8")
            with patch.object(video_runtime.sys, "platform", "win32"), patch.dict(video_runtime._dll_directory_handles, {}, clear=True), patch.object(video_runtime.os, "add_dll_directory", create=True) as add:
                self.assertEqual(video_runtime.configure_video_runtime(root), runtime.resolve())
                video_runtime.configure_video_runtime(root)
                add.assert_called_once_with(str(runtime.resolve()))
                self.assertIs(video_runtime._dll_directory_handles[str(runtime.resolve())], add.return_value)

    def test_invalid_configuration_and_missing_directory_fail_before_registration(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "configs/local/video_runtime.json"
            config.parent.mkdir(parents=True)
            with patch.object(video_runtime.sys, "platform", "win32"), patch.object(video_runtime.os, "add_dll_directory", create=True) as add:
                for value in ({}, {"ffmpeg_bin_dir": ""}, []):
                    config.write_text(json.dumps(value), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        video_runtime.configure_video_runtime(root)
                config.write_text(json.dumps({"ffmpeg_bin_dir": "absent"}), encoding="utf-8")
                with self.assertRaises(FileNotFoundError):
                    video_runtime.configure_video_runtime(root)
                add.assert_not_called()


if __name__ == "__main__":
    unittest.main()
