"""Tk-based GUI for switching the ISTA diagnostic interface."""
from __future__ import annotations

import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import darkdetect
import sv_ttk
from PIL import Image, ImageTk

from . import adapter, ediabas, enet, locate
from .config import (
    APP_NAME,
    APP_VERSION,
    COM_PORT,
    DIAG_PROCESSES,
    LATENCY_MS,
    MODE_ENET,
    MODE_STD_OBD,
    REPO_URL,
)
from .utils import LOGO_PATH, system_tool

WINDOW_WIDTH = 460  # height follows the content
HELP = (
    "ENET: Ethernet (ENET) cable. F-, G- and I-series.\n"
    "STD:OBD: K+DCAN USB cable. E-series and older.\n\n"
    "Before connecting:\n"
    "1. Close ISTA / INPA, then switch here.\n"
    "2. Plug the cable into the PC and the car's OBD port.\n"
    "3. Ignition on (engine off). Use a battery charger for coding.\n\n"
    "K+DCAN needs COM1 and latency 1 ms: use 'Fix adapter'.\n"
    "A .bak copy of each INI is kept from before the first change."
)
POLL_MS = 1000  # how often adapter and INI files are re-read
STEP_MS = 350  # pause per step so the text is readable


def running_diag_programs() -> list[str]:
    out = subprocess.run(
        [system_tool("tasklist.exe"), "/fo", "csv", "/nh"],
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
        self._center()

        sv_ttk.set_theme(darkdetect.theme() or "light")
        style = ttk.Style()
        style.configure("Title.TLabel", font=("Segoe UI", 16, "bold"))
        style.configure("Mode.TLabel", font=("Segoe UI Semibold", 11))

        self.current_mode = tk.StringVar()
        self.status = tk.StringVar(value="Ready")
        self.step_text = tk.StringVar()
        self.busy = False
        self.warning_text = tk.StringVar()
        self.files = locate.known_files()

        self._build_menu()
        self._build_layout()
        self._poll()

    def run(self) -> None:
        self.root.mainloop()

    # --- layout --------------------------------------------------------------

    def _build_menu(self) -> None:
        menubar = tk.Menu(self.root)
        help_menu = tk.Menu(menubar, tearoff=False)
        files_menu = tk.Menu(menubar, tearoff=False)
        files_menu.add_command(label="Add EDIABAS.ini…", command=self._add_file)
        files_menu.add_command(label="Search again", command=self._rescan)
        files_menu.add_command(label="Forget missing files", command=self._forget_missing)
        menubar.add_cascade(label="Files", menu=files_menu)
        help_menu.add_command(label="How to connect", command=self._show_help)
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
        self.mode_buttons = []
        hints = {MODE_ENET: "Ethernet cable\nF/G-series", MODE_STD_OBD: "K+DCAN cable\nE-series"}
        for column, (mode, hint) in enumerate(hints.items()):
            button = ttk.Button(
                buttons, text=mode, width=14, command=lambda m=mode: self._switch(m),
            )
            button.grid(row=0, column=column, padx=8)
            self.mode_buttons.append(button)
            ttk.Label(buttons, text=hint, font=("Segoe UI", 8), justify="center").grid(
                row=1, column=column, pady=(4, 0),
            )

        # One block per cable; refresh() shows the relevant one(s).
        devices = self.devices = ttk.Frame(card)
        devices.pack(pady=(12, 0))
        self.suggest_button = ttk.Button(card, style="Accent.TButton")
        self.enet_box = ttk.Frame(devices)
        self.enet_lines = self._device_lines(self.enet_box)
        self.kdcan_box = ttk.Frame(devices)
        self.kdcan_lines = self._device_lines(self.kdcan_box)
        self.fix_button = ttk.Button(self.kdcan_box, text="Fix adapter (admin)", command=self._fix_adapter)

        ttk.Label(
            card, textvariable=self.warning_text, foreground="orange", wraplength=400,
        ).pack()

        # Progress appears with the first action (see _show_progress).
        self.progress_box = ttk.Frame(card)
        self.progress = ttk.Progressbar(self.progress_box, length=360)
        self.progress.pack()
        ttk.Label(
            self.progress_box, textvariable=self.step_text, font=("Segoe UI", 8),
            wraplength=400, justify="center",
        ).pack(pady=(4, 0))

        self.status_label = ttk.Label(card, textvariable=self.status, wraplength=400)
        self.status_label.pack(pady=(8, 0))

    # --- actions -------------------------------------------------------------

    def refresh(self) -> list[str]:
        """Re-read INI files and cables; return the K+DCAN adapter problems."""
        try:
            found = ediabas.read_interfaces(self.files)
            notes = ediabas.warnings(self.files)
        except OSError as e:
            found, notes = {}, [str(e)]
        modes = set(found.values())
        if not found:
            text = "Current: unknown (no EDIABAS.ini)"
        elif len(modes) == 1:
            text = f"Current: {next(iter(modes)) or 'not set'}"
        else:
            text = "Current: mixed — pick a mode to sync"
        self.current_mode.set(text)

        plugged = adapter.present(adapter.installed(), adapter.active_ports())
        issues = adapter.problems(plugged)
        nics = enet.interfaces()

        # Show a cable's block if the INI files select it or it is plugged in.
        show_enet = MODE_ENET in modes or bool(enet.candidates(nics))
        show_kdcan = MODE_STD_OBD in modes or bool(plugged)
        if not (show_enet or show_kdcan):
            show_enet = show_kdcan = True

        self.enet_box.pack_forget()
        self.kdcan_box.pack_forget()
        if show_enet:
            head, link, connected = enet.status(nics)
            problems = [] if connected else [link]
            self._show_device(self.enet_lines, bool(link), head, link, problems, MODE_ENET, modes)
            # Wide gap between two-line blocks, small one after a lone line.
            self.enet_box.pack(pady=(0, 18 if link else 4))
        if show_kdcan:
            self._show_device(
                self.kdcan_lines, bool(plugged),
                "K+DCAN adapter plugged in" if plugged else "K+DCAN adapter not plugged in",
                f"{COM_PORT}, latency {LATENCY_MS} ms", issues, MODE_STD_OBD, modes,
            )
            self.kdcan_box.pack()
            if not adapter.driver_installed():
                notes.append("FTDI driver not installed: the K+DCAN cable will not work.")
        # The button only exists while there is something to fix.
        if adapter.fixable(plugged) and not self.busy:
            self.fix_button.pack(pady=(6, 0))
        else:
            self.fix_button.pack_forget()

        suggestion = enet.suggest(nics, bool(plugged))
        if suggestion and modes != {suggestion[0]} and found and not self.busy:
            mode, reason = suggestion
            self.suggest_button.configure(
                text=f"Switch to {mode} ({reason})", command=lambda: self._switch(mode),
            )
            self.suggest_button.pack(pady=(8, 0), after=self.devices)
        else:
            self.suggest_button.pack_forget()

        self.warning_text.set("\n".join(f"⚠ {n}" for n in notes))
        return issues

    def _device_lines(self, box: ttk.Frame) -> tuple[ttk.Label, ttk.Label]:
        lines = (ttk.Label(box), ttk.Label(box, wraplength=400, justify="center"))
        for line in lines:
            line.pack()
        return lines

    def _show_device(self, lines, plugged, head, good, problems, mode, modes) -> None:
        """First line: is it plugged in? Second: is it connected / set up right?"""
        title, detail = lines
        title.configure(text=head, foreground="green" if plugged else "orange")
        if not plugged:
            detail.pack_forget()  # an empty label would still take a line
            return
        detail.pack(after=title)
        if modes != {mode}:
            problems = [*problems, f"config is not set to {mode}"]
        detail.configure(
            text="; ".join(problems) if problems else f"{good}, config {mode}",
            foreground="orange" if problems else "green",
        )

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

        self._show_progress()
        self._set_busy(True)
        self._set_status(f"Switching to {mode}…")
        self._run_steps(mode, ediabas.switch_steps(mode, self.files), 0)

    def _run_steps(self, mode: str, steps, written: int) -> None:
        """Show one step, wait, then let the generator write it."""
        try:
            step, total, text = next(steps)
        except StopIteration:
            self.progress.configure(value=self.progress["maximum"])
            self.step_text.set(f"{written} files written")
            self._set_status(f"Switched to {mode}", "green")
            self._set_busy(False)
            return
        except OSError as e:
            self._set_status("Error occurred", "red")
            self._set_busy(False)
            messagebox.showerror("Error", str(e))
            return
        self.progress.configure(maximum=total, value=step - 1)
        self.step_text.set(text)
        self.root.after(STEP_MS, self._run_steps, mode, steps, step)

    def _fix_adapter(self) -> None:
        plugged = adapter.present(adapter.installed(), adapter.active_ports())
        if len(plugged) != 1:
            return
        errors: list[Exception] = []

        def work() -> None:  # no Tk calls in this thread
            try:
                adapter.fix()
            except (OSError, RuntimeError) as e:
                errors.append(e)

        self._show_progress()
        self._set_busy(True)
        self._set_status("Fixing adapter…")
        worker = threading.Thread(target=work, daemon=True)
        worker.start()
        self._watch_fix(worker, plugged[0].instance, errors)

    def _watch_fix(self, worker: threading.Thread, instance: str, errors: list) -> None:
        """Derive progress from the registry: the elevated process reports nothing."""
        if worker.is_alive():
            written = any(
                (a.instance, a.port, a.latency) == (instance, COM_PORT, LATENCY_MS)
                for a in adapter.installed()
            )
            self.progress.configure(maximum=3, value=2 if written else 1)
            self.step_text.set(
                "Restarting adapter…" if written else
                f"Waiting for admin permission, then setting {COM_PORT} and latency {LATENCY_MS} ms…"
            )
            self.root.after(200, self._watch_fix, worker, instance, errors)
            return

        self._set_busy(False)
        if errors:
            self.progress.configure(value=0)
            self.step_text.set("")
            self._set_status("Adapter not changed", "red")
            messagebox.showerror("Error", str(errors[0]))
        else:
            self.progress.configure(maximum=3, value=3)
            self.step_text.set(f"Adapter set to {COM_PORT}, latency {LATENCY_MS} ms")
            self._set_status("Adapter fixed", "green")

    def _show_progress(self) -> None:
        self.progress_box.pack(pady=(8, 0), before=self.status_label)

    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        for button in self.mode_buttons:
            button.state(["disabled" if busy else "!disabled"])
        self.refresh()

    def _poll(self) -> None:
        self.refresh()
        self.root.after(POLL_MS, self._poll)

    # --- helpers -------------------------------------------------------------

    def _set_status(self, text: str, color: str = "") -> None:
        self.status.set(text)
        self.status_label.configure(foreground=color)

    def _center(self) -> None:
        x = (self.root.winfo_screenwidth() - WINDOW_WIDTH) // 2
        y = self.root.winfo_screenheight() // 5
        self.root.geometry(f"+{x}+{y}")
        self.root.minsize(WINDOW_WIDTH, 0)

    def _add_file(self) -> None:
        name = filedialog.askopenfilename(
            title="Select EDIABAS.ini", filetypes=[("EDIABAS.ini", "EDIABAS.ini"), ("INI", "*.ini")],
        )
        if not name:
            return
        if Path(name).name.lower() != "ediabas.ini":
            messagebox.showerror("Error", "Please select a file named EDIABAS.ini.")
            return
        self.files = locate.known_files([Path(name)])
        self.refresh()

    def _rescan(self) -> None:
        self.files = locate.known_files()
        self.refresh()
        self._set_status(f"{len(ediabas.existing_paths(self.files))} EDIABAS.ini found")

    def _forget_missing(self) -> None:
        locate.forget_missing()
        self._rescan()

    def _show_help(self) -> None:
        messagebox.showinfo("How to connect", HELP)

    def _show_about(self) -> None:
        files = "\n".join(
            f"{p}: {mode}" for p, mode in ediabas.read_interfaces(self.files).items()
        ) or "none found"
        messagebox.showinfo(
            "About",
            f"{APP_NAME}\nVersion {APP_VERSION}\n\n{files}\n\nRepository:\n{REPO_URL}",
        )


def main() -> None:
    """Entry point."""
    ConfiguratorGUI().run()
