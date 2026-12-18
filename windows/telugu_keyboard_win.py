"""
Windows System-Wide Dual-Mode Telugu Keyboard (Tanglish + Direct InScript + Skip)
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
VK_RSHIFT = 0xA1

NAV_RESET_VKS = {
    VK_ESCAPE,
    VK_PRIOR,
    VK_NEXT,
    VK_END,
    VK_HOME,
    VK_LEFT,
    VK_UP,
    VK_RIGHT,
    VK_DOWN,
    VK_DELETE,
}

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
    # Bit 2 (0x4) preserves dead-key state on Windows 10 1607+; safe fallback if unsupported
    rc = user32.ToUnicode(vk, scan, state, buf, 8, 0x4)
    if rc == 0:
        rc = user32.ToUnicode(vk, scan, state, buf, 8, 0)
    if rc == 1:
        return buf.value
    return ""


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
        self._refresh_ui()
        self._position_bottom_right()

        atexit.register(self._cleanup_hook)
        self._start_hook_thread()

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

        # Badge showing active glyph/mode: తె | అ | EN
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
            # Rebuild clean layout order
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

    def set_mode(self, mode: InputMode) -> None:
        with self._lock:
            self.engine.set_mode(mode)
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

            # Ctrl + Space cycles Tanglish -> Direct -> English
            if ctrl_down and not alt_down and not win_down and kb.vkCode == VK_SPACE:
                with self._lock:
                    self.engine.cycle_mode()
                self.root.after(0, self._refresh_ui)
                return 1

            # CapsLock tap toggles English Skip (Shift+CapsLock keeps normal CapsLock)
            if kb.vkCode == VK_CAPITAL and not shift_down and not ctrl_down and not alt_down:
                with self._lock:
                    self.engine.toggle_english_skip()
                self.root.after(0, self._refresh_ui)
                return 1

            if ctrl_down or alt_down or win_down:
                return user32.CallNextHookEx(self.hook_id, nCode, wParam, lParam)

            with self._lock:
                if self.engine.mode == InputMode.ENGLISH:
                    return user32.CallNextHookEx(self.hook_id, nCode, wParam, lParam)

                if kb.vkCode in NAV_RESET_VKS:
                    self.engine.reset_buffer()
                    return user32.CallNextHookEx(self.hook_id, nCode, wParam, lParam)

                if kb.vkCode == VK_BACK:
                    res = self.engine.process_key("BACKSPACE")
                    if res.consumed:
                        send_diff(res.backspaces, res.insert_text)
                        return 1
                    return user32.CallNextHookEx(self.hook_id, nCode, wParam, lParam)

                if kb.vkCode in (VK_SPACE, VK_RETURN, VK_TAB):
                    self.engine.process_key("SPACE")
                    return user32.CallNextHookEx(self.hook_id, nCode, wParam, lParam)

                ch = vk_to_char(kb.vkCode, kb.scanCode, shift_down=shift_down, respect_capslock=False)
                if ch:
                    res = self.engine.process_key(ch)
                    if res.consumed:
                        send_diff(res.backspaces, res.insert_text)
                        return 1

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
