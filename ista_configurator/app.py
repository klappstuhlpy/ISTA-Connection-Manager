"""Tk-based GUI for switching the ISTA diagnostic interface."""
from __future__ import annotations

import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Literal

import darkdetect
import sv_ttk
from PIL import Image, ImageTk

from . import easyconnect, ediabas
from .config import (
    APP_NAME,
    APP_VERSION,
    EASYCONNECT_PATHS,
    EDIABAS_PATHS,
    MODE_ENET,
    MODE_STD_OBD,
    REPO_URL,
)
from .tooltip import Tooltip
from .utils import LOGO_PATH

Mode = Literal["STD:OBD", "ENET"]

WINDOW_SIZE = (460, 440)
CARD_SIZE = (400, 400)


class ConfiguratorGUI:
    """Main window controller."""

    def __init__(self) -> None:
        self.root: tk.Tk | None = None
        self.status_var: tk.StringVar | None = None
        self.status_label: ttk.Label | None = None
        self.current_mode_var: tk.StringVar | None = None
        self.auto_modify_var: tk.BooleanVar | None = None
        self.progress: ttk.Progressbar | None = None
        self.mode_buttons: list[ttk.Button] = []
        self.checkbox: ttk.Checkbutton | None = None
        self._busy = False

    # --- entry point ---------------------------------------------------------

    def run(self) -> None:
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.resizable(False, False)
        self._center(*WINDOW_SIZE)

        sv_ttk.set_theme(darkdetect.theme() or "light")
        self._apply_styles()
        self._set_window_icon()
        self._build_menu()
        self._build_layout()
        self._refresh_current_mode()

        self.root.mainloop()

    # --- styling / chrome ----------------------------------------------------

    def _apply_styles(self) -> None:
        style = ttk.Style()
        style.configure("Tooltip.TFrame", borderwidth=1, relief="solid")
        style.configure("Title.TLabel", font=("Segoe UI", 16, "bold"))
        style.configure("Subtitle.TLabel", font=("Segoe UI", 10))
        style.configure("Mode.TLabel", font=("Segoe UI Semibold", 11))
        style.configure("Status.TLabel", font=("Segoe UI", 9))
        style.configure("Accent.TButton", font=("Segoe UI Semibold", 10))

    def _set_window_icon(self) -> None:
        if not LOGO_PATH.exists():
            return
        img = Image.open(LOGO_PATH).resize((32, 32), Image.Resampling.LANCZOS)
        icon = ImageTk.PhotoImage(img)
        self.root.iconphoto(False, icon)  # type: ignore[arg-type]
        # Keep a reference so the image isn't garbage-collected.
        self.root._icon_ref = icon  # type: ignore[attr-defined]

    def _build_menu(self) -> None:
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=False)
        file_menu.add_command(label="Exit", command=self.root.destroy)
        menubar.add_cascade(label="File", menu=file_menu)

        help_menu = tk.Menu(menubar, tearoff=False)
        help_menu.add_command(label="Refresh current mode", command=self._refresh_current_mode)
        help_menu.add_separator()
        help_menu.add_command(label="About…", command=self._show_about)
        menubar.add_cascade(label="Help", menu=help_menu)

        self.root.config(menu=menubar)

    # --- main layout ---------------------------------------------------------

    def _build_layout(self) -> None:
        card = ttk.Frame(self.root, padding=20)
        card.place(relx=0.5, rely=0.5, anchor="center", width=CARD_SIZE[0], height=CARD_SIZE[1])

        if LOGO_PATH.exists():
            image = Image.open(LOGO_PATH).resize((80, 80), Image.Resampling.LANCZOS)
            logo_img = ImageTk.PhotoImage(image)
            logo_label = ttk.Label(card, image=logo_img)
            logo_label.image = logo_img  # type: ignore[attr-defined] keep ref
            logo_label.pack(pady=(5, 5))

        ttk.Label(card, text=APP_NAME, style="Title.TLabel").pack()
        ttk.Label(card, text="Select diagnostic interface", style="Subtitle.TLabel").pack(pady=(0, 10))

        # Current mode chip
        self.current_mode_var = tk.StringVar(value="Detecting…")
        current_frame = ttk.Frame(card)
        current_frame.pack(pady=(0, 12))
        ttk.Label(current_frame, text="Current:", style="Subtitle.TLabel").pack(side="left")
        ttk.Label(
            current_frame,
            textvariable=self.current_mode_var,
            style="Mode.TLabel",
        ).pack(side="left", padx=(6, 0))

        # Mode buttons
        btn_frame = ttk.Frame(card)
        btn_frame.pack(pady=2)

        enet_btn = ttk.Button(btn_frame, text="ENET", width=14, style="Accent.TButton")
        enet_btn.grid(row=0, column=0, padx=8, pady=5)
        obd_btn = ttk.Button(btn_frame, text="STD:OBD", width=14, style="Accent.TButton")
        obd_btn.grid(row=0, column=1, padx=8, pady=5)

        enet_btn.config(command=lambda: self._start_switch(MODE_ENET))
        obd_btn.config(command=lambda: self._start_switch(MODE_STD_OBD))
        self.mode_buttons = [enet_btn, obd_btn]

        # Progress bar (hidden until busy)
        self.progress = ttk.Progressbar(card, mode="indeterminate", length=260)
        self.progress.pack(pady=(12, 4))
        self.progress.pack_forget()

        # Auto-modify checkbox + info tooltip
        toggle_frame = ttk.Frame(card)
        toggle_frame.pack(pady=(8, 0))

        self.auto_modify_var = tk.BooleanVar(value=True)
        self.checkbox = ttk.Checkbutton(
            toggle_frame,
            text="Auto-modify EasyConnect",
            variable=self.auto_modify_var,
        )
        self.checkbox.pack(side="left")

        info = ttk.Label(toggle_frame, text="❔", cursor="question_arrow")
        info.pack(side="left", padx=(4, 0))
        Tooltip(
            info,
            "If enabled, the program automatically configures EasyConnect by "
            "moving your cursor. While the program is adjusting the settings, "
            "please refrain from moving your cursor.\n\n"
            "If disabled, EasyConnect will open and you can change the "
            "settings manually. The program continues after EasyConnect is closed.",
        )

        # Status line at the bottom of the card
        self.status_var = tk.StringVar(value="Ready")
        self.status_label = ttk.Label(
            card,
            textvariable=self.status_var,
            style="Status.TLabel",
        )
        self.status_label.pack(side="bottom", pady=(10, 0))

    # --- actions -------------------------------------------------------------

    def _start_switch(self, mode: Mode) -> None:
        if self._busy:
            return
        self._set_busy(True)
        self._set_status("Switching connection…")
        threading.Thread(target=self._switch_worker, args=(mode,), daemon=True).start()

    def _switch_worker(self, mode: Mode) -> None:
        try:
            easyconnect.apply_mode(mode, auto_modify=self.auto_modify_var.get())
            touched = ediabas.update_interface(mode)
        except easyconnect.EasyConnectNotFound as e:
            self.root.after(0, self._on_error, str(e))
            return
        except Exception as e:  # noqa: BLE001 - surfaced via messagebox
            self.root.after(0, self._on_error, f"{type(e).__name__}: {e}")
            return

        self.root.after(0, self._on_success, mode, touched)

    def _on_success(self, mode: Mode, touched: list) -> None:
        self._set_busy(False)
        suffix = f" ({len(touched)} file{'s' if len(touched) != 1 else ''} updated)" if touched else ""
        self._set_status(f"Connection switched to {mode}{suffix}", "green")
        self._refresh_current_mode()

    def _on_error(self, message: str) -> None:
        self._set_busy(False)
        self._set_status("Error occurred", "red")
        messagebox.showerror("Error", message)

    def _refresh_current_mode(self) -> None:
        value = ediabas.read_current_interface()
        if value is None:
            self.current_mode_var.set("unknown")
        else:
            self.current_mode_var.set(value)

    # --- helpers -------------------------------------------------------------

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        state = "disabled" if busy else "!disabled"
        for b in self.mode_buttons:
            b.state([state])
        if self.checkbox is not None:
            self.checkbox.state([state])

        if busy:
            self.progress.pack(pady=(12, 4))
            self.progress.start(12)
        else:
            self.progress.stop()
            self.progress.pack_forget()

    def _set_status(self, text: str, color: str | None = None) -> None:
        self.status_var.set(text)
        if self.status_label is not None:
            self.status_label.configure(foreground=color or "")

    def _center(self, w: int, h: int) -> None:
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = (screen_w - w) // 2
        y = (screen_h - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    # --- dialogs -------------------------------------------------------------

    def _show_about(self) -> None:
        ec = easyconnect.find_executable()
        edi = ediabas.existing_paths()

        ec_text = str(ec) if ec else "not found"
        edi_text = "\n  ".join(str(p) for p in edi) if edi else "none found"

        message = (
            f"{APP_NAME}\n"
            f"Version {APP_VERSION}\n\n"
            f"EasyConnect:\n  {ec_text}\n\n"
            f"EDIABAS.ini files:\n  {edi_text}\n\n"
            f"Repository:\n  {REPO_URL}"
        )
        messagebox.showinfo("About", message)


def main() -> None:
    """Console-script entry point."""
    ConfiguratorGUI().run()
