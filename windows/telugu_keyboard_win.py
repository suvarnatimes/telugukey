"""
TeluguKey — Windows System-Wide Dual-Mode Telugu IME (Tanglish + Direct InScript + Skip)
Features:
- Standard Unicode injection (`SendInput` with `KEYEVENTF_UNICODE`)
- Automatic & hotkey-toggled (`Ctrl+Alt+P`) Photoshop / Legacy App Clipboard Fallback Mode
  (`CF_UNICODETEXT` backup -> atomic shaped word copy -> `Ctrl+V` -> restore clipboard)
- Lightweight Win32 System Tray icon (`Shell_NotifyIconW`), global hook (`WH_KEYBOARD_LL`),
  and Windows Startup registration (`HKCU\\...\\Run`)
- Google Input Tools-style Modern Candidate Window (Live Pre-edit + Trie Suggestions)
- Offline Telugu Voice Typing (`F9` / `Ctrl+Alt+V`) powered by `whisper.cpp` (`-l te`)
- Seamless coexistence with native Windows TSF Language Bar IME (`TELUGU_LANGID = 0x044A`)
Pure Python stdlib (ctypes + tkinter + winreg) — zero external dependencies required.
"""

from __future__ import annotations

import atexit
import ctypes
from ctypes import wintypes
from enum import Enum
import os
from pathlib import Path
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional


def _project_root() -> Path:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    return Path(__file__).resolve().parent.parent


ROOT_DIR = _project_root()
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core import __version__  # noqa: E402
from core.telugu_engine import InputMode, TeluguKeyboardEngine, get_keymap_reference  # noqa: E402
from core.voice_typing import VoiceState, VoiceTypingController  # noqa: E402


class OutputMode(str, Enum):
    AUTO = "auto"
    UNICODE = "unicode"
    CLIPBOARD = "clipboard"


# Apps that drop/break Indic conjuncts/vattulu under raw SendInput KEYEVENTF_UNICODE
PHOTOSHOP_LIKE_EXES = frozenset(
    {
        "photoshop.exe",
        "illustrator.exe",
        "afterfx.exe",
        "indesign.exe",
        "adobe premiere pro.exe",
        "premiere.exe",
        "gimp-2.10.exe",
        "gimp-2.99.exe",
        "gimp.exe",
        "coreldrw.exe",
        "affinityphoto.exe",
        "affinitydesigner.exe",
        "affinitypublisher.exe",
    }
)

PHOTOSHOP_TITLE_HINTS = (
    "adobe photoshop",
    "adobe illustrator",
    "adobe after effects",
    "adobe indesign",
    "adobe premiere",
    "coreldraw",
)


def is_creative_app_name(proc_name: str, window_title: str = "") -> bool:
    """Return True when the target process or title matches Photoshop/creative legacy apps."""
    pn = proc_name.strip().lower().replace("\\", "/")
    base = pn.rsplit("/", 1)[-1] if pn else ""
    if base and base in PHOTOSHOP_LIKE_EXES:
        return True
    wt = window_title.strip().lower()
    return any(hint in wt for hint in PHOTOSHOP_TITLE_HINTS)


# Windows API constants
WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_QUIT = 0x0012
WM_CLOSE = 0x0010
WM_DESTROY = 0x0002
WM_COMMAND = 0x0111
WM_USER = 0x0400
WM_TRAYICON = WM_USER + 42
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205
WM_CONTEXTMENU = 0x007B
LLKHF_INJECTED = 0x10

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

GWL_EXSTYLE = -20
GWLP_HWNDPARENT = -8
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040

NIM_ADD = 0x00000000
NIM_MODIFY = 0x00000001
NIM_DELETE = 0x00000002
NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004
IMAGE_ICON = 1
LR_LOADFROMFILE = 0x0010
LR_DEFAULTSIZE = 0x0040
MF_STRING = 0x0000
MF_SEPARATOR = 0x0800
MF_CHECKED = 0x0008
TPM_RIGHTBUTTON = 0x0002
TPM_BOTTOMALIGN = 0x0020
TPM_RETURNCMD = 0x0100
TPM_NONOTIFY = 0x0080

VK_BACK = 0x08
VK_TAB = 0x09
VK_RETURN = 0x0D
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_CAPITAL = 0x14
VK_ESCAPE = 0x1B
VK_SPACE = 0x20
VK_PRIOR = 0x21
VK_NEXT = 0x22
VK_END = 0x23
VK_HOME = 0x24
VK_LEFT = 0x25
VK_UP = 0x26
VK_RIGHT = 0x27
VK_DOWN = 0x28
VK_DELETE = 0x2E
VK_P = 0x50
VK_V = 0x56
VK_LWIN = 0x5B
VK_RWIN = 0x5C
VK_LSHIFT = 0xA0
VK_F9 = 0x78

NAV_ARROW_VKS = {VK_LEFT, VK_RIGHT, VK_UP, VK_DOWN}
NAV_RESET_VKS = {VK_PRIOR, VK_NEXT, VK_END, VK_HOME, VK_DELETE}

TELUGU_LANGID = 0x044A
STARTUP_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_REG_NAME = "TeluguKey"

# Win32 DLL bindings (only instantiated on Windows so syntax/unit tests run on Linux too)
IS_WINDOWS = os.name == "nt"
user32 = None
kernel32 = None
shell32 = None
HOOKPROC = None
WNDPROC = None

ULONG_PTR = ctypes.c_size_t


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", _INPUT_UNION)]


class GUITHREADINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("hwndActive", wintypes.HWND),
        ("hwndFocus", wintypes.HWND),
        ("hwndCapture", wintypes.HWND),
        ("hwndMenuOwner", wintypes.HWND),
        ("hwndMoveSize", wintypes.HWND),
        ("hwndCaret", wintypes.HWND),
        ("rcCaret", wintypes.RECT),
    ]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", wintypes.WCHAR * 128),
    ]


