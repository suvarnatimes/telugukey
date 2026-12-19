"""
Windows System-Wide Dual-Mode Telugu Keyboard (Tanglish + Direct InScript + Skip)
Features a Google Input Tools-style Modern Candidate Window (Live Pre-edit + Smart Suggestions).
Uses pure Python stdlib (ctypes + tkinter) — zero external dependencies required.
"""

import atexit
import ctypes
from ctypes import wintypes
from pathlib import Path
import sys
import threading
import tkinter as tk
from tkinter import ttk


def _project_root() -> Path:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    return Path(__file__).resolve().parent.parent


ROOT_DIR = _project_root()
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.telugu_engine import InputMode, TeluguKeyboardEngine, get_keymap_reference  # noqa: E402

# Windows API constants
WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_QUIT = 0x0012
LLKHF_INJECTED = 0x10

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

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
VK_LWIN = 0x5B
VK_RWIN = 0x5C
VK_LSHIFT = 0xA0

NAV_ARROW_VKS = {VK_LEFT, VK_RIGHT, VK_UP, VK_DOWN}
NAV_RESET_VKS = {VK_PRIOR, VK_NEXT, VK_END, VK_HOME, VK_DELETE}

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)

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


HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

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
user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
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

TELUGU_LANGID = 0x044A


def is_native_telugu_layout_active(hwnd: int | None = None) -> bool:
    """Return True when the foreground window uses a native Windows Telugu Language Bar layout."""
    fg = hwnd or user32.GetForegroundWindow()
    if not fg:
        return False
    tid = user32.GetWindowThreadProcessId(fg, None)
    if not tid:
        return False
    hkl = int(user32.GetKeyboardLayout(tid))
    return (hkl & 0xFFFF) == TELUGU_LANGID


def send_diff(backspaces: int, text: str) -> None:
    """Send backspaces and UTF-16LE Unicode text in a single atomic SendInput batch."""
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


def vk_to_char(vk: int, scan: int, shift_down: bool, respect_capslock: bool = False) -> str:
    """Translate virtual key to Unicode character using async modifier state."""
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
    """Apply WS_EX_NOACTIVATE + WS_EX_TOOLWINDOW and detach owner so popup never hides or steals focus."""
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

        # Top bar: Live Pre-edit (raw English typed buffer)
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
        self.raw_lbl.pack(side="left", padx=(6, 12))

        tk.Label(
            self.top_bar,
            text="1–9 / Click / Space",
            fg=self.MUTED,
            bg=self.TOP_BG,
            font=("Segoe UI", 8),
        ).pack(side="right")

        # Bottom strip: Numbered candidate pills
        self.strip = tk.Frame(self.card, bg=self.BG, padx=6, pady=6)
        self.strip.pack(fill="x")

        self.win.withdraw()
        self._visible = False
        make_noactivate_topmost(self.win)

    def show(self, raw_buffer: str, candidates: list[str], selected_index: int) -> None:
        if not raw_buffer or not candidates:
            self.hide()
            return

        self.raw_lbl.configure(text=raw_buffer)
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
            # Anchor above the HUD bar if visible, or bottom-center if HUD is minimized
            try:
                is_iconic = self.parent.state() == "iconic" or self.parent.winfo_y() < -1000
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


