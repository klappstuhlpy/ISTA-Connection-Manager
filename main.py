# ISTA Connection Manager - A utility for switching diagnostic interfaces
# 
# This tool automates the process of changing the connection type in ISTA diagnostic software
# between K+D/CAN (STD:OBD) and Ethernet (ENET) interfaces. It leverages the existing EasyConnect
# application to configure settings and automatically updates the Interface parameter in EDIABAS.ini
# configuration files across the installed system.
# -------------------- #

import os
import sys
from typing import Literal

import darkdetect
import sv_ttk
from pywinauto.application import Application
import time
import tkinter as tk
from tkinter import ttk, messagebox
import threading
from PIL import Image, ImageTk  # use PIL for better PNG support
from pywinauto.mouse import click


def resource_path(relative_path: str):
    """ Get absolute path to resource, works for dev and PyInstaller"""
    try:
        base_path = sys._MEIPASS  # type: ignore
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


LOGO_PATH = resource_path("logo.ico")


class Tooltip:
    """
    Provides a tooltip for a widget.

    The Tooltip class allows associating a text-based tooltip with a graphical
    widget. The tooltip appears when the mouse hovers over the associated widget
    and disappears when the mouse leaves the widget. It is designed for use in
    GUIs that support tkinter.

    Attributes:
        widget: The graphical widget to which the tooltip is attached.
        text: The message displayed in the tooltip.

    Methods:
        show: Displays the tooltip near the widget when the mouse enters its bounds.
        hide: Hides and destroys the tooltip when the mouse leaves the widget.
    """
    def __init__(self, widget, text: str):
        self.widget = widget
        self.text = text
        self.tip = None

        widget.bind("<Enter>", self.show)
        widget.bind("<Leave>", self.hide)

    def show(self, _=None):
        if self.tip:
            return

        x = self.widget.winfo_rootx() + 35
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 15

        self.tip = tk.Toplevel(self.widget)
        self.tip.overrideredirect(True)
        self.tip.attributes("-topmost", True)

        # Frame with padding and border
        frame = ttk.Frame(self.tip, padding=8, style="Tooltip.TFrame")
        frame.pack()

        # Label inside frame
        label = ttk.Label(
            frame,
            text=self.text,
            font=("Segoe UI", 9),
            justify="left",
            wraplength=600
        )
        label.pack()

        self.tip.geometry(f"+{x}+{y}")

    def hide(self, _=None):
        if self.tip:
            self.tip.destroy()
            self.tip = None