if IS_WINDOWS:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)

    HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
    WNDPROC = ctypes.WINFUNCTYPE(
        ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
    )

    class WNDCLASSEXW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.UINT),
            ("style", wintypes.UINT),
            ("lpfnWndProc", WNDPROC),
            ("cbClsExtra", ctypes.c_int),
            ("cbWndExtra", ctypes.c_int),
            ("hInstance", wintypes.HINSTANCE),
            ("hIcon", wintypes.HICON),
            ("hCursor", wintypes.HANDLE),
            ("hbrBackground", wintypes.HBRUSH),
            ("lpszMenuName", wintypes.LPCWSTR),
            ("lpszClassName", wintypes.LPCWSTR),
            ("hIconSm", wintypes.HICON),
        ]

    user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
    user32.SetWindowsHookExW.restype = wintypes.HHOOK
    user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
    user32.CallNextHookEx.restype = ctypes.c_ssize_t
    user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
    user32.UnhookWindowsHookEx.restype = wintypes.BOOL
    user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
    user32.SendInput.restype = wintypes.UINT
    user32.ToUnicode.argtypes = [
        wintypes.UINT,
        wintypes.UINT,
        ctypes.POINTER(ctypes.c_ubyte),
        wintypes.LPWSTR,
        ctypes.c_int,
        wintypes.UINT,
    ]
    user32.ToUnicode.restype = ctypes.c_int
    user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    user32.GetAsyncKeyState.restype = wintypes.SHORT
    user32.GetKeyState.argtypes = [ctypes.c_int]
    user32.GetKeyState.restype = wintypes.SHORT
    user32.PostThreadMessageW.argtypes = [
        wintypes.DWORD,
        wintypes.UINT,
        wintypes.WPARAM,
        wintypes.LPARAM,
    ]
    user32.PostThreadMessageW.restype = wintypes.BOOL
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.GetKeyboardLayout.argtypes = [wintypes.DWORD]
    user32.GetKeyboardLayout.restype = wintypes.HKL
    user32.GetGUIThreadInfo.argtypes = [wintypes.DWORD, ctypes.POINTER(GUITHREADINFO)]
    user32.GetGUIThreadInfo.restype = wintypes.BOOL
    user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    user32.ClientToScreen.restype = wintypes.BOOL
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.CloseClipboard.restype = wintypes.BOOL
    user32.EmptyClipboard.restype = wintypes.BOOL
    user32.GetClipboardData.argtypes = [wintypes.UINT]
    user32.GetClipboardData.restype = wintypes.HANDLE
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE
    user32.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
    user32.IsClipboardFormatAvailable.restype = wintypes.BOOL
    user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.DefWindowProcW.restype = ctypes.c_ssize_t
    user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
    user32.RegisterClassExW.restype = wintypes.ATOM
    user32.CreateWindowExW.argtypes = [
        wintypes.DWORD,
        wintypes.LPCWSTR,
        wintypes.LPCWSTR,
        wintypes.DWORD,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.HWND,
        wintypes.HMENU,
        wintypes.HINSTANCE,
        wintypes.LPVOID,
    ]
    user32.CreateWindowExW.restype = wintypes.HWND
    user32.DestroyWindow.argtypes = [wintypes.HWND]
    user32.DestroyWindow.restype = wintypes.BOOL
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.PostMessageW.restype = wintypes.BOOL
    user32.LoadImageW.argtypes = [
        wintypes.HINSTANCE,
        wintypes.LPCWSTR,
        wintypes.UINT,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    user32.LoadImageW.restype = wintypes.HANDLE
    user32.CreatePopupMenu.restype = wintypes.HMENU
    user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ULONG_PTR, wintypes.LPCWSTR]
    user32.AppendMenuW.restype = wintypes.BOOL
    user32.TrackPopupMenu.argtypes = [
        wintypes.HMENU,
        wintypes.UINT,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.HWND,
        ctypes.POINTER(wintypes.RECT),
    ]
    user32.TrackPopupMenu.restype = wintypes.BOOL
    user32.DestroyMenu.argtypes = [wintypes.HMENU]
    user32.DestroyMenu.restype = wintypes.BOOL
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.restype = wintypes.BOOL
    user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    user32.GetCursorPos.restype = wintypes.BOOL

    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL
    kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalFree.restype = wintypes.HGLOBAL

    shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
    shell32.Shell_NotifyIconW.restype = wintypes.BOOL


# ---------------------------------------------------------------------------
# Startup Registration (HKCU\...\Run)
# ---------------------------------------------------------------------------


def _startup_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    return f'"{sys.executable}" "{Path(__file__).resolve()}"'


def is_startup_enabled() -> bool:
    if not IS_WINDOWS:
        return False
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_REG_PATH, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, STARTUP_REG_NAME)
            return True
    except OSError:
        return False


