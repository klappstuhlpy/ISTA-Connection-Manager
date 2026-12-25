"""Static configuration: app metadata and well-known install paths."""
from __future__ import annotations

APP_NAME = "ISTA Connection Manager"
APP_VERSION = "0.4.0"
REPO_URL = "https://github.com/klappstuhlpy/ISTA-Connection-Manager"

# K+D/CAN adapter (FTDI) settings required by EDIABAS.
COM_PORT = "COM1"
LATENCY_MS = 1

# Supported connection modes (value written into EDIABAS.ini Interface=).
MODE_ENET = "ENET"
MODE_STD_OBD = "STD:OBD"

# Programs that read the INI files at startup.
DIAG_PROCESSES: tuple[str, ...] = (
    "istagui.exe", "inpa.exe", "tool32.exe", "ncsexper.exe", "winkfpt.exe", "ifhsrv32.exe",
)
