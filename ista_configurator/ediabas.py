"""Read and update the ``Interface=`` entry inside EDIABAS.ini files.

EDIABAS.ini is a Windows-style INI file in latin-1 encoding. We hand-roll the
parser instead of using ``configparser`` so we can preserve original formatting
(comments, casing, blank lines) when only one value needs to change.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

from .config import EDIABAS_PATHS

_SECTION_NAME = "configuration"
_INTERFACE_KEY = "interface"


def existing_paths(paths: Iterable[Path] = EDIABAS_PATHS) -> list[Path]:
    """Return only the paths that actually exist on disk."""
    return [p for p in paths if p.exists()]


def read_current_interface(paths: Iterable[Path] = EDIABAS_PATHS) -> str | None:
    """Read the currently configured ``Interface`` value from the first existing file.

    Returns ``None`` if no EDIABAS.ini is found or none contains the key.
    """
    for path in existing_paths(paths):
        value = _read_interface(path)
        if value is not None:
            return value
    return None


def update_interface(mode: str, paths: Iterable[Path] = EDIABAS_PATHS) -> list[Path]:
    """Set ``Interface=<mode>`` in every existing EDIABAS.ini under ``paths``.

    Returns the list of files that were touched. Files that do not exist are
    silently skipped.
    """
    touched: list[Path] = []
    for path in existing_paths(paths):
        _write_interface(path, mode)
        touched.append(path)
    return touched


# --- internals ---------------------------------------------------------------

def _read_interface(path: Path) -> str | None:
    lines = path.read_text(encoding="latin-1").splitlines()
    in_section = False
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("[") and stripped.endswith("]"):
            in_section = stripped[1:-1].strip().lower() == _SECTION_NAME
            continue
        if in_section and "=" in stripped:
            key, _, value = stripped.partition("=")
            if key.strip().lower() == _INTERFACE_KEY:
                return value.strip()
    return None


def _write_interface(path: Path, mode: str) -> None:
    lines = path.read_text(encoding="latin-1").splitlines(keepends=True)
    new_line = f"Interface={mode}\n"

    section_start = _find_section(lines, _SECTION_NAME)
    if section_start is None:
        # No [configuration] block at all — append a fresh one.
        if lines and not lines[-1].endswith(("\n", "\r")):
            lines[-1] += "\n"
        lines.extend(["\n", "[configuration]\n", new_line])
    else:
        section_end = _find_next_section(lines, section_start + 1)
        interface_idx = _find_interface_line(lines, section_start + 1, section_end)
        if interface_idx is not None:
            lines[interface_idx] = new_line
        else:
            lines.insert(section_start + 1, new_line)

    path.write_text("".join(lines), encoding="latin-1")


def _find_section(lines: list[str], name: str) -> int | None:
    target = f"[{name}]"
    for i, line in enumerate(lines):
        if line.strip().lower() == target:
            return i
    return None


def _find_next_section(lines: list[str], start: int) -> int:
    for i in range(start, len(lines)):
        s = lines[i].strip()
        if s.startswith("[") and s.endswith("]"):
            return i
    return len(lines)


def _find_interface_line(lines: list[str], start: int, end: int) -> int | None:
    for i in range(start, end):
        stripped = lines[i].lstrip()
        if "=" not in stripped:
            continue
        key, _, _ = stripped.partition("=")
        if key.strip().lower() == _INTERFACE_KEY:
            return i
    return None