def set_startup_enabled(enabled: bool) -> bool:
    if not IS_WINDOWS:
        return False
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, STARTUP_REG_PATH, 0, winreg.KEY_SET_VALUE
        ) as key:
            if enabled:
                winreg.SetValueEx(key, STARTUP_REG_NAME, 0, winreg.REG_SZ, _startup_command())
            else:
                try:
                    winreg.DeleteValue(key, STARTUP_REG_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


# ---------------------------------------------------------------------------
# Foreground Process / Layout Detection & Input Injection
# ---------------------------------------------------------------------------


def is_native_telugu_layout_active(hwnd: int | None = None) -> bool:
    """Return True when the foreground window uses a native Windows Telugu Language Bar layout."""
    if not IS_WINDOWS:
        return False
    fg = hwnd or user32.GetForegroundWindow()
    if not fg:
        return False
    tid = user32.GetWindowThreadProcessId(fg, None)
    if not tid:
        return False
    hkl = int(user32.GetKeyboardLayout(tid))
    return (hkl & 0xFFFF) == TELUGU_LANGID


def get_foreground_app_info(hwnd: int | None = None) -> tuple[str, str]:
    """Return `(process_exe_name, window_title)` for the active window."""
    if not IS_WINDOWS:
        return ("", "")
    fg = hwnd or user32.GetForegroundWindow()
    if not fg:
        return ("", "")

    title_buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(fg, title_buf, 256)
    title = title_buf.value

    pid = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(fg, ctypes.byref(pid))
    proc_name = ""
    if pid.value:
        hproc = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
        if hproc:
            try:
                buf = ctypes.create_unicode_buffer(512)
                size = wintypes.DWORD(512)
                if kernel32.QueryFullProcessImageNameW(hproc, 0, buf, ctypes.byref(size)):
                    proc_name = Path(buf.value).name
            finally:
                kernel32.CloseHandle(hproc)
    return (proc_name, title)


def send_diff(backspaces: int, text: str) -> None:
    """Send backspaces and UTF-16LE Unicode text in a single atomic SendInput batch."""
    if not IS_WINDOWS:
        return
    events = []
    for _ in range(max(0, backspaces)):
        events.append(INPUT(type=INPUT_KEYBOARD, union=_INPUT_UNION(ki=KEYBDINPUT(wVk=VK_BACK))))
        events.append(
            INPUT(
                type=INPUT_KEYBOARD,
                union=_INPUT_UNION(ki=KEYBDINPUT(wVk=VK_BACK, dwFlags=KEYEVENTF_KEYUP)),
            )
        )

    if text:
        utf16 = text.encode("utf-16-le")
        for i in range(0, len(utf16), 2):
            code_unit = int.from_bytes(utf16[i : i + 2], "little")
            events.append(
                INPUT(
                    type=INPUT_KEYBOARD,
                    union=_INPUT_UNION(ki=KEYBDINPUT(wScan=code_unit, dwFlags=KEYEVENTF_UNICODE)),
                )
            )
            events.append(
                INPUT(
                    type=INPUT_KEYBOARD,
                    union=_INPUT_UNION(
                        ki=KEYBDINPUT(wScan=code_unit, dwFlags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP)
                    ),
                )
            )

    if not events:
        return
    arr = (INPUT * len(events))(*events)
    user32.SendInput(len(events), arr, ctypes.sizeof(INPUT))


def _open_clipboard_retry(retries: int = 12, delay: float = 0.008) -> bool:
    for _ in range(retries):
        if user32.OpenClipboard(None):
            return True
        time.sleep(delay)
    return False


def _get_clipboard_unicode() -> Optional[str]:
    if not user32.IsClipboardFormatAvailable(CF_UNICODETEXT):
        return None
    handle = user32.GetClipboardData(CF_UNICODETEXT)
    if not handle:
        return None
    ptr = kernel32.GlobalLock(handle)
    if not ptr:
        return None
    try:
        return ctypes.wstring_at(ptr)
    finally:
        kernel32.GlobalUnlock(handle)


def _set_clipboard_unicode(text: str) -> bool:
    data = (text + "\x00").encode("utf-16-le")
    hmem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
    if not hmem:
        return False
    ptr = kernel32.GlobalLock(hmem)
    if not ptr:
        kernel32.GlobalFree(hmem)
        return False
    try:
        ctypes.memmove(ptr, data, len(data))
    finally:
        kernel32.GlobalUnlock(hmem)

    if not user32.EmptyClipboard():
        kernel32.GlobalFree(hmem)
        return False
    if not user32.SetClipboardData(CF_UNICODETEXT, hmem):
        kernel32.GlobalFree(hmem)
        return False
    # Ownership transferred to the OS after successful SetClipboardData
    return True


def _send_ctrl_v() -> None:
    events = (INPUT * 4)(
        INPUT(type=INPUT_KEYBOARD, union=_INPUT_UNION(ki=KEYBDINPUT(wVk=VK_CONTROL))),
        INPUT(type=INPUT_KEYBOARD, union=_INPUT_UNION(ki=KEYBDINPUT(wVk=VK_V))),
        INPUT(
            type=INPUT_KEYBOARD,
            union=_INPUT_UNION(ki=KEYBDINPUT(wVk=VK_V, dwFlags=KEYEVENTF_KEYUP)),
        ),
        INPUT(
            type=INPUT_KEYBOARD,
            union=_INPUT_UNION(ki=KEYBDINPUT(wVk=VK_CONTROL, dwFlags=KEYEVENTF_KEYUP)),
        ),
    )
    user32.SendInput(4, events, ctypes.sizeof(INPUT))


class ClipboardPasteWorker:
    """
    Serialized async worker for Photoshop / Legacy App Clipboard Fallback Mode.
    Runs off the WH_KEYBOARD_LL thread so Windows never times out the hook.

    Sequence: CF_UNICODETEXT backup -> optional backspaces -> copy Telugu word
              -> simulate Ctrl+V -> brief wait -> restore original clipboard.
    """

    def __init__(self) -> None:
        self._queue: queue.Queue[tuple[int, str] | None] = queue.Queue()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def enqueue(self, backspaces: int, text: str) -> None:
        if backspaces > 0 or text:
            self._queue.put((backspaces, text))

    def stop(self) -> None:
        self._queue.put(None)

    def _run(self) -> None:
        while True:
            item = self._queue.get()
            if item is None:
                return
            backspaces, text = item
            try:
                self._paste_once(backspaces, text)
            except Exception:
                # Fallback to direct SendInput if clipboard access fails
                send_diff(backspaces, text)

    def _paste_once(self, backspaces: int, text: str) -> None:
        if not IS_WINDOWS:
            return
        if backspaces > 0:
            send_diff(backspaces, "")
            time.sleep(0.015)
        if not text:
            return

        if not _open_clipboard_retry():
            send_diff(0, text)
            return
        saved: Optional[str] = None
        try:
            saved = _get_clipboard_unicode()
            copied = _set_clipboard_unicode(text)
        finally:
            user32.CloseClipboard()

        if not copied:
            send_diff(0, text)
            return

        _send_ctrl_v()
        # Allow Photoshop (World-Ready Layout) / Illustrator to read clipboard before restore
        time.sleep(0.11)

        if saved is not None and _open_clipboard_retry(retries=8, delay=0.01):
            try:
                _set_clipboard_unicode(saved)
            finally:
                user32.CloseClipboard()


def vk_to_char(vk: int, scan: int, shift_down: bool, respect_capslock: bool = False) -> str:
    """Translate virtual key to Unicode character using async modifier state."""
    if not IS_WINDOWS:
        return ""
    state = (ctypes.c_ubyte * 256)()
    if shift_down:
        state[VK_SHIFT] = 0x80
        state[VK_LSHIFT] = 0x80
    if respect_capslock and (user32.GetKeyState(VK_CAPITAL) & 0x0001):
        state[VK_CAPITAL] = 0x01

    buf = ctypes.create_unicode_buffer(8)
    rc = user32.ToUnicode(vk, scan, state, buf, 8, 0x4)
    if rc == 0:
        rc = user32.ToUnicode(vk, scan, state, buf, 8, 0)
    if rc == 1:
        return buf.value
    return ""


def get_caret_screen_pos() -> tuple[int, int] | None:
    """Return screen (x, y) under the active Windows caret if available."""
    if not IS_WINDOWS:
        return None
    fg = user32.GetForegroundWindow()
    if not fg:
        return None
    tid = user32.GetWindowThreadProcessId(fg, None)
    gti = GUITHREADINFO()
    gti.cbSize = ctypes.sizeof(GUITHREADINFO)
    if not user32.GetGUIThreadInfo(tid, ctypes.byref(gti)):
        return None
    if not gti.hwndCaret:
        return None
    rc = gti.rcCaret
    if rc.left == 0 and rc.top == 0 and rc.right == 0 and rc.bottom == 0:
        return None
    pt = wintypes.POINT(rc.left, rc.bottom)
    if not user32.ClientToScreen(gti.hwndCaret, ctypes.byref(pt)):
        return None
    if pt.x == 0 and pt.y == 0:
        return None
    return (pt.x, pt.y + 6)


def make_noactivate_topmost(win: tk.Toplevel) -> None:
    """Apply WS_EX_NOACTIVATE + WS_EX_TOOLWINDOW and detach owner so popup never steals focus."""
    if not IS_WINDOWS:
        return
    try:
        win.update_idletasks()
        hwnd = win.winfo_id()
        if hasattr(user32, "GetWindowLongPtrW"):
            style = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
            user32.SetWindowLongPtrW(
                hwnd, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST
            )
            user32.SetWindowLongPtrW(hwnd, GWLP_HWNDPARENT, 0)
        else:
            style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            user32.SetWindowLongW(
                hwnd, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST
            )
            user32.SetWindowLongW(hwnd, GWLP_HWNDPARENT, 0)
        user32.SetWindowPos(
            hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
        )
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Pure-ctypes Win32 System Tray Icon
# ---------------------------------------------------------------------------


class Win32TrayIcon:
    """Lightweight Win32 notification area icon with dynamic context menu."""

    CMD_TANGLISH = 1001
    CMD_INSCRIPT = 1002
    CMD_ENGLISH = 1003
    CMD_OUT_AUTO = 1010
    CMD_OUT_UNICODE = 1011
    CMD_OUT_CLIPBOARD = 1012
    CMD_VOICE = 1020
    CMD_STARTUP = 1021
    CMD_TOGGLE_HUD = 1030
    CMD_HELP = 1031
    CMD_EXIT = 1099

    def __init__(
        self,
        icon_path: Path,
        get_state: Callable[[], dict],
        on_command: Callable[[int], None],
    ) -> None:
        self._icon_path = icon_path
        self._get_state = get_state
        self._on_command = on_command
        self._hwnd = None
        self._wndproc = None
        self._nid = None
        self._hicon = None
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if not IS_WINDOWS:
            return
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if not IS_WINDOWS:
            return
        if self._nid is not None:
            try:
                shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self._nid))
            except Exception:
                pass
            self._nid = None
        if self._hwnd:
            try:
                user32.PostMessageW(self._hwnd, WM_CLOSE, 0, 0)
            except Exception:
                pass
            self._hwnd = None

    def update_tooltip(self, tip: str) -> None:
        if not IS_WINDOWS or self._nid is None:
            return
        self._nid.szTip = tip[:127]
        self._nid.uFlags = NIF_TIP
        try:
            shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(self._nid))
        except Exception:
            pass

    def _show_menu(self, hwnd: int) -> None:
        st = self._get_state()
        mode: InputMode = st["mode"]
        out_mode: OutputMode = st["output_mode"]
        startup: bool = st["startup"]

        menu = user32.CreatePopupMenu()
        if not menu:
            return
        try:
            user32.AppendMenuW(
                menu,
                MF_STRING | (MF_CHECKED if mode == InputMode.TANGLISH else 0),
                self.CMD_TANGLISH,
                "Tanglish Phonetic (తె)",
            )
            user32.AppendMenuW(
                menu,
                MF_STRING | (MF_CHECKED if mode == InputMode.INSCRIPT else 0),
                self.CMD_INSCRIPT,
                "Direct InScript (అ)",
            )
            user32.AppendMenuW(
                menu,
                MF_STRING | (MF_CHECKED if mode == InputMode.ENGLISH else 0),
                self.CMD_ENGLISH,
                "English Skip (EN)",
            )
            user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
            user32.AppendMenuW(
                menu,
                MF_STRING | (MF_CHECKED if out_mode == OutputMode.AUTO else 0),
                self.CMD_OUT_AUTO,
                "Output: Auto (Photoshop Paste)",
            )
            user32.AppendMenuW(
                menu,
                MF_STRING | (MF_CHECKED if out_mode == OutputMode.UNICODE else 0),
                self.CMD_OUT_UNICODE,
                "Output: Direct Unicode",
            )
            user32.AppendMenuW(
                menu,
                MF_STRING | (MF_CHECKED if out_mode == OutputMode.CLIPBOARD else 0),
                self.CMD_OUT_CLIPBOARD,
                "Output: Force Clipboard Paste (Ctrl+Alt+P)",
            )
            user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
            user32.AppendMenuW(menu, MF_STRING, self.CMD_VOICE, "Voice Typing (F9)")
            user32.AppendMenuW(
                menu,
                MF_STRING | (MF_CHECKED if startup else 0),
                self.CMD_STARTUP,
                "Start with Windows",
            )
            user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
            user32.AppendMenuW(menu, MF_STRING, self.CMD_TOGGLE_HUD, "Show / Hide Floating HUD")
            user32.AppendMenuW(menu, MF_STRING, self.CMD_HELP, "Keymap Reference (?)")
            user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
            user32.AppendMenuW(menu, MF_STRING, self.CMD_EXIT, "Exit TeluguKey")

            pt = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            user32.SetForegroundWindow(hwnd)
            cmd = user32.TrackPopupMenu(
                menu,
                TPM_RIGHTBUTTON | TPM_BOTTOMALIGN | TPM_RETURNCMD | TPM_NONOTIFY,
                pt.x,
                pt.y,
                0,
                hwnd,
                None,
            )
            if cmd:
                self._on_command(int(cmd))
        finally:
            user32.DestroyMenu(menu)

    def _loop(self) -> None:
        class_name = "TeluguKeyTrayWindow"
        hinst = kernel32.GetModuleHandleW(None)

        def _wnd_proc(hwnd, msg, wparam, lparam):
            if msg == WM_TRAYICON:
                if lparam == WM_LBUTTONDBLCLK:
                    self._on_command(self.CMD_TOGGLE_HUD)
                elif lparam in (WM_RBUTTONUP, WM_CONTEXTMENU):
                    self._show_menu(hwnd)
                return 0
            if msg == WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._wndproc = WNDPROC(_wnd_proc)
        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = self._wndproc
        wc.hInstance = hinst
        wc.lpszClassName = class_name
        user32.RegisterClassExW(ctypes.byref(wc))

        hwnd = user32.CreateWindowExW(0, class_name, "TeluguKeyTray", 0, 0, 0, 0, 0, None, None, hinst, None)
        if not hwnd:
            return
        self._hwnd = hwnd

        if self._icon_path.exists():
            self._hicon = user32.LoadImageW(
                None, str(self._icon_path), IMAGE_ICON, 0, 0, LR_LOADFROMFILE | LR_DEFAULTSIZE
            )

        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = hwnd
        nid.uID = 1
        nid.uFlags = NIF_MESSAGE | NIF_TIP | (NIF_ICON if self._hicon else 0)
        nid.uCallbackMessage = WM_TRAYICON
        nid.hIcon = self._hicon or 0
        nid.szTip = f"TeluguKey v{__version__} — Tanglish / InScript / Voice (F9)"
        shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))
        self._nid = nid

        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))


