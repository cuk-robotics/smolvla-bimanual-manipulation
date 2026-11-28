"""Check training delegation and Windows spawned-worker initialization."""
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


class TrainingEntryTests(unittest.TestCase):
    def test_spawned_main_initializes_runtime_without_starting_training(self):
        with patch("cuk_robotics.video_runtime.configure_video_runtime") as configure, patch("runpy.run_module") as launch, patch.object(sys, "path", list(sys.path)):
            runpy.run_path(str(ROOT / "scripts/run_training.py"), run_name="__mp_main__")
        configure.assert_called_once_with(ROOT)
        launch.assert_not_called()

    def test_main_delegates_to_official_training(self):
        with patch("cuk_robotics.video_runtime.configure_video_runtime") as configure, patch("runpy.run_module") as launch, patch.object(sys, "path", list(sys.path)):
            runpy.run_path(str(ROOT / "scripts/run_training.py"), run_name="__main__")
        configure.assert_called_once_with(ROOT)
        launch.assert_called_once_with("lerobot.scripts.lerobot_train", run_name="__main__")


if __name__ == "__main__":
    unittest.main()
