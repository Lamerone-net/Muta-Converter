"""Installation-local paths. A marker makes a bundle independent of the host PC."""
from pathlib import Path
import sys


def app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def is_portable() -> bool:
    return (app_dir() / "portable.ini").is_file()


def bundled_engine(name: str) -> Path | None:
    root = app_dir() / "engines"
    paths = {
        "libreoffice": ("libreoffice/program/soffice.com", "libreoffice/program/soffice.exe",
                        "libreoffice/program/soffice", "libreoffice/Contents/MacOS/soffice"),
        "ffmpeg": ("ffmpeg/bin/ffmpeg.exe", "ffmpeg/bin/ffmpeg"),
        "sevenzip": ("7zip/7z.exe", "7zip/7zz"),
    }
    return next((root / path for path in paths[name] if (root / path).is_file()), None)
