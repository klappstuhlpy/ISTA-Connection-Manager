"""Drive the EasyConnect GUI via pywinauto to apply a connection mode."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Iterable

from pywinauto.application import Application
from pywinauto.mouse import click

from .config import EASYCONNECT_PATHS, MODE_ENET

# Items as they appear in the EasyConnect combo boxes, in display order.
_TYPE_ITEMS = ("STD", "REMOTE", "ENET")
_MODE_ITEMS = ("OBD", "FUNK", "OMITEC", "PASSTHRUD")

# WinForms combobox item height (approx, px). The dropdown is not exposed by
# UIA, so we drive it via mouse clicks at known offsets.
_ITEM_HEIGHT = 18


class EasyConnectNotFound(RuntimeError):
    """Raised when no EasyConnect.exe can be located."""


def find_executable(paths: Iterable[Path] = EASYCONNECT_PATHS) -> Path | None:
    """Return the first existing EasyConnect.exe path, or ``None``."""
    for p in paths:
        if p.exists():
            return p
    return None


def apply_mode(mode: str, auto_modify: bool) -> None:
    """Launch EasyConnect and configure it for ``mode``.

    When ``auto_modify`` is ``True`` the combo boxes are driven automatically and
    the window is closed once the apply button has run. When ``False`` the
    window is left open for the user and the function returns once they close
    it themselves.
    """
    exe = find_executable()
    if exe is None:
        raise EasyConnectNotFound(
            "EasyConnect.exe was not found in the expected locations. "
            "Make sure EDIABAS / EC-APPS is installed."
        )

    app = Application(backend="uia").start(
        cmd_line=str(exe),
        work_dir=str(exe.parent),
    )
    win = app.window(title="EasyConnect")
    win.wait("visible", timeout=20)

    type_box = win.child_window(auto_id="Type", control_type="ComboBox")
    mode_box = win.child_window(auto_id="Mode", control_type="ComboBox")
    check_btn = win.child_window(auto_id="Check", control_type="Button")

    if auto_modify:
        if mode == MODE_ENET:
            _set_combo(type_box, "ENET")
        else:  # STD:OBD
            _set_combo(type_box, "STD")
            time.sleep(0.4)
            _set_combo(mode_box, "OBD")

        time.sleep(0.6)
        check_btn.click_input()
        time.sleep(1.5)

        if win.exists():
            win.close()
    else:
        # User drives EasyConnect manually; we just wait for them to close it.
        win.wait_not("exists", timeout=15 * 60)

    # Give EDIABAS.ini a moment to unlock before we touch it.
    time.sleep(2)


def _set_combo(combo, text: str) -> None:
    """Pick an item from a WinForms ComboBox by simulating a dropdown click.

    The native dropdown isn't reliably exposed via UIA, so we click the arrow
    and then click the n-th item at a fixed pixel offset.
    """
    if text in _TYPE_ITEMS:
        items = _TYPE_ITEMS
    elif text in _MODE_ITEMS:
        items = _MODE_ITEMS
    else:
        raise RuntimeError(f"Unknown combobox item: {text!r}")

    index = items.index(text)

    rect = combo.rectangle()
    # Click the dropdown arrow on the right edge of the combo.
    combo.click_input(coords=(rect.width() - 5, rect.height() // 2))
    time.sleep(0.3)

    start_x = rect.left + 10
    start_y = rect.bottom + 5
    target_y = start_y + index * _ITEM_HEIGHT

    # ENET sits a few px higher than the linear formula predicts.
    if text == "ENET":
        target_y -= 5

    click(coords=(start_x, target_y))
    time.sleep(0.3)
