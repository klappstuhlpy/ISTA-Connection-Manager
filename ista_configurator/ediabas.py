"""Read and write settings inside EDIABAS.ini / obd.ini.

The parser is hand-rolled instead of ``configparser`` so comments, alignment
and line endings survive. Files are latin-1.
"""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Iterable

from .config import COM_PORT, EDIABAS_PATHS, MODE_ENET, MODE_STD_OBD, OBD_INI_PATH


def existing_paths(paths: Iterable[Path] = EDIABAS_PATHS) -> list[Path]:
    """Return only the paths that actually exist on disk."""
    return [p for p in paths if p.exists()]


def read_interfaces(paths: Iterable[Path] = EDIABAS_PATHS) -> dict[Path, str | None]:
    """``Interface`` value of every existing EDIABAS.ini."""
    result: dict[Path, str | None] = {}
    for path in existing_paths(paths):
        lines = _read(path)
        start, end = _section(lines, "configuration")
        i = _find_key(lines, start, end, "interface")
        result[path] = None if i is None else lines[i].partition("=")[2].strip()
    return result


def switch(
    mode: str,
    paths: Iterable[Path] = EDIABAS_PATHS,
    obd_ini: Path = OBD_INI_PATH,
) -> list[Path]:
    """Set up every existing EDIABAS.ini for ``mode``; return the files handled."""
    found = existing_paths(paths)
    if not found:
        raise FileNotFoundError("No EDIABAS.ini found in the known locations.")

    for path in found:
        lines = _read(path)
        _set(lines, "configuration", "Interface", mode)
        if mode == MODE_ENET:
            _drop_stray_header(lines)
            _set(lines, "XEthernet", "RemoteHost", "Autodetect")
        _write(path, lines)

    if mode == MODE_STD_OBD and obd_ini.exists():
        lines = _read(obd_ini)
        _set(lines, "OBD", "Port", COM_PORT.title())  # EDIABAS style: "Com1"
        _write(obd_ini, lines)

    return found


# --- internals ---------------------------------------------------------------

def _read(path: Path) -> list[str]:
    with path.open(encoding="latin-1", newline="") as f:
        return f.read().splitlines(keepends=True)


def _write(path: Path, lines: list[str]) -> None:
    data = "".join(lines).encode("latin-1")
    if data == path.read_bytes():
        return
    backup = path.with_name(path.name + ".bak")
    if not backup.exists():  # keep the oldest, untouched original
        shutil.copy2(path, backup)
    path.write_bytes(data)


def _section(lines: list[str], name: str) -> tuple[int, int]:
    """Line range of a section body; ``(len, len)`` if the section is missing."""
    start = None
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            if start is not None:
                return start, i
            if s[1:-1].strip().lower() == name.lower():
                start = i + 1
    return (len(lines) if start is None else start), len(lines)


def _find_key(lines: list[str], start: int, end: int, key: str) -> int | None:
    for i in range(start, end):
        name, sep, _ = lines[i].partition("=")
        if sep and name.strip().lower() == key.lower():
            return i
    return None


def _set(lines: list[str], section: str, key: str, value: str) -> None:
    eol = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"
    start, end = _section(lines, section)
    i = _find_key(lines, start, end, key)
    if i is not None:
        body = lines[i].rstrip("\r\n")
        name, _, old = body.partition("=")
        pad = old[: len(old) - len(old.lstrip())]
        lines[i] = f"{name}={pad}{value}{lines[i][len(body):]}"
        return
    if lines and not lines[-1].endswith(("\n", "\r")):
        lines[-1] += eol
    has_section = any(line.strip().lower() == f"[{section.lower()}]" for line in lines)
    if has_section:
        lines.insert(start, f"{key}={value}{eol}")
    else:
        lines.extend([eol, f"[{section}]{eol}", f"{key}={value}{eol}"])


def _drop_stray_header(lines: list[str]) -> None:
    """Remove the lone ``Header`` line EasyConnect leaves in ``[XEthernet]``."""
    start, end = _section(lines, "XEthernet")
    for i in reversed(range(start, end)):
        if lines[i].strip() == "Header":
            del lines[i]
