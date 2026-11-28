"""Local inference launcher; no editable package install required."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cuk_robotics.teleoperation.inference_gui import main

if __name__ == "__main__":
    main()