# ---------------------------------------------------------------------------
# Floating Overlays (Candidate Popup + Voice Typing Indicator)
# ---------------------------------------------------------------------------


class VoiceOverlay:
    """Minimal floating non-focus-stealing recording/transcribing indicator."""

    def __init__(self, parent: tk.Tk) -> None:
        self.parent = parent
        self.win = tk.Toplevel(parent)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg="#EF4444", padx=1, pady=1)

        card = tk.Frame(self.win, bg="#0F172A", padx=12, pady=6)
        card.pack(fill="both", expand=True)

        self.dot = tk.Label(card, text="●", fg="#EF4444", bg="#0F172A", font=("Segoe UI", 11, "bold"))
        self.dot.pack(side="left", padx=(0, 6))

        self.lbl = tk.Label(card, text="", fg="#F8FAFC", bg="#0F172A", font=("Segoe UI", 9, "bold"))
        self.lbl.pack(side="left")

        self.win.withdraw()
        self._visible = False
        make_noactivate_topmost(self.win)

    def show(self, state: VoiceState, message: str) -> None:
        if state == VoiceState.IDLE or not message:
            self.hide()
            return
        colors = {
            VoiceState.LISTENING: "#EF4444",
            VoiceState.TRANSCRIBING: "#38BDF8",
            VoiceState.DOWNLOADING: "#F59E0B",
            VoiceState.ERROR: "#F97316",
        }
        col = colors.get(state, "#38BDF8")
        self.win.configure(bg=col)
        self.dot.configure(fg=col)
        self.lbl.configure(text=message)
        self.win.update_idletasks()
        pw = self.win.winfo_reqwidth()
        sw = self.parent.winfo_screenwidth()
        self.win.geometry(f"+{(sw - pw) // 2}+28")
        if not self._visible:
            self.win.deiconify()
            make_noactivate_topmost(self.win)
            self._visible = True

    def hide(self) -> None:
        if self._visible:
            self.win.withdraw()
            self._visible = False


