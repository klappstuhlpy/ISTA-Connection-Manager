"""Find the Ethernet adapter used for the ENET cable and tell its link state."""
from __future__ import annotations

import ctypes
import winreg
from ctypes import wintypes
from typing import NamedTuple

from .config import MODE_ENET, MODE_STD_OBD

_NET_CLASS = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e972-e325-11ce-bfc1-08002be10318}"
_IF_TYPE_ETHERNET = 6
_IF_UP = 1
_LINK_LOCAL = "169.254."


class Nic(NamedTuple):
    name: str  # Windows connection name, e.g. "Ethernet 5"
    usb: bool
    up: bool
    ips: tuple[str, ...]


def candidates(nics: list[Nic]) -> list[Nic]:
    """USB network adapters, plus any port that currently looks like a car link."""
    # ponytail: any USB LAN adapter (also phone tethering) counts; let the user pick one if that bites.
    return [n for n in nics if n.usb or (n.up and any(ip.startswith(_LINK_LOCAL) for ip in n.ips))]


def status(nics: list[Nic]) -> tuple[str, str, bool]:
    """``(adapter line, link line, connected)``; no adapter leaves the link line empty."""
    found = sorted(candidates(nics), key=lambda n: not n.up)
    if not found:
        return "ENET adapter not plugged in", "", False
    nic = found[0]
    head = f"ENET adapter plugged in ({nic.name})"
    if not nic.up:
        return head, "no link: cable in car? Ignition on?", False
    car = [ip for ip in nic.ips if ip.startswith(_LINK_LOCAL)]
    if car:
        return head, f"connected ({car[0]})", True
    address = nic.ips[0] if nic.ips else "none yet"
    return head, f"IP {address} is not a car address (169.254.x.x)", False


def suggest(nics: list[Nic], kdcan_plugged: bool) -> tuple[str, str] | None:
    """``(mode, reason)`` that fits what is plugged in, or ``None``."""
    if status(nics)[2]:
        return MODE_ENET, "car found on the ENET adapter"
    if kdcan_plugged:  # an ENET adapter without link is just idling
        return MODE_STD_OBD, "K+DCAN adapter plugged in"
    if candidates(nics):
        return MODE_ENET, "ENET adapter plugged in"
    return None


# --- Windows -----------------------------------------------------------------

class _SocketAddress(ctypes.Structure):
    _fields_ = [("sockaddr", ctypes.c_void_p), ("length", ctypes.c_int)]


class _Unicast(ctypes.Structure):
    pass


_Unicast._fields_ = [
    ("length", wintypes.ULONG), ("flags", wintypes.DWORD),
    ("next", ctypes.POINTER(_Unicast)), ("address", _SocketAddress),
]


class _Adapter(ctypes.Structure):
    pass


# Leading fields of IP_ADAPTER_ADDRESSES; the rest is never touched.
_Adapter._fields_ = [
    ("length", wintypes.ULONG), ("index", wintypes.DWORD),
    ("next", ctypes.POINTER(_Adapter)), ("guid", ctypes.c_char_p),
    ("unicast", ctypes.POINTER(_Unicast)), ("anycast", ctypes.c_void_p),
    ("multicast", ctypes.c_void_p), ("dns", ctypes.c_void_p),
    ("dns_suffix", ctypes.c_wchar_p), ("description", ctypes.c_wchar_p),
    ("name", ctypes.c_wchar_p), ("mac", ctypes.c_ubyte * 8),
    ("mac_length", wintypes.ULONG), ("flags", wintypes.ULONG),
    ("mtu", wintypes.ULONG), ("if_type", wintypes.ULONG), ("oper_status", ctypes.c_int),
]


def _usb_guids() -> set[str]:
    """Interface GUIDs of network adapters that hang on USB."""
    result = set()
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _NET_CLASS) as root:
        for i in range(winreg.QueryInfoKey(root)[0]):
            try:
                with winreg.OpenKey(root, winreg.EnumKey(root, i)) as key:
                    device = winreg.QueryValueEx(key, "DeviceInstanceID")[0]
                    guid = winreg.QueryValueEx(key, "NetCfgInstanceId")[0]
            except OSError:
                continue
            if device.upper().startswith("USB\\"):
                result.add(guid.lower())
    return result


def interfaces() -> list[Nic]:
    """Ethernet interfaces present right now."""
    size = wintypes.ULONG(16 * 1024)
    for _ in range(3):
        buffer = ctypes.create_string_buffer(size.value)
        # AF_INET; skip anycast, multicast and DNS entries.
        error = ctypes.windll.iphlpapi.GetAdaptersAddresses(2, 0x2 | 0x4 | 0x8, None, buffer, ctypes.byref(size))
        if error != 111:  # ERROR_BUFFER_OVERFLOW: retry with the returned size
            break
    if error:
        return []

    usb = _usb_guids()
    result = []
    node = ctypes.cast(buffer, ctypes.POINTER(_Adapter))
    while node:
        item = node.contents
        if item.if_type == _IF_TYPE_ETHERNET:
            ips = []
            address = item.unicast
            while address:
                raw = ctypes.string_at(address.contents.address.sockaddr, 8)
                ips.append(".".join(str(b) for b in raw[4:8]))
                address = address.contents.next
            result.append(Nic(
                item.name, item.guid.decode().lower() in usb, item.oper_status == _IF_UP, tuple(ips),
            ))
        node = item.next
    return result
