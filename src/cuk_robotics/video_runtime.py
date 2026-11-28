"""Register an optional local FFmpeg DLL directory for Windows video decoding."""
import json
import os
from pathlib import Path
import sys


_dll_directory_handles = {}


def configure_video_runtime(project_root):
    """Keep AddDllDirectory handles alive without altering installed packages."""
    if sys.platform != "win32":
        return None
    project_root = Path(project_root)
    config = project_root / "configs/local/video_runtime.json"
    if not config.is_file():
        return None
    settings = json.loads(config.read_text(encoding="utf-8"))
    directory = settings.get("ffmpeg_bin_dir") if isinstance(settings, dict) else None
    if not isinstance(directory, str) or not directory.strip():
        raise ValueError("video_runtime.json requires a nonempty ffmpeg_bin_dir.")
    directory = Path(directory)
    if not directory.is_absolute():
        directory = project_root / directory
    directory = directory.resolve()
    if not directory.is_dir():
        raise FileNotFoundError(f"Configured FFmpeg DLL directory does not exist: {directory}")
    key = str(directory)
    if key not in _dll_directory_handles:
        _dll_directory_handles[key] = os.add_dll_directory(key)
    return directory
