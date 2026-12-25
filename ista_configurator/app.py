"""Tk-based GUI for switching the ISTA diagnostic interface."""
from __future__ import annotations

import subprocess
import sys
import tkinter as tk
from tkinter import messagebox, ttk

import darkdetect
import sv_ttk
from PIL import Image, ImageTk

from . import adapter, ediabas
from .config import (
    APP_NAME,
    APP_VERSION,
    DIAG_PROCESSES,
    MODE_ENET,
    MODE_STD_OBD,
    REPO_URL,
)
from .utils import LOGO_PATH

WINDOW_SIZE = (460, 440)


def running_diag_programs() -> list[str]:
    out = subprocess.run(
        ["tasklist", "/fo", "csv", "/nh"],
        capture_output=True, text=True, errors="replace",
        creationflags=subprocess.CREATE_NO_WINDOW,
    ).stdout
    names = {line.split('","')[0].strip('"') for line in out.splitlines()}
    return sorted(n for n in names if n.lower() in DIAG_PROCESSES)


class ConfiguratorGUI:
    """Main window controller."""

    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.resizable(False, False)
        self._center(*WINDOW_SIZE)

        sv_ttk.set_theme(darkdetect.theme() or "light")
        style = ttk.Style()
        style.configure("Title.TLabel", font=("Segoe UI", 16, "bold"))
        style.configure("Mode.TLabel", font=("Segoe UI Semibold", 11))

        self.current_mode = tk.StringVar()
        self.adapter_text = tk.StringVar()
        self.status = tk.StringVar(value="Ready")

        self._build_menu()
        self._build_layout()
        self.refresh()

    def run(self) -> None:
        self.root.mainloop()

    # --- layout --------------------------------------------------------------

    def _build_menu(self) -> None:
        menubar = tk.Menu(self.root)
        help_menu = tk.Menu(menubar, tearoff=False)
        help_menu.add_command(label="Refresh", command=self.refresh)
        help_menu.add_command(label="About…", command=self._show_about)
        menubar.add_cascade(label="Help", menu=help_menu)
        self.root.config(menu=menubar)

    def _build_layout(self) -> None:
        card = ttk.Frame(self.root, padding=20)
        card.pack(fill="both", expand=True)

        if LOGO_PATH.exists():
            image = Image.open(LOGO_PATH).resize((80, 80), Image.Resampling.LANCZOS)
            self._logo = ImageTk.PhotoImage(image)  # keep a reference
            self.root.iconphoto(False, self._logo)
            ttk.Label(card, image=self._logo).pack(pady=5)

        ttk.Label(card, text=APP_NAME, style="Title.TLabel").pack()
        ttk.Label(card, textvariable=self.current_mode, style="Mode.TLabel").pack(pady=10)

        buttons = ttk.Frame(card)
        buttons.pack()
        for column, mode in enumerate((MODE_ENET, MODE_STD_OBD)):
            ttk.Button(
                buttons, text=mode, width=14, command=lambda m=mode: self._switch(m),
            ).grid(row=0, column=column, padx=8)

        self.adapter_label = ttk.Label(card, textvariable=self.adapter_text, wraplength=400)
        self.adapter_label.pack(pady=(20, 6))
        self.fix_button = ttk.Button(card, text="Fix adapter (admin)", command=self._fix_adapter)
        self.fix_button.pack()

        self.status_label = ttk.Label(card, textvariable=self.status, wraplength=400)
        self.status_label.pack(side="bottom")

    # --- actions -------------------------------------------------------------

    def refresh(self) -> list[str]:
        """Re-read INI files and adapter; return the adapter problems."""
        try:
            found = ediabas.read_interfaces()
        except OSError as e:
            found = {}
            self._set_status(str(e), "red")
        modes = set(found.values())
        if not found:
            text = "Current: unknown (no EDIABAS.ini)"
        elif len(modes) == 1:
            text = f"Current: {modes.pop() or 'not set'}"
        else:
            text = "Current: mixed — pick a mode to sync"
        self.current_mode.set(text)

        plugged = adapter.present(adapter.installed(), adapter.active_ports())
        issues = adapter.problems(plugged)
        self.adapter_text.set(
            "K+DCAN adapter: " + ("; ".join(issues) if issues else "OK (COM1, 1 ms)")
        )
        self.adapter_label.configure(foreground="orange" if issues else "green")
        self.fix_button.state(["!disabled" if adapter.fixable(plugged) else "disabled"])
        return issues

    def _switch(self, mode: str) -> None:
        running = running_diag_programs()
        if running and not messagebox.askokcancel(
            "Programs running",
            f"Close these first, they keep the old setting:\n{', '.join(running)}\n\n"
            "Switch anyway?",
        ):
            return

        if mode == MODE_STD_OBD:
            issues = self.refresh()
            if issues and not messagebox.askokcancel(
                "Adapter not ready",
                "\n".join(issues) + "\n\nSwitch anyway?",
            ):
                return

        try:
            touched = ediabas.switch(mode)
        except OSError as e:
            self._set_status("Error occurred", "red")
            messagebox.showerror("Error", str(e))
        else:
            self._set_status(f"Switched to {mode} ({len(touched)} files)", "green")
        self.refresh()

    def _fix_adapter(self) -> None:
        # ponytail: blocks the window while UAC + device restart run; thread it if that annoys.
        try:
            adapter.fix_elevated()
        except (OSError, RuntimeError) as e:
            messagebox.showerror("Error", str(e))
        self.root.after(1500, self.refresh)  # give the port time to reappear

    # --- helpers -------------------------------------------------------------

    def _set_status(self, text: str, color: str = "") -> None:
        self.status.set(text)
        self.status_label.configure(foreground=color)

    def _center(self, w: int, h: int) -> None:
        x = (self.root.winfo_screenwidth() - w) // 2
        y = (self.root.winfo_screenheight() - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _show_about(self) -> None:
        files = "\n  ".join(
            f"{p}: {mode}" for p, mode in ediabas.read_interfaces().items()
        ) or "none found"
        messagebox.showinfo(
            "About",
            f"{APP_NAME}\nVersion {APP_VERSION}\n\nEDIABAS.ini files:\n  {files}\n\n"
            f"Repository:\n  {REPO_URL}",
        )


def _fix_and_exit() -> None:
    """Elevated helper run: fix the adapter, report failures, quit."""
    try:
        adapter.fix()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as e:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Adapter fix failed", str(e))
        sys.exit(1)


def main() -> None:
    """Entry point."""
    if adapter.FIX_FLAG in sys.argv:
        _fix_and_exit()
    else:
        ConfiguratorGUI().run()
