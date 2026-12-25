"""Check and repair COM port and latency timer of the FTDI K+D/CAN adapter."""
from __future__ import annotations

import base64
import re
import subprocess
import winreg
from typing import NamedTuple

from .config import COM_PORT, LATENCY_MS
from .utils import system_tool

_FTDIBUS = r"SYSTEM\CurrentControlSet\Enum\FTDIBUS"
_SERIALCOMM = r"HARDWARE\DEVICEMAP\SERIALCOMM"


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


def driver_installed() -> bool:
    try:
        winreg.CloseKey(winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services\FTDIBUS",
        ))
    except FileNotFoundError:
        return False
    return True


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


def elevated_script(instance: str) -> str:
    """PowerShell that writes COM port + latency and restarts the device.

    It only calls Windows' own tools by absolute path: nothing from this
    program (user-writable) ever runs with admin rights.
    """
    if not re.fullmatch(r"FTDIBUS\\VID_0403[\w+&]*\\0000", instance):
        raise RuntimeError(f"Unexpected device id: {instance}")
    reg, pnputil = system_tool("reg.exe"), system_tool("pnputil.exe")
    key = rf"HKLM\SYSTEM\CurrentControlSet\Enum\{instance}\Device Parameters"
    steps = (
        f"& '{reg}' add '{key}' /v PortName /t REG_SZ /d {COM_PORT} /f",
        f"& '{reg}' add '{key}' /v LatencyTimer /t REG_DWORD /d {LATENCY_MS} /f",
        # The driver reads both values only when the device starts.
        f"& '{pnputil}' /restart-device '{instance}'",
    )
    return "\n".join(f"{step}\nif ($LASTEXITCODE) {{ exit 1 }}" for step in steps)


def fix() -> None:
    """Repair the plugged-in adapter behind a UAC prompt and wait for it."""
    ports = active_ports()
    plugged = present(installed(), ports)
    if len(plugged) != 1:
        raise RuntimeError("Plug in exactly one FTDI adapter.")
    adapter = plugged[0]

    # Refuse to steal the port from another present device.
    if adapter.port != COM_PORT and COM_PORT in ports.values():
        raise RuntimeError(f"{COM_PORT} is already used by another device.")

    powershell = system_tool(r"WindowsPowerShell\v1.0\powershell.exe")
    encoded = base64.b64encode(elevated_script(adapter.instance).encode("utf-16-le")).decode()
    launcher = (
        "$ErrorActionPreference = 'Stop'; "
        f"$p = Start-Process -Verb RunAs -Wait -PassThru -WindowStyle Hidden -FilePath '{powershell}' "
        f"-ArgumentList '-NoProfile -EncodedCommand {encoded}'; exit $p.ExitCode"
    )
    result = subprocess.run(
        [powershell, "-NoProfile", "-Command", launcher],
        capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if result.returncode != 0:
        raise RuntimeError("Adapter fix failed or administrator permission was not granted.")
