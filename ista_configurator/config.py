"""Static configuration: app metadata and well-known install paths."""
from __future__ import annotations

from pathlib import Path

APP_NAME = "ISTA Connection Manager"
APP_VERSION = "0.2.0"
REPO_URL = "https://github.com/klappstuhlpy/ISTAConfigurator"

# EDIABAS.ini files we may need to patch.
# C:\EDIABAS\Bin\EDIABAS.ini is handled by EasyConnect itself.
EDIABAS_PATHS: tuple[Path, ...] = (
    Path(r"C:\EC-APPS\INPA\BIN\EDIABAS.ini"),
    Path(r"C:\EC-APPS\ISTA\Ediabas\BIN\EDIABAS.ini"),
)

# Possible locations of the EasyConnect executable.
EASYCONNECT_PATHS: tuple[Path, ...] = (
    Path(r"C:\EDIABAS\EasyConnect.exe"),
    Path(r"C:\EC-APPS\EasyConnect\EasyConnect.exe"),
)

# Supported connection modes (value written into EDIABAS.ini Interface=).
MODE_ENET = "ENET"
MODE_STD_OBD = "STD:OBD"
SUPPORTED_MODES: tuple[str, ...] = (MODE_ENET, MODE_STD_OBD)
