# This project is a helper to change the connection type for ISTA between K+D/CAN and ENET
# it uses the exisiting EasyConnect program and helps replace the needed lines in the EDIABAS.ini files
# of the installed system
# -------------------- #

import os
import sys
from typing import Literal

import pywinauto
from pywinauto.application import Application
import time
import tkinter as tk
from tkinter import ttk, messagebox
import threading
from PIL import Image, ImageTk  # use PIL for better PNG support
from pywinauto.mouse import click


ACCENT = "#2b78ff"
BG = "#f3f6fb"
TEXT = "#1b1b1b"


def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and PyInstaller """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


LOGO_PATH = resource_path("logo.ico")


class ConfiguratorGUI:

    EDIABAS_PATHS = [
        # r"C:\EDIABAS\Bin\EDIABAS.ini",  this should get handeled by EasyConnect!
        r"C:\EC-APPS\INPA\BIN\EDIABAS.ini",
        r"C:\EC-APPS\ISTA\Ediabas\BIN\EDIABAS.ini"
    ]

    EASYCONNECT_PATHS = [
        r"C:\EDIABAS\EasyConnect.exe",
        r"C:\EC-APPS\EasyConnect\EasyConnect.exe",
    ]

    def __init__(self):
        self.root: tk.Tk | None = None

        self.status_label: tk.Label | None = None
        self.buttons: list[tk.Button] | None = None
        self.mode: str | None = None

    @classmethod
    def find_easyconnect(cls) -> str | None:
        for path in cls.EASYCONNECT_PATHS:
            if os.path.exists(path):
                return path
        return None

    @staticmethod
    def set_combo_text(combo, text: str):
        """Select value in EasyConnect dropdown by real mouse click"""
        combo.click_input()

        # open dropdown
        combo.click_input(coords=(combo.rectangle().width() - 10, combo.rectangle().height()//2))

        # position of first dropdown item
        rect = combo.rectangle()

        start_x = rect.left + 30
        start_y = rect.bottom + 10   # first item appears below combobox
        item_height = 18             # WinForms default

        type_items = ["STD", "REMOTE", "ENET"]
        mode_items = ["OBD", "FUNK", "OMITEC", "PASSTHRUD"]

        if text not in type_items and text not in mode_items:
            raise RuntimeError(f"{text} not known")

        try:
            index = type_items.index(text)
        except:
            index = mode_items.index(text)

        click(coords=(start_x, start_y + index * item_height))

    @staticmethod
    def wait_for_progress(win: pywinauto.WindowSpecification):
        try:
            progress = win.child_window(auto_id="progressBar", control_type="ProgressBar")
        except Exception:
            # no progress bar, just wait a fixed time
            time.sleep(1)
            return

        # Poll until progress bar is gone or disabled
        for _ in range(2):
            if not progress.exists() or not progress.is_enabled():
                break
            time.sleep(0.5)

    def run_easyconnect(self):
        exe = self.find_easyconnect()
        if not exe:
            raise RuntimeError("EasyConnect not found!")

        app = Application(backend="uia").start(cmd_line=exe, work_dir=os.path.dirname(exe))
        win = app.window(title="EasyConnect")
        win.wait("visible", timeout=20)

        type_box = win.child_window(auto_id="Type", control_type="ComboBox")
        mode_box = win.child_window(auto_id="Mode", control_type="ComboBox")
        check_btn = win.child_window(auto_id="Check", control_type="Button")

        # ---- SET VALUES CORRECTLY ----
        if self.mode == "ENET":
            self.set_combo_text(type_box, "ENET")
        else:  # STD:OBD
            self.set_combo_text(type_box, "STD")
            time.sleep(0.4)
            self.set_combo_text(mode_box, "OBD")

        time.sleep(0.6)

        # ---- APPLY ----
        check_btn.click_input()

        # ---- WAIT FOR PROGRESS BAR ----
        self.wait_for_progress(win)

        # ---- CLOSE EASYCONNECT ----
        win.close()
        time.sleep(2)  # allow EDIABAS.ini to unlock

    def center_window(self, w: int, h: int):
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = int((screen_w/2) - (w/2))
        y = int((screen_h/2) - (h/2))
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def switch_connection(self):
        try:
            for b in self.buttons:
                b["state"] = "disabled"

            self.status_label.config(text="Switching connection...", foreground="#555")

            self.run_easyconnect()
            self.post_config_tasks()

            # your future extra tasks here
            self.status_label.config(text=f"Connection switched to {self.mode}", foreground="green")
        except Exception as e:
            self.status_label.config(text="Error occurred", foreground="red")
            messagebox.showerror("Error", str(e))

        finally:
            for b in self.buttons:
                b["state"] = "normal"

    def start_switch(
            self,
            mode: Literal["STD:OBD", "ENET"],
            status_label: tk.Label,
            buttons: list[tk.Button]
    ):
        self.mode = mode
        self.status_label = status_label
        self.buttons = buttons

        threading.Thread(target=self.switch_connection,
                         args=(),
                         daemon=True).start()

    def create_gui(self):
        self.root: tk.Tk = tk.Tk()
        self.root.title("ISTA Connection Manager")
        self.root.configure(bg=BG)

        # Set window icon in the title bar
        icon_image: Image.Image = Image.open(LOGO_PATH)
        icon_image = icon_image.resize((32, 32), Image.LANCZOS)  # 32x32 is standard
        icon = ImageTk.PhotoImage(icon_image)
        self.root.iconphoto(False, icon)  # False = apply to this window only

        self.center_window(440, 340)
        self.root.resizable(False, False)

        style: ttk.Style = ttk.Style()
        style.theme_use("vista")  # best Windows look

        # Card frame
        card: tk.Frame = tk.Frame(self.root, bg=BG, bd=0, highlightthickness=0)
        card.place(relx=0.5, rely=0.5, anchor="center", width=380, height=320)

        # Load and display the logo inside the card
        image: Image.Image = Image.open(LOGO_PATH)
        image = image.resize((80, 80), Image.LANCZOS)  # adjust size to fit nicely
        logo: tk.PhotoImage = ImageTk.PhotoImage(image)

        logo_label: tk.Label = tk.Label(card, image=logo, bg=BG)
        logo_label.image = logo  # keep reference
        logo_label.pack(pady=(15, 5))

        # Title under logo
        title: tk.Label = tk.Label(
            card,
            text="ISTA Connection Manager",
            font=("Segoe UI", 16, "bold"),
            bg=BG,
            fg=TEXT
        )
        title.pack(pady=(0, 5))

        # Subtitle
        subtitle: tk.Label = tk.Label(
            card,
            text="Select diagnostic interface",
            font=("Segoe UI", 10),
            bg=BG,
            fg="#555"
        )
        subtitle.pack(pady=(0, 15))

        # Buttons
        btn_frame: tk.Frame = tk.Frame(card, bg=BG)
        btn_frame.pack(pady=5)

        enet_btn: tk.Button = tk.Button(
            btn_frame,
            text="ENET",
            font=("Segoe UI", 10, "bold"),
            bg=ACCENT,
            fg="white",
            activebackground="#1f5fe0",
            activeforeground="white",
            relief="flat",
            bd=0,
            width=14,
            height=2
        )
        enet_btn.grid(row=0, column=0, padx=8, pady=5)

        obd_btn: tk.Button = tk.Button(
            btn_frame,
            text="STD:OBD",
            font=("Segoe UI", 10, "bold"),
            bg=ACCENT,
            fg="white",
            activebackground="#1f5fe0",
            activeforeground="white",
            relief="flat",
            bd=0,
            width=14,
            height=2
        )
        obd_btn.grid(row=0, column=1, padx=8, pady=5)

        # Status
        status = tk.Label(
            card,
            text="Ready",
            font=("Segoe UI", 9),
            bg=BG,
            fg="#666"
        )
        status.pack(side="bottom", pady=10)

        buttons: list[tk.Button] = [enet_btn, obd_btn]

        enet_btn.config(command=lambda: self.start_switch("ENET", status, buttons))
        obd_btn.config(command=lambda: self.start_switch("STD:OBD", status, buttons))

        self.root.mainloop()

    def post_config_tasks(self):
        for path in self.EDIABAS_PATHS:
            if not os.path.exists(path):
                continue

            with open(path, "r", encoding="latin-1") as f:
                lines = f.readlines()

            in_config = False
            updated = False

            for i, line in enumerate(lines):
                if line.strip().lower() == "[configuration]":
                    in_config = True
                elif line.startswith("[") and line.strip().endswith("]"):
                    in_config = False
                elif in_config and line.lower().replace(" ", "").startswith("interface="):
                    lines[i] = f"Interface={self.mode}\n"
                    updated = True
                    break

            if in_config and not updated:
                # append if Interface not found
                for i, line in enumerate(lines):
                    if line.strip().lower() == "[configuration]":
                        lines.insert(i + 1, f"Interface={self.mode}\n")
                        break

            with open(path, "w", encoding="latin-1") as f:
                f.writelines(lines)


if __name__ == "__main__":
    gui = ConfiguratorGUI()
    gui.create_gui()