class CandidatePopup:
    """Unified Google Input Tools-style popup: Live Pre-edit bar + clickable Suggestions strip."""

    BG = "#0F172A"
    BORDER = "#38BDF8"
    TOP_BG = "#162032"
    CHIP_BG = "#1E293B"
    ACTIVE_BG = "#2563EB"
    FG = "#F8FAFC"
    MUTED = "#94A3B8"

    def __init__(self, parent: tk.Tk, on_pick) -> None:
        self.parent = parent
        self.on_pick = on_pick

        self.win = tk.Toplevel(parent)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=self.BORDER, padx=1, pady=1)

        self.card = tk.Frame(self.win, bg=self.BG)
        self.card.pack(fill="both", expand=True)

        self.top_bar = tk.Frame(self.card, bg=self.TOP_BG, padx=10, pady=4)
        self.top_bar.pack(fill="x")

        tk.Label(
            self.top_bar,
            text="Pre-edit:",
            fg=self.MUTED,
            bg=self.TOP_BG,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left")

        self.raw_lbl = tk.Label(
            self.top_bar,
            text="",
            fg=self.BORDER,
            bg=self.TOP_BG,
            font=("Consolas", 10, "bold"),
        )
        self.raw_lbl.pack(side="left", padx=(6, 8))

        self.mode_badge = tk.Label(
            self.top_bar,
            text="",
            fg="#FDE047",
            bg=self.TOP_BG,
            font=("Segoe UI", 8, "bold"),
        )
        self.mode_badge.pack(side="left", padx=(0, 8))

        tk.Label(
            self.top_bar,
            text="1–9 / Click / Space",
            fg=self.MUTED,
            bg=self.TOP_BG,
            font=("Segoe UI", 8),
        ).pack(side="right")

        self.strip = tk.Frame(self.card, bg=self.BG, padx=6, pady=6)
        self.strip.pack(fill="x")

        self.win.withdraw()
        self._visible = False
        make_noactivate_topmost(self.win)

    def show(
        self,
        raw_buffer: str,
        candidates: list[str],
        selected_index: int,
        clipboard_mode: bool = False,
    ) -> None:
        if not raw_buffer or not candidates:
            self.hide()
            return

        self.raw_lbl.configure(text=raw_buffer)
        self.mode_badge.configure(text="[PS Paste]" if clipboard_mode else "")
        self.win.configure(bg="#F59E0B" if clipboard_mode else self.BORDER)

        for child in self.strip.winfo_children():
            child.destroy()

        for idx, cand in enumerate(candidates):
            is_active = idx == selected_index
            is_last_raw = idx == len(candidates) - 1 and cand == raw_buffer
            bg = self.ACTIVE_BG if is_active else self.CHIP_BG
            fg = "#FFFFFF" if is_active else (self.MUTED if is_last_raw else self.FG)
            lbl = tk.Label(
                self.strip,
                text=f"{idx + 1}. {cand}",
                bg=bg,
                fg=fg,
                font=("Segoe UI", 10, "bold" if is_active else "normal"),
                padx=8,
                pady=4,
                cursor="hand2",
            )
            lbl.pack(side="left", padx=2)
            lbl.bind("<Button-1>", lambda _e, i=idx: self.on_pick(i))

        self.win.update_idletasks()
        pw = self.win.winfo_reqwidth()
        ph = self.win.winfo_reqheight()
        sw = self.parent.winfo_screenwidth()
        sh = self.parent.winfo_screenheight()

        caret = get_caret_screen_pos()
        if caret is not None:
            x, y = caret
        else:
            try:
                is_iconic = (
                    self.parent.state() in ("iconic", "withdrawn")
                    or self.parent.winfo_y() < -1000
                )
            except tk.TclError:
                is_iconic = True
            if is_iconic:
                x = (sw - pw) // 2
                y = sh - ph - 72
            else:
                x = self.parent.winfo_x()
                y = self.parent.winfo_y() - ph - 8

        x = max(8, min(x, sw - pw - 8))
        y = max(8, min(y, sh - ph - 8))
        self.win.geometry(f"+{x}+{y}")

        if not self._visible:
            self.win.deiconify()
            make_noactivate_topmost(self.win)
            self._visible = True
        if IS_WINDOWS:
            try:
                user32.SetWindowPos(
                    self.win.winfo_id(),
                    HWND_TOPMOST,
                    0,
                    0,
                    0,
                    0,
                    SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW,
                )
            except Exception:
                pass

    def hide(self) -> None:
        if self._visible:
            self.win.withdraw()
            self._visible = False


# ---------------------------------------------------------------------------
# Main Windows Application Controller
# ---------------------------------------------------------------------------


class TeluguWindowsApp:
    BG = "#0F172A"
    SURFACE = "#1E293B"
    ACCENT = "#2563EB"
    ACCENT_TEXT = "#38BDF8"
    FG = "#F8FAFC"
    MUTED = "#94A3B8"

    def __init__(self) -> None:
        if IS_WINDOWS:
            try:
                shell32.SetCurrentProcessExplicitAppUserModelID("SuvarnaTimes.TeluguKey.2")
            except Exception:
                pass

        self.engine = TeluguKeyboardEngine(InputMode.TANGLISH)
        self.output_mode = OutputMode.AUTO
        self._lock = threading.Lock()
        self.hook_id = None
        self.hook_proc = None
        self.hook_thread_id = None
        self._closed = False
        self._compact_mode = False
        self._always_on_top = True
        self._hud_visible = True
        self._help_win = None
        self._last_fg_hwnd = None
        self._native_te_active = False
        self._clipboard_app_detected = False

        self.paste_worker = ClipboardPasteWorker()
        self.voice = VoiceTypingController(
            on_state_change=self._on_voice_state,
            on_text=self._on_voice_text,
        )

        self.root = tk.Tk()
        self.root.title(f"TeluguKey v{__version__}")
        self.root.attributes("-topmost", True)
        self.root.resizable(False, False)
        self.root.configure(bg=self.BG)

        self.ico_path = ROOT_DIR / "assets" / "icons" / "app.ico"
        if self.ico_path.exists():
            try:
                self.root.iconbitmap(str(self.ico_path))
            except tk.TclError:
                pass

        self.badge_var = tk.StringVar()
        self.mode_var = tk.StringVar()
        self.out_var = tk.StringVar()
        self.topmost_var = tk.StringVar(value="Pin")
        self.compact_var = tk.StringVar(value="Mini")

        self._build_ui()
        self.popup = CandidatePopup(self.root, self._pick_candidate_from_ui)
        self.voice_overlay = VoiceOverlay(self.root)

        self.tray = Win32TrayIcon(
            icon_path=self.ico_path,
            get_state=self._tray_state,
            on_command=lambda cmd: self.root.after(0, self._handle_tray_command, cmd),
        )
        self.tray.start()

        self._refresh_ui()
        self._position_bottom_right()

        atexit.register(self._cleanup_hook)
        self._start_hook_thread()
        self._poll_foreground_focus()

    def _is_clipboard_fallback_active(self, hwnd: int | None = None) -> bool:
        if self.output_mode == OutputMode.CLIPBOARD:
            return True
        if self.output_mode == OutputMode.UNICODE:
            return False
        if hwnd is not None:
            proc_name, title = get_foreground_app_info(hwnd)
            return is_creative_app_name(proc_name, title)
        return self._clipboard_app_detected

    def _tray_state(self) -> dict:
        with self._lock:
            return {
                "mode": self.engine.mode,
                "output_mode": self.output_mode,
                "startup": is_startup_enabled(),
            }

    def _handle_tray_command(self, cmd: int) -> None:
        if cmd == Win32TrayIcon.CMD_TANGLISH:
            self.set_mode(InputMode.TANGLISH)
        elif cmd == Win32TrayIcon.CMD_INSCRIPT:
            self.set_mode(InputMode.INSCRIPT)
        elif cmd == Win32TrayIcon.CMD_ENGLISH:
            self.set_mode(InputMode.ENGLISH)
        elif cmd == Win32TrayIcon.CMD_OUT_AUTO:
            self.set_output_mode(OutputMode.AUTO)
        elif cmd == Win32TrayIcon.CMD_OUT_UNICODE:
            self.set_output_mode(OutputMode.UNICODE)
        elif cmd == Win32TrayIcon.CMD_OUT_CLIPBOARD:
            self.set_output_mode(OutputMode.CLIPBOARD)
        elif cmd == Win32TrayIcon.CMD_VOICE:
            self.voice.toggle()
        elif cmd == Win32TrayIcon.CMD_STARTUP:
            set_startup_enabled(not is_startup_enabled())
        elif cmd == Win32TrayIcon.CMD_TOGGLE_HUD:
            self._toggle_hud_visibility()
        elif cmd == Win32TrayIcon.CMD_HELP:
            self._toggle_help()
        elif cmd == Win32TrayIcon.CMD_EXIT:
            self._on_close()

    def _toggle_hud_visibility(self) -> None:
        if self._hud_visible:
            self.root.withdraw()
            self._hud_visible = False
        else:
            self.root.deiconify()
            self.root.lift()
            self._hud_visible = True

    def _on_voice_state(self, state: VoiceState, message: str) -> None:
        self.root.after(0, self._apply_voice_state, state, message)

    def _apply_voice_state(self, state: VoiceState, message: str) -> None:
        self.voice_overlay.show(state, message)
        if state == VoiceState.ERROR:
            self.root.after(4000, self.voice_overlay.hide)

    def _on_voice_text(self, text: str) -> None:
        with self._lock:
            use_clip = self._is_clipboard_fallback_active()
        if use_clip:
            self.paste_worker.enqueue(0, text)
        else:
            send_diff(0, text)

    def _position_bottom_right(self) -> None:
        self.root.update_idletasks()
        w = self.root.winfo_reqwidth()
        h = self.root.winfo_reqheight()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = max(16, sw - w - 24)
        y = max(16, sh - h - 72)
        self.root.geometry(f"+{x}+{y}")

    def _build_ui(self) -> None:
        self.main_frame = tk.Frame(self.root, bg=self.BG, padx=10, pady=8)
        self.main_frame.pack(fill="both", expand=True)

        self.badge_lbl = tk.Label(
            self.main_frame,
            textvariable=self.badge_var,
            fg="#FFFFFF",
            bg=self.ACCENT,
            font=("Segoe UI", 12, "bold"),
            width=3,
            pady=2,
        )
        self.badge_lbl.pack(side="left", padx=(0, 8))

        self.mode_lbl = tk.Label(
            self.main_frame,
            textvariable=self.mode_var,
            fg=self.FG,
            bg=self.BG,
            font=("Segoe UI", 10, "bold"),
        )
        self.mode_lbl.pack(side="left", padx=(0, 8))

        self.btn_tan = tk.Button(
            self.main_frame,
            text="Tanglish",
            command=lambda: self.set_mode(InputMode.TANGLISH),
            relief="flat",
            bd=0,
            padx=9,
            pady=4,
            cursor="hand2",
            font=("Segoe UI", 9, "bold"),
        )
        self.btn_tan.pack(side="left", padx=2)

        self.btn_ins = tk.Button(
            self.main_frame,
            text="Direct",
            command=lambda: self.set_mode(InputMode.INSCRIPT),
            relief="flat",
            bd=0,
            padx=9,
            pady=4,
            cursor="hand2",
            font=("Segoe UI", 9, "bold"),
        )
        self.btn_ins.pack(side="left", padx=2)

        self.btn_eng = tk.Button(
            self.main_frame,
            text="EN Skip",
            command=lambda: self.set_mode(InputMode.ENGLISH),
            relief="flat",
            bd=0,
            padx=9,
            pady=4,
            cursor="hand2",
            font=("Segoe UI", 9, "bold"),
        )
        self.btn_eng.pack(side="left", padx=2)

        self.btn_out = tk.Button(
            self.main_frame,
            textvariable=self.out_var,
            command=self.cycle_output_mode,
            bg=self.SURFACE,
            fg="#FDE047",
            relief="flat",
            bd=0,
            padx=8,
            pady=4,
            cursor="hand2",
            font=("Segoe UI", 8, "bold"),
        )
        self.btn_out.pack(side="left", padx=(6, 2))

        self.btn_voice = tk.Button(
            self.main_frame,
            text="Mic (F9)",
            command=self.voice.toggle,
            bg=self.SURFACE,
            fg="#F87171",
            relief="flat",
            bd=0,
            padx=8,
            pady=4,
            cursor="hand2",
            font=("Segoe UI", 8, "bold"),
        )
        self.btn_voice.pack(side="left", padx=2)

        self.hint_lbl = tk.Label(
            self.main_frame,
            text="Ctrl+Space: Mode  |  Ctrl+Alt+P: PS Paste  |  F9: Voice",
            fg=self.MUTED,
            bg=self.BG,
            font=("Segoe UI", 8),
        )
        self.hint_lbl.pack(side="left", padx=(8, 6))

        self.btn_help = tk.Button(
            self.main_frame,
            text="?",
            command=self._toggle_help,
            bg=self.SURFACE,
            fg=self.ACCENT_TEXT,
            relief="flat",
            bd=0,
            padx=7,
            pady=3,
            cursor="hand2",
            font=("Segoe UI", 9, "bold"),
        )
        self.btn_help.pack(side="left", padx=2)

        self.btn_pin = tk.Button(
            self.main_frame,
            textvariable=self.topmost_var,
            command=self._toggle_topmost,
            bg=self.SURFACE,
            fg=self.ACCENT_TEXT,
            relief="flat",
            bd=0,
            padx=7,
            pady=3,
            cursor="hand2",
            font=("Segoe UI", 8),
        )
        self.btn_pin.pack(side="left", padx=2)

        self.btn_compact = tk.Button(
            self.main_frame,
            textvariable=self.compact_var,
            command=self._toggle_compact,
            bg=self.SURFACE,
            fg=self.MUTED,
            relief="flat",
            bd=0,
            padx=7,
            pady=3,
            cursor="hand2",
            font=("Segoe UI", 8),
        )
        self.btn_compact.pack(side="left", padx=2)

        self.btn_min = tk.Button(
            self.main_frame,
            text="Tray",
            command=self._toggle_hud_visibility,
            bg=self.SURFACE,
            fg=self.MUTED,
            relief="flat",
            bd=0,
            padx=7,
            pady=3,
            cursor="hand2",
            font=("Segoe UI", 8, "bold"),
        )
        self.btn_min.pack(side="left", padx=(2, 0))

    def _toggle_topmost(self) -> None:
        self._always_on_top = not self._always_on_top
        self.root.attributes("-topmost", self._always_on_top)
        self.topmost_var.set("Pin" if self._always_on_top else "Unpin")
        self.btn_pin.configure(fg=self.ACCENT_TEXT if self._always_on_top else self.MUTED)

    def _toggle_compact(self) -> None:
        self._compact_mode = not self._compact_mode
        if self._compact_mode:
            self.mode_lbl.pack_forget()
            self.hint_lbl.pack_forget()
            self.btn_help.pack_forget()
            self.btn_pin.pack_forget()
            self.compact_var.set("Full")
        else:
            self.compact_var.set("Mini")
            for widget in self.main_frame.winfo_children():
                widget.pack_forget()
            self.badge_lbl.pack(side="left", padx=(0, 8))
            self.mode_lbl.pack(side="left", padx=(0, 8))
            self.btn_tan.pack(side="left", padx=2)
            self.btn_ins.pack(side="left", padx=2)
            self.btn_eng.pack(side="left", padx=2)
            self.btn_out.pack(side="left", padx=(6, 2))
            self.btn_voice.pack(side="left", padx=2)
            self.hint_lbl.pack(side="left", padx=(8, 6))
            self.btn_help.pack(side="left", padx=2)
            self.btn_pin.pack(side="left", padx=2)
            self.btn_compact.pack(side="left", padx=2)
            self.btn_min.pack(side="left", padx=(2, 0))

    def _toggle_help(self) -> None:
        if self._help_win is not None and self._help_win.winfo_exists():
            self._help_win.destroy()
            self._help_win = None
            return

        ref = get_keymap_reference()
        win = tk.Toplevel(self.root)
        win.title(f"TeluguKey v{__version__} — Reference")
        win.configure(bg=self.BG)
        win.geometry("600x480")
        win.attributes("-topmost", True)
        if self.ico_path.exists():
            try:
                win.iconbitmap(str(self.ico_path))
            except tk.TclError:
                pass
        self._help_win = win

        txt = tk.Text(
            win,
            bg=self.SURFACE,
            fg=self.FG,
            font=("Consolas", 10),
            wrap="word",
            padx=14,
            pady=12,
            relief="flat",
        )
        scroll = ttk.Scrollbar(win, command=txt.yview)
        txt.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        txt.pack(fill="both", expand=True, padx=10, pady=10)

        lines = ["SHORTCUTS", "---------"]
        for sc in ref.get("shortcuts", []):
            lines.append(f"  {sc['keys']:<20} {sc['action']}")
        lines.append(f"  {'Ctrl + Alt + P':<20} Toggle Photoshop Clipboard Fallback Mode")
        lines.append(f"  {'F9 / Ctrl + Alt + V':<20} Toggle Offline Telugu Voice Typing (whisper.cpp)")
        lines.append("\nPHOTOSHOP SETUP")
        lines.append("---------------")
        lines.append("  Enable Edit -> Preferences -> Type -> World-Ready Layout.")
        lines.append("  TeluguKey auto-detects Photoshop and pastes shaped Unicode words cleanly.")
        lines.append("\nTANGLISH VOWELS (అచ్చులు & గుణింతాలు)")
        lines.append("-------------------------------------")
        for v in ref.get("tanglish_vowels", []):
            lines.append(f"  {v['latin']:<14} -> {v['telugu']}   matra: {v['matra']}")
        lines.append("\nTANGLISH CONSONANTS (హల్లులు)")
        lines.append("----------------------------")
        for c in ref.get("tanglish_consonants", []):
            lines.append(f"  [{c['group']}]")
            lines.append(f"    {c['pairs']}")
        txt.insert("1.0", "\n".join(lines))
        txt.configure(state="disabled")

    def _refresh_ui(self) -> None:
        with self._lock:
            mode = self.engine.mode
            out_mode = self.output_mode
            clip_active = self._is_clipboard_fallback_active()
            raw = self.engine.raw_buffer
            cands = self.engine.get_candidates()
            sel = self.engine.selected_index
            inline = self.engine.inline_escape
            native_te = self._native_te_active

        out_labels = {
            OutputMode.AUTO: "PS: Auto*" if clip_active else "PS: Auto",
            OutputMode.UNICODE: "Unicode",
            OutputMode.CLIPBOARD: "PS: Paste",
        }
        self.out_var.set(out_labels[out_mode])
        self.btn_out.configure(
            bg="#92400E" if clip_active else self.SURFACE,
            fg="#FEF08A" if clip_active else "#CBD5E1",
        )

        if native_te:
            self.badge_var.set("OS")
            self.badge_lbl.configure(bg="#0D9488")
            self.mode_var.set("Language Bar (TE)")
            for btn in (self.btn_tan, self.btn_ins, self.btn_eng):
                btn.configure(bg=self.SURFACE, fg="#CBD5E1")
            self.popup.hide()
            self.tray.update_tooltip(f"TeluguKey v{__version__} — Native Language Bar Active")
            return

        badges = {
            InputMode.TANGLISH: ("తె", self.ACCENT),
            InputMode.INSCRIPT: ("అ", "#0284C7"),
            InputMode.ENGLISH: ("EN", "#475569"),
        }
        labels = {
            InputMode.TANGLISH: "Tanglish",
            InputMode.INSCRIPT: "Direct (InScript)",
            InputMode.ENGLISH: "English Skip",
        }
        badge_text, badge_bg = badges[mode]
        self.badge_var.set(badge_text)
        self.badge_lbl.configure(bg=badge_bg)
        self.mode_var.set(labels[mode])

        for btn, active in (
            (self.btn_tan, mode == InputMode.TANGLISH),
            (self.btn_ins, mode == InputMode.INSCRIPT),
            (self.btn_eng, mode == InputMode.ENGLISH),
        ):
            btn.configure(
                bg=self.ACCENT if active else self.SURFACE,
                fg="#FFFFFF" if active else "#CBD5E1",
            )

        out_tip = "PS Paste" if clip_active else "Unicode"
        self.tray.update_tooltip(f"TeluguKey v{__version__} — {labels[mode]} ({out_tip})")

        if mode == InputMode.TANGLISH and raw and not inline and cands:
            self.popup.show(raw, cands, sel, clipboard_mode=clip_active)
        else:
            self.popup.hide()

    def _refresh_popup_only(self) -> None:
        with self._lock:
            mode = self.engine.mode
            raw = self.engine.raw_buffer
            cands = self.engine.get_candidates()
            sel = self.engine.selected_index
            inline = self.engine.inline_escape
            clip_active = self._is_clipboard_fallback_active()

        if mode == InputMode.TANGLISH and raw and not inline and cands:
            self.popup.show(raw, cands, sel, clipboard_mode=clip_active)
        else:
            self.popup.hide()

    def _pick_candidate_from_ui(self, index: int) -> None:
        with self._lock:
            clip_active = self._is_clipboard_fallback_active()
            res = self.engine.commit_candidate(index)
        if clip_active:
            if res.committed_text:
                self.paste_worker.enqueue(0, res.committed_text)
        elif res.backspaces or res.insert_text:
            send_diff(res.backspaces, res.insert_text)
        self.popup.hide()

    def _poll_foreground_focus(self) -> None:
        if self._closed:
            return
        if IS_WINDOWS:
            fg = user32.GetForegroundWindow()
            native_te = is_native_telugu_layout_active(fg)
            proc_name, title = get_foreground_app_info(fg)
            clip_detected = is_creative_app_name(proc_name, title)

            state_changed = (
                native_te != self._native_te_active
                or clip_detected != self._clipboard_app_detected
            )
            self._native_te_active = native_te
            self._clipboard_app_detected = clip_detected

            if fg and self._last_fg_hwnd and fg != self._last_fg_hwnd:
                self._last_fg_hwnd = fg
                with self._lock:
                    had_buf = bool(self.engine.raw_buffer)
                    if had_buf:
                        self.engine.reset_buffer()
                if had_buf:
                    self.popup.hide()
            elif fg and not self._last_fg_hwnd:
                self._last_fg_hwnd = fg

            if state_changed:
                if native_te:
                    with self._lock:
                        self.engine.reset_buffer()
                self._refresh_ui()
        self.root.after(200, self._poll_foreground_focus)

    def set_mode(self, mode: InputMode) -> None:
        with self._lock:
            self.engine.set_mode(mode)
        self._refresh_ui()

    def set_output_mode(self, mode: OutputMode) -> None:
        with self._lock:
            self.output_mode = mode
            self.engine.reset_buffer()
        self._refresh_ui()

    def cycle_output_mode(self) -> None:
        order = [OutputMode.AUTO, OutputMode.CLIPBOARD, OutputMode.UNICODE]
        with self._lock:
            idx = (order.index(self.output_mode) + 1) % len(order)
            self.output_mode = order[idx]
            self.engine.reset_buffer()
        self._refresh_ui()

    def _on_key(self, nCode: int, wParam: int, lParam: int) -> int:
        if nCode >= 0 and wParam in (WM_KEYDOWN, WM_SYSKEYDOWN):
            kb = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            if kb.flags & LLKHF_INJECTED:
                return user32.CallNextHookEx(self.hook_id, nCode, wParam, lParam)

            ctrl_down = bool(user32.GetAsyncKeyState(VK_CONTROL) & 0x8000)
            alt_down = bool(user32.GetAsyncKeyState(VK_MENU) & 0x8000)
            shift_down = bool(user32.GetAsyncKeyState(VK_SHIFT) & 0x8000)
            win_down = bool(
                (user32.GetAsyncKeyState(VK_LWIN) & 0x8000)
                or (user32.GetAsyncKeyState(VK_RWIN) & 0x8000)
            )

            # Global Voice Typing hotkey: F9 or Ctrl+Alt+V
            if (kb.vkCode == VK_F9 and not ctrl_down and not alt_down and not win_down) or (
                ctrl_down and alt_down and not win_down and kb.vkCode == VK_V
            ):
                self.root.after(0, self.voice.toggle)
                return 1

            # Global Photoshop Clipboard Fallback toggle: Ctrl+Alt+P
            if ctrl_down and alt_down and not win_down and kb.vkCode == VK_P:
                self.root.after(0, self.cycle_output_mode)
                return 1

            fg = user32.GetForegroundWindow()
            native_te = is_native_telugu_layout_active(fg)
            if native_te:
                changed = False
                with self._lock:
                    if not self._native_te_active:
                        self._native_te_active = True
                        changed = True
                    if self.engine.raw_buffer:
                        self.engine.reset_buffer()
                        changed = True
                    if fg and fg != self._last_fg_hwnd:
                        self._last_fg_hwnd = fg
                if changed:
                    self.root.after(0, self._refresh_ui)
                return user32.CallNextHookEx(self.hook_id, nCode, wParam, lParam)

            # Ctrl + Space cycles Tanglish -> Direct -> English
            if ctrl_down and not alt_down and not win_down and kb.vkCode == VK_SPACE:
                with self._lock:
                    self._native_te_active = False
                    self.engine.cycle_mode()
                self.root.after(0, self._refresh_ui)
                return 1

            # CapsLock tap toggles English Skip (Shift+CapsLock keeps normal CapsLock)
            if kb.vkCode == VK_CAPITAL and not shift_down and not ctrl_down and not alt_down:
                with self._lock:
                    self._native_te_active = False
                    self.engine.toggle_english_skip()
                self.root.after(0, self._refresh_ui)
                return 1

            if ctrl_down or alt_down or win_down:
                return user32.CallNextHookEx(self.hook_id, nCode, wParam, lParam)

            proc_name, title = get_foreground_app_info(fg)
            clip_detected = is_creative_app_name(proc_name, title)

            with self._lock:
                self._clipboard_app_detected = clip_detected
                clip_active = self._is_clipboard_fallback_active()
                if self._native_te_active:
                    self._native_te_active = False
                    self.root.after(0, self._refresh_ui)
                if fg and self._last_fg_hwnd and fg != self._last_fg_hwnd:
                    self.engine.reset_buffer()
                self._last_fg_hwnd = fg

                if self.engine.mode == InputMode.ENGLISH:
                    return user32.CallNextHookEx(self.hook_id, nCode, wParam, lParam)

                popup_active = (
                    self.engine.mode == InputMode.TANGLISH
                    and bool(self.engine.raw_buffer)
                    and not self.engine.inline_escape
                )

                # Arrow keys navigate candidates when popup is active
                if popup_active and kb.vkCode in NAV_ARROW_VKS:
                    delta = 1 if kb.vkCode in (VK_DOWN, VK_RIGHT) else -1
                    self.engine.move_selection(delta)
                    self.root.after(0, self._refresh_popup_only)
                    return 1

                if kb.vkCode == VK_ESCAPE and self.engine.raw_buffer:
                    self.engine.reset_buffer()
                    self.root.after(0, self._refresh_popup_only)
                    return 1

                if kb.vkCode in NAV_RESET_VKS or kb.vkCode in NAV_ARROW_VKS:
                    if self.engine.raw_buffer:
                        self.engine.reset_buffer()
                        self.root.after(0, self._refresh_popup_only)
                    return user32.CallNextHookEx(self.hook_id, nCode, wParam, lParam)

                if kb.vkCode == VK_BACK:
                    res = self.engine.process_key("BACKSPACE")
                    if res.consumed:
                        if not clip_active:
                            send_diff(res.backspaces, res.insert_text)
                        self.root.after(0, self._refresh_popup_only)
                        return 1
                    return user32.CallNextHookEx(self.hook_id, nCode, wParam, lParam)

                if kb.vkCode in (VK_SPACE, VK_RETURN, VK_TAB):
                    res = self.engine.process_key("SPACE")
                    if clip_active:
                        if res.committed_text:
                            suffix = " " if kb.vkCode == VK_SPACE else (
                                "\n" if kb.vkCode == VK_RETURN else "\t"
                            )
                            self.paste_worker.enqueue(0, res.committed_text + suffix)
                            self.root.after(0, self._refresh_popup_only)
                            return 1
                    elif res.backspaces or res.insert_text:
                        send_diff(res.backspaces, res.insert_text)
                    self.root.after(0, self._refresh_popup_only)
                    return user32.CallNextHookEx(self.hook_id, nCode, wParam, lParam)

                ch = vk_to_char(kb.vkCode, kb.scanCode, shift_down=shift_down, respect_capslock=False)
                if ch:
                    res = self.engine.process_key(ch)
                    if res.consumed:
                        if clip_active:
                            # In Photoshop/Clipboard fallback mode: keep Tanglish composition inside
                            # the floating popup and paste complete shaped words atomically!
                            if self.engine.mode == InputMode.INSCRIPT and res.insert_text:
                                self.paste_worker.enqueue(0, res.insert_text)
                            elif res.committed_text and not self.engine.raw_buffer:
                                self.paste_worker.enqueue(0, res.committed_text)
                        else:
                            send_diff(res.backspaces, res.insert_text)
                        self.root.after(0, self._refresh_popup_only)
                        return 1
                    if clip_active and res.committed_text:
                        self.paste_worker.enqueue(0, res.committed_text + ch)
                        self.root.after(0, self._refresh_popup_only)
                        return 1
                    if res.backspaces or res.insert_text:
                        send_diff(res.backspaces, res.insert_text + ch)
                        self.root.after(0, self._refresh_popup_only)
                        return 1
                    self.root.after(0, self._refresh_popup_only)

        return user32.CallNextHookEx(self.hook_id, nCode, wParam, lParam)

    def _hook_loop(self) -> None:
        if not IS_WINDOWS:
            return
        self.hook_thread_id = kernel32.GetCurrentThreadId()
        self.hook_proc = HOOKPROC(self._on_key)
        self.hook_id = user32.SetWindowsHookExW(
            WH_KEYBOARD_LL, self.hook_proc, kernel32.GetModuleHandleW(None), 0
        )
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        self._cleanup_hook()

    def _start_hook_thread(self) -> None:
        if not IS_WINDOWS:
            return
        t = threading.Thread(target=self._hook_loop, daemon=True)
        t.start()

    def _cleanup_hook(self) -> None:
        if IS_WINDOWS and self.hook_id:
            hook = self.hook_id
            self.hook_id = None
            user32.UnhookWindowsHookEx(hook)

    def run(self) -> None:
        self.root.protocol("WM_DELETE_WINDOW", self._toggle_hud_visibility)
        self.root.mainloop()

    def _on_close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self.voice.cancel()
        self.paste_worker.stop()
        self.tray.stop()
        self._cleanup_hook()
        if IS_WINDOWS and self.hook_thread_id:
            user32.PostThreadMessageW(self.hook_thread_id, WM_QUIT, 0, 0)
        self.root.destroy()


if __name__ == "__main__":
    TeluguWindowsApp().run()
