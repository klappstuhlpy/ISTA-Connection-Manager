"""Check and repair COM port and latency timer of the FTDI K+D/CAN adapter."""
from __future__ import annotations

import subprocess
import sys
import winreg
from pathlib import Path
from typing import NamedTuple

from .config import COM_PORT, LATENCY_MS

_FTDIBUS = r"SYSTEM\CurrentControlSet\Enum\FTDIBUS"
_SERIALCOMM = r"HARDWARE\DEVICEMAP\SERIALCOMM"
FIX_FLAG = "--fix-adapter"


class Adapter(NamedTuple):
    instance: str  # e.g. FTDIBUS\VID_0403+PID_6001+A50285BIA\0000
    port: str | None
    latency: int | None


def _values(key) -> dict:
    result = {}
    for i in range(winreg.QueryInfoKey(key)[1]):
        name, value, _ = winreg.EnumValue(key, i)
        result[name] = value
    return result


def active_ports() -> dict[str, str]:
    """``{device path: COM name}`` of the serial ports present right now."""
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _SERIALCOMM) as key:
            return _values(key)
    except FileNotFoundError:
        return {}


def installed() -> list[Adapter]:
    """Every FTDI adapter instance Windows has ever registered."""
    result = []
    try:
        root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _FTDIBUS)
    except FileNotFoundError:
        return result
    with root:
        for i in range(winreg.QueryInfoKey(root)[0]):
            device = winreg.EnumKey(root, i)
            if not device.upper().startswith("VID_0403"):
                continue
            try:
                with winreg.OpenKey(root, device + r"\0000\Device Parameters") as params:
                    values = _values(params)
            except FileNotFoundError:
                continue
            result.append(Adapter(
                rf"FTDIBUS\{device}\0000", values.get("PortName"), values.get("LatencyTimer"),
            ))
    return result


def present(adapters: list[Adapter], ports: dict[str, str]) -> list[Adapter]:
    """Adapters that are plugged in (their port is listed in SERIALCOMM)."""
    return [a for a in adapters if a.port in ports.values()]


def problems(plugged: list[Adapter]) -> list[str]:
    """Human-readable reasons why the adapter is not ready; empty if it is."""
    if not plugged:
        return ["adapter not plugged in"]
    if len(plugged) > 1:
        return ["more than one FTDI adapter plugged in"]
    result = []
    if plugged[0].port != COM_PORT:
        result.append(f"on {plugged[0].port}, needs {COM_PORT}")
    if plugged[0].latency != LATENCY_MS:
        result.append(f"latency {plugged[0].latency} ms, needs {LATENCY_MS} ms")
    return result


def fixable(plugged: list[Adapter]) -> bool:
    return len(plugged) == 1 and bool(problems(plugged))


def fix() -> None:
    """Write COM port + latency and restart the device. Needs admin rights."""
    ports = active_ports()
    plugged = present(installed(), ports)
    if len(plugged) != 1:
        raise RuntimeError("Plug in exactly one FTDI adapter.")
    adapter = plugged[0]

    # Refuse to steal the port from another present device.
    if adapter.port != COM_PORT and COM_PORT in ports.values():
        raise RuntimeError(f"{COM_PORT} is already used by another device.")

    path = rf"SYSTEM\CurrentControlSet\Enum\{adapter.instance}\Device Parameters"
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, "PortName", 0, winreg.REG_SZ, COM_PORT)
        winreg.SetValueEx(key, "LatencyTimer", 0, winreg.REG_DWORD, LATENCY_MS)

    # The driver reads both values only when the device starts.
    subprocess.run(
        ["pnputil", "/restart-device", adapter.instance],
        check=True, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW,
    )


def fix_elevated() -> None:
    """Re-run this program with ``FIX_FLAG`` behind a UAC prompt and wait."""
    args = [FIX_FLAG]
    if not getattr(sys, "frozen", False):
        args.insert(0, f'"{Path(__file__).resolve().parent.parent / "main.py"}"')

    def quote(text: str) -> str:
        return "'" + text.replace("'", "''") + "'"

    command = (
        f"Start-Process -Verb RunAs -Wait -FilePath {quote(sys.executable)} "
        f"-ArgumentList {quote(' '.join(args))}"
    )
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command", command],
        capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if result.returncode != 0:
        raise RuntimeError("Administrator permission was not granted.")
