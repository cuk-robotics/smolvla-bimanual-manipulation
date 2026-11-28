"""Launch official LeRobot training with the optional local video DLL runtime."""
from pathlib import Path
import runpy
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "src"))
from cuk_robotics.video_runtime import configure_video_runtime

# Windows DataLoader spawn also executes this file as __mp_main__.
configure_video_runtime(BASE)

if __name__ == "__main__":
    runpy.run_module("lerobot.scripts.lerobot_train", run_name="__main__")
