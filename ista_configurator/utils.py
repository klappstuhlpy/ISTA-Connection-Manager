"""Filesystem helpers that need to work both in source and inside a PyInstaller bundle."""
from __future__ import annotations

import sys
from pathlib import Path


def resource_path(relative: str | Path) -> Path:
    """Resolve a bundled resource to an absolute path.

    PyInstaller unpacks data files into ``sys._MEIPASS`` at runtime; in dev we fall
    back to the current working directory.
    """
    base = Path(getattr(sys, "_MEIPASS", Path.cwd()))
    return base / relative


LOGO_PATH: Path = resource_path("logo.ico")
