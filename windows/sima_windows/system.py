"""The few Windows calls Sima needs."""
from __future__ import annotations

import ctypes
import sys
import winreg
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32.OpenInputDesktop.restype = wintypes.HANDLE
user32.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
user32.CloseDesktop.argtypes = [wintypes.HANDLE]
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.GetTickCount.restype = wintypes.DWORD

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
LANGUAGES = {0x07: "de", 0x19: "ru", 0x1F: "tr"}


class _LastInput(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def idle_seconds() -> float:
    info = _LastInput(ctypes.sizeof(_LastInput))
    if not user32.GetLastInputInfo(ctypes.byref(info)):
        return 0.0
    return ((kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000


def is_locked() -> bool:
    """The lock screen runs on a desktop that ordinary programs cannot open."""
    desktop = user32.OpenInputDesktop(0, False, 0x0001)
    if not desktop:
        return True
    user32.CloseDesktop(desktop)
    return False


def lock() -> bool:
    return bool(user32.LockWorkStation())


def language() -> str:
    return LANGUAGES.get(kernel32.GetUserDefaultUILanguage() & 0x3FF, "en")


def first_instance() -> bool:
    global _mutex
    _mutex = kernel32.CreateMutexW(None, False, "SimaFaceForDesktop")
    return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS


def sharp_text() -> None:
    try:
        ctypes.WinDLL("shcore").SetProcessDpiAwareness(1)
    except OSError:
        pass


def _command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --hidden'
    return f'"{sys.executable}" -m sima_windows.app --hidden'


def autostart() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return bool(winreg.QueryValueEx(key, "Sima")[0])
    except OSError:
        return False


def set_autostart(on: bool) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        if on:
            winreg.SetValueEx(key, "Sima", 0, winreg.REG_SZ, _command())
        else:
            try:
                winreg.DeleteValue(key, "Sima")
            except FileNotFoundError:
                pass