class TeluguWindowsApp:
    BG = "#0F172A"
    SURFACE = "#1E293B"
    ACCENT = "#2563EB"
    ACCENT_TEXT = "#38BDF8"
    FG = "#F8FAFC"
    MUTED = "#94A3B8"

    def __init__(self) -> None:
        try:
            shell32.SetCurrentProcessExplicitAppUserModelID("SuvarnaTimes.TeluguDualKeyboard.1")
        except Exception:
            pass

        self.engine = TeluguKeyboardEngine(InputMode.TANGLISH)
        self._lock = threading.Lock()
        self.hook_id = None
        self.hook_proc = None
        self.hook_thread_id = None
        self._closed = False
        self._compact_mode = False
        self._always_on_top = True
        self._help_win = None
        self._last_fg_hwnd = None
        self._native_te_active = False

        self.root = tk.Tk()
        self.root.title("Telugu Dual Keyboard")
        self.root.attributes("-topmost", True)
        self.root.resizable(False, False)
        self.root.configure(bg=self.BG)

        ico_path = ROOT_DIR / "assets" / "icons" / "app.ico"
        if ico_path.exists():
            try:
                self.root.iconbitmap(str(ico_path))
            except tk.TclError:
                pass

        self.badge_var = tk.StringVar()
        self.mode_var = tk.StringVar()
        self.topmost_var = tk.StringVar(value="Pin")
        self.compact_var = tk.StringVar(value="Mini")

        self._build_ui()
        self.popup = CandidatePopup(self.root, self._pick_candidate_from_ui)
        self._refresh_ui()
        self._position_bottom_right()

        atexit.register(self._cleanup_hook)
        self._start_hook_thread()
        self._poll_foreground_focus()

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
        self.mode_lbl.pack(side="left", padx=(0, 10))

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

        self.hint_lbl = tk.Label(
            self.main_frame,
            text="Ctrl+Space: Cycle  |  CapsLock: Skip  |  \\word: EN",
            fg=self.MUTED,
            bg=self.BG,
            font=("Segoe UI", 8),
        )
        self.hint_lbl.pack(side="left", padx=(10, 8))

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
            text="_",
            command=self.root.iconify,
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
            self.mode_lbl.pack(side="left", padx=(0, 10))
            self.btn_tan.pack(side="left", padx=2)
            self.btn_ins.pack(side="left", padx=2)
            self.btn_eng.pack(side="left", padx=2)
            self.hint_lbl.pack(side="left", padx=(10, 8))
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
        win.title("Telugu Dual Keyboard — Reference")
        win.configure(bg=self.BG)
        win.geometry("560x440")
        win.attributes("-topmost", True)
        ico_path = ROOT_DIR / "assets" / "icons" / "app.ico"
        if ico_path.exists():
            try:
                win.iconbitmap(str(ico_path))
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
            lines.append(f"  {sc['keys']:<18} {sc['action']}")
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
            raw = self.engine.raw_buffer
            cands = self.engine.get_candidates()
            sel = self.engine.selected_index
            inline = self.engine.inline_escape
            native_te = self._native_te_active

        if native_te:
            self.badge_var.set("OS")
            self.badge_lbl.configure(bg="#0D9488")
            self.mode_var.set("Language Bar (TE)")
            for btn in (self.btn_tan, self.btn_ins, self.btn_eng):
                btn.configure(bg=self.SURFACE, fg="#CBD5E1")
            self.popup.hide()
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

        if mode == InputMode.TANGLISH and raw and not inline and cands:
            self.popup.show(raw, cands, sel)
        else:
            self.popup.hide()

    def _refresh_popup_only(self) -> None:
        with self._lock:
            mode = self.engine.mode
            raw = self.engine.raw_buffer
            cands = self.engine.get_candidates()
            sel = self.engine.selected_index
            inline = self.engine.inline_escape

        if mode == InputMode.TANGLISH and raw and not inline and cands:
            self.popup.show(raw, cands, sel)
        else:
            self.popup.hide()

    def _pick_candidate_from_ui(self, index: int) -> None:
        with self._lock:
            res = self.engine.commit_candidate(index)
        if res.backspaces or res.insert_text:
            send_diff(res.backspaces, res.insert_text)
        self.popup.hide()

    def _poll_foreground_focus(self) -> None:
        if self._closed:
            return
        fg = user32.GetForegroundWindow()
        native_te = is_native_telugu_layout_active(fg)
        state_changed = native_te != self._native_te_active
        self._native_te_active = native_te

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

    def _on_key(self, nCode: int, wParam: int, lParam: int) -> int:
        if nCode >= 0 and wParam in (WM_KEYDOWN, WM_SYSKEYDOWN):
            kb = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            if kb.flags & LLKHF_INJECTED:
                return user32.CallNextHookEx(self.hook_id, nCode, wParam, lParam)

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

            ctrl_down = bool(user32.GetAsyncKeyState(VK_CONTROL) & 0x8000)
            alt_down = bool(user32.GetAsyncKeyState(VK_MENU) & 0x8000)
            shift_down = bool(user32.GetAsyncKeyState(VK_SHIFT) & 0x8000)
            win_down = bool(
                (user32.GetAsyncKeyState(VK_LWIN) & 0x8000)
                or (user32.GetAsyncKeyState(VK_RWIN) & 0x8000)
            )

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

            with self._lock:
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
                        send_diff(res.backspaces, res.insert_text)
                        self.root.after(0, self._refresh_popup_only)
                        return 1
                    return user32.CallNextHookEx(self.hook_id, nCode, wParam, lParam)

                if kb.vkCode in (VK_SPACE, VK_RETURN, VK_TAB):
                    res = self.engine.process_key("SPACE")
                    if res.backspaces or res.insert_text:
                        send_diff(res.backspaces, res.insert_text)
                    self.root.after(0, self._refresh_popup_only)
                    return user32.CallNextHookEx(self.hook_id, nCode, wParam, lParam)

                ch = vk_to_char(kb.vkCode, kb.scanCode, shift_down=shift_down, respect_capslock=False)
                if ch:
                    res = self.engine.process_key(ch)
                    if res.consumed:
                        send_diff(res.backspaces, res.insert_text)
                        self.root.after(0, self._refresh_popup_only)
                        return 1
                    if res.backspaces or res.insert_text:
                        send_diff(res.backspaces, res.insert_text + ch)
                        self.root.after(0, self._refresh_popup_only)
                        return 1
                    self.root.after(0, self._refresh_popup_only)

        return user32.CallNextHookEx(self.hook_id, nCode, wParam, lParam)

    def _hook_loop(self) -> None:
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
        t = threading.Thread(target=self._hook_loop, daemon=True)
        t.start()

    def _cleanup_hook(self) -> None:
        if self.hook_id:
            hook = self.hook_id
            self.hook_id = None
            user32.UnhookWindowsHookEx(hook)

    def run(self) -> None:
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.mainloop()

    def _on_close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._cleanup_hook()
        if self.hook_thread_id:
            user32.PostThreadMessageW(self.hook_thread_id, WM_QUIT, 0, 0)
        self.root.destroy()


if __name__ == "__main__":
    TeluguWindowsApp().run()