class ConfiguratorGUI:
    """
    Graphical User Interface for managing and switching diagnostic connection modes.

    Provides tools to interact with the ISTA diagnostic suite, switch between different
    connection modes, and apply configurations using the EasyConnect tool. It also handles
    the layout and functionality of the GUI components.

    Attributes:
    EDIABAS_PATHS (list): Predefined paths for locating EDIABAS configuration files.
    EASYCONNECT_PATHS (list): Predefined paths for locating the EasyConnect executable.

    Methods:
    find_easyconnect: Searches for the EasyConnect executable in predefined locations.
    set_combo_text: Interacts with a dropdown menu by simulating mouse clicks.
    wait_for_progress: Waits for a progress bar to complete or disables polling.
    run_easyconnect: Executes EasyConnect with the required configurations and switches
        the connection mode.
    center_window: Centers the application window on the screen based on its dimensions.
    switch_connection: Handles the switching of diagnostic connection modes and updates
        the GUI status accordingly.
    start_switch: Initializes the process to switch connection modes in a separate thread.
    create_gui: Constructs and displays the GUI for managing connection modes.
    post_config_tasks: Executes additional tasks and applies updates to configuration
        files after a connection mode has been switched.
    """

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

        self.status_label: ttk.Label | None = None
        self.buttons: list[tk.Button] | None = None
        self.mode: str | None = None
        self.auto_modify: tk.BooleanVar | None = None

    @classmethod
    def find_easyconnect(cls) -> str | None:
        """Searches for the EasyConnect executable in predefined locations"""
        for path in cls.EASYCONNECT_PATHS:
            if os.path.exists(path):
                return path
        return None

    @staticmethod
    def set_combo_text(combo, text: str):
        """
        Sets the text of a combobox by simulating a dropdown selection.

        The method interacts with a WinForms combobox GUI element by programmatically
        opening its dropdown and selecting an item from it. The selection is based
        on predefined text values. If the provided text is not available among the
        predefined options, an error will be raised.

        Parameters
        ----------
        combo: pywinauto.controls.winforms.ComboBoxWrapper
            The combobox object to be manipulated.
        text: str
            The text value to select from the combobox. Must be one of the
            predefined values in either type_items or mode_items.

        Raises
        ------
        RuntimeError
            If the provided text is not found in predefined values ('type_items' or 'mode_items').
        """
        type_items = ["STD", "REMOTE", "ENET"]
        mode_items = ["OBD", "FUNK", "OMITEC", "PASSTHRUD"]

        # determine which list
        if text in type_items:
            items = type_items
        elif text in mode_items:
            items = mode_items
        else:
            raise RuntimeError(f"{text} not known")

        index = items.index(text)

        # click the dropdown arrow
        rect = combo.rectangle()
        combo.click_input(coords=(rect.width() - 5, rect.height() // 2))
        time.sleep(0.3)

        # calculate y offset
        start_x = rect.left + 10
        start_y = rect.bottom + 5  # first item appears slightly below combo
        item_height = 18           # approximate WinForms item height
        target_y = start_y + index * item_height

        if text == "ENET":
            target_y -= 5

        click(coords=(start_x, target_y))
        time.sleep(0.3)

    def run_easyconnect(self):
        """
        Executes the EasyConnect application, interacts with its UI elements to configure
        connection settings, and closes the application after applying the necessary
        changes. This method is used to automate the configuration of EasyConnect
        based on the specified mode.

        Raises
        ------
        RuntimeError
            If the EasyConnect executable cannot be located.

        Notes
        -----
        The method uses a pre-configured mode to set the connection type. It automates
        the selection of options in the EasyConnect user interface, clicks the apply
        button, waits for the progress bar to complete, and then closes the
        application. The `ENET` and `STD:OBD` modes dictate how the connection type is
        configured. The method assumes the presence of EasyConnect as a `uia` backend
        application.
        """
        exe = self.find_easyconnect()
        if not exe:
            raise RuntimeError("EasyConnect not found!")

        app = Application(backend="uia").start(cmd_line=exe, work_dir=os.path.dirname(exe))
        win = app.window(title="EasyConnect")
        win.wait("visible", timeout=20)

        type_box = win.child_window(auto_id="Type", control_type="ComboBox")
        mode_box = win.child_window(auto_id="Mode", control_type="ComboBox")
        check_btn = win.child_window(auto_id="Check", control_type="Button")

        # ---- AUTO OR MANUAL MODE ----
        if self.auto_modify.get():
            # ---- SET VALUES AUTOMATICALLY ----
            if self.mode == "ENET":
                self.set_combo_text(type_box, "ENET")
            else:  # STD:OBD
                self.set_combo_text(type_box, "STD")
                time.sleep(0.4)
                self.set_combo_text(mode_box, "OBD")

            time.sleep(0.6)

            # ---- APPLY ----
            check_btn.click_input()

            # ---- WAIT FINISHING ----
            time.sleep(1.5)

            # ---- CLOSE EASYCONNECT ----
            if win.exists():
                win.close()
        else:
            # ---- MANUAL MODE ----
            # Just wait until user closes EasyConnect
            win.wait_not("exists", timeout=15)

        time.sleep(2)  # allow EDIABAS.ini to unlock

    def center_window(self, w: int, h: int):
        """
        Centers a window on the screen with the specified width and height.

        This method calculates the center coordinates of the screen and adjusts the
        window's geometry to place it in the center based on the provided width and
        height.

        Parameters
        ----------
        w: int
            The width of the window.
        h: int
            The height of the window.
        """
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = int((screen_w/2) - (w/2))
        y = int((screen_h/2) - (h/2))
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def switch_connection(self):
        """
        Switches the network connection to a different mode and performs necessary configuration tasks.

        This method disables interface buttons, updates the status label, attempts to switch the connection
        using the specified method, and performs post-configuration tasks. In case of an error, it handles
        exceptions gracefully and provides feedback to the user. Finally, it restores the original state
        of the buttons.

        Raises
        ------
            Exception: If an error occurs during the connection switch process.
        """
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
            status_label: ttk.Label,
            buttons: list[tk.Button]
    ):
        """
        Starts the connection switch process based on the provided mode and updates the UI accordingly.

        Parameters
        ----------
        mode: Literal["STD:OBD", "ENET"]
            Connection mode to be initiated. Must be either "STD:OBD" or "ENET".
        status_label: ttk.Label
            A tkinter Label widget used to display the status updates during the process.
        buttons: list[tk.Button]
            A list of tkinter Button widgets to be managed during the connection switch operation.
        """
        self.mode = mode
        self.status_label = status_label
        self.buttons = buttons

        threading.Thread(target=self.switch_connection,
                         args=(),
                         daemon=True).start()

    def create_gui(self):
        """
        Initializes and creates the GUI for the ISTA Connection Manager application.

        The GUI includes a window with a title, an icon, a central card containing a logo image,
        title text, and two buttons for selecting a diagnostic interface. It also displays a
        status label at the bottom and updates button states dynamically based on user interaction.

        Attributes
        ----------
        root: tk.Tk
            The main application window.
        buttons: list[tk.Button]
            A list of buttons used in the interface.
        """
        self.root: tk.Tk = tk.Tk()
        self.root.title("ISTA Connection Manager")

        sv_ttk.set_theme(darkdetect.theme())

        style = ttk.Style()
        style.configure(
            "Tooltip.TFrame",
            borderwidth=1,
            relief="solid"
        )

        # Set the window icon in the title bar
        icon_image: Image.Image = Image.open(LOGO_PATH)
        icon_image = icon_image.resize((32, 32), Image.LANCZOS)  # type:ignore 32x32 is standard
        icon = ImageTk.PhotoImage(icon_image)
        self.root.iconphoto(False, icon)  # type: ignore False = apply to this window only

        self.center_window(440, 340)
        self.root.resizable(False, False)

        # Card frame
        card: tk.Frame = tk.Frame(self.root, bd=0, highlightthickness=0)
        card.place(relx=0.5, rely=0.5, anchor="center", width=380, height=300)

        # Load and display the logo inside the card
        image: Image.Image = Image.open(LOGO_PATH)
        image = image.resize((80, 80), Image.LANCZOS)  # type: ignore adjust size to fit nicely
        logo: tk.PhotoImage = ImageTk.PhotoImage(image)

        logo_label: ttk.Label = ttk.Label(card, image=logo)
        logo_label.image = logo  # keep reference
        logo_label.pack(pady=(15, 5))

        # Title under logo
        title: ttk.Label = ttk.Label(
            card,
            text="ISTA Connection Manager",
            font=("Segoe UI", 16, "bold"),
        )
        title.pack(pady=(0, 5))

        # Subtitle
        subtitle: ttk.Label = ttk.Label(
            card,
            text="Select diagnostic interface",
            font=("Segoe UI", 10),
        )
        subtitle.pack(pady=(0, 15))

        # Buttons
        btn_frame: tk.Frame = tk.Frame(card)
        btn_frame.pack(pady=5)

        enet_btn: ttk.Button = ttk.Button(
            btn_frame,
            text="ENET",
            width=14,
        )
        enet_btn.grid(row=0, column=0, padx=8, pady=5)

        obd_btn: ttk.Button = ttk.Button(
            btn_frame,
            text="STD:OBD",
            width=14,
        )
        obd_btn.grid(row=0, column=1, padx=8, pady=5)

        # Container for auto checkbox + info icon
        toggle_frame: tk.Frame = tk.Frame(card)
        toggle_frame.pack(pady=(10, 0))

        # Auto modify checkbox inside the frame
        self.auto_modify = tk.BooleanVar(value=True)

        auto_cb = ttk.Checkbutton(
            toggle_frame,  # <-- note: parent is toggle_frame, not card
            text="Auto-modify EasyConnect",
            variable=self.auto_modify,
        )
        auto_cb.pack(side="left")

        # Info icon right next to the checkbox
        info_label = ttk.Label(
            toggle_frame,
            text="❔",
            font=("Segoe UI", 10, "bold"),
            cursor="question_arrow"
        )
        info_label.pack(side="left", padx=(4, 0))

        Tooltip(
            info_label,
            "If enabled, the program automatically configures EasyConnect by moving your cursor.\n"
            "While the program is adjusting the settings in EasyConnect, please refrain from moving your cursor.\n\n"
            "If disabled, EasyConnect will open and you can change the settings manually.\n"
            "The program will continue after EasyConnect is closed."
        )

        # Status
        status = ttk.Label(
            card,
            text="Ready",
            font=("Segoe UI", 9),
        )
        status.pack(side="bottom", pady=5)

        buttons: list[tk.Button] = [enet_btn, obd_btn, auto_cb]

        enet_btn.config(command=lambda: self.start_switch("ENET", status, buttons))
        obd_btn.config(command=lambda: self.start_switch("STD:OBD", status, buttons))

        self.root.mainloop()

    def post_config_tasks(self):
        """
        Updates the configuration files in the specified paths by modifying or adding the
        Interface setting under the [configuration] section.

        This method iterates through a predefined set of file paths and updates the
        configuration for each path if it exists. Specifically, it ensures the "Interface"
        setting is set to the current mode of the class. If the "Interface" setting is not
        present in the configuration file under the [configuration] section, this setting
        is appended to the section.
        """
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
