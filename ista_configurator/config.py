"""Static configuration: app metadata and well-known install paths."""
from __future__ import annotations

from pathlib import Path

APP_NAME = "ISTA Connection Manager"
APP_VERSION = "0.3.0"
REPO_URL = "https://github.com/klappstuhlpy/ISTAConfigurator"

# Every EDIABAS.ini in use; all are switched together.
EDIABAS_PATHS: tuple[Path, ...] = (
    Path(r"C:\EDIABAS\BIN\EDIABAS.ini"),
    Path(r"C:\EC-APPS\INPA\BIN\EDIABAS.ini"),
    Path(r"C:\EC-APPS\ISTA\Ediabas\BIN\EDIABAS.ini"),
)
OBD_INI_PATH = Path(r"C:\EDIABAS\BIN\obd.ini")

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
