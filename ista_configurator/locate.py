"""Find the EDIABAS.ini files on this PC and remember them between runs."""
from __future__ import annotations

import ctypes
import json
import os
from pathlib import Path
from typing import Iterable

# Install layouts, relative to a drive root.
PATTERNS: tuple[str, ...] = (
    "EDIABAS/BIN",
    "EC-APPS/EDIABAS/BIN",
    "EC-APPS/*/BIN",
    "EC-APPS/*/Ediabas/BIN",
    "ISTA*/Ediabas/BIN",
    "Rheingold/Ediabas/BIN",
    "Program Files*/BMW/*/Ediabas/BIN",
    "Program Files*/BMW/*/*/Ediabas/BIN",
    "ProgramData/BMW/*/Ediabas/BIN",
)
_DRIVE_FIXED = 3


def settings_file() -> Path:
    return Path(os.environ.get("APPDATA", Path.home())) / "ISTAConfigurator" / "files.json"


def fixed_drives() -> list[Path]:
    """Local disks only: network and optical drives can hang the search."""
    kernel32 = ctypes.windll.kernel32
    mask = kernel32.GetLogicalDrives()
    roots = (f"{chr(65 + i)}:\\" for i in range(26) if mask >> i & 1)
    return [Path(r) for r in roots if kernel32.GetDriveTypeW(r) == _DRIVE_FIXED]


def scan(roots: Iterable[Path], path_env: str = "") -> list[Path]:
    """EDIABAS.ini files in the known layouts and in folders listed on PATH."""
    found = [hit for root in roots for p in PATTERNS for hit in root.glob(f"{p}/EDIABAS.ini")]
    found += [Path(d) / "EDIABAS.ini" for d in path_env.split(os.pathsep) if d]
    return _unique(p for p in found if p.is_file())


def load(store: Path) -> list[Path]:
    try:
        return [Path(p) for p in json.loads(store.read_text(encoding="utf-8"))]
    except (OSError, ValueError, TypeError):
        return []


def save(store: Path, files: Iterable[Path]) -> None:
    store.parent.mkdir(parents=True, exist_ok=True)
    store.write_text(json.dumps([str(p) for p in files], indent=1), encoding="utf-8")


def known_files(extra: Iterable[Path] = ()) -> list[Path]:
    """Everything found now, plus everything seen or added before.

    Files that have since vanished stay in the list so they can be reported.
    """
    store = settings_file()
    before = load(store)
    files = _unique([*before, *scan(fixed_drives(), os.environ.get("PATH", "")), *extra])
    if files != before:
        save(store, files)
    return files


def forget_missing() -> None:
    store = settings_file()
    save(store, [p for p in load(store) if p.is_file()])


def _unique(paths: Iterable[Path]) -> list[Path]:
    return list({os.path.normcase(p): p for p in paths}.values())
