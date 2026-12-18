#!/usr/bin/env python3
"""
Standalone Linux Telugu Dual-Mode Keyboard Pad (Tanglish + Direct InScript + Skip).
Uses GTK 3 when available (best Telugu shaping on Wayland/X11) with Tkinter fallback.
"""

from pathlib import Path
import sys

for candidate in (
    Path("/usr/share/telugu-dual-keyboard"),
    Path.home() / ".local" / "share" / "telugu-dual-keyboard",
    Path(__file__).resolve().parent.parent,
):
    if (candidate / "core" / "telugu_engine.py").exists():
        sys.path.insert(0, str(candidate))
        break

from core.telugu_engine import InputMode, TeluguKeyboardEngine, get_keymap_reference  # noqa: E402


def _find_icon_path() -> Path | None:
    for candidate in (
        Path("/usr/share/icons/hicolor/128x128/apps/telugu-dual-keyboard.png"),
        Path.home() / ".local" / "share" / "icons" / "hicolor" / "128x128" / "apps" / "telugu-dual-keyboard.png",
        Path(__file__).resolve().parent.parent / "assets" / "icons" / "icon-128.png",
    ):
        if candidate.exists():
            return candidate
    return None


def _format_reference_text() -> str:
    ref = get_keymap_reference()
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
    return "\n".join(lines)


def _run_gtk() -> bool:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, Gtk  # noqa: E402
    except Exception:
        return False

    NAV_KEYS = {
        Gdk.KEY_Left,
        Gdk.KEY_Right,
        Gdk.KEY_Up,
        Gdk.KEY_Down,
        Gdk.KEY_Home,
        Gdk.KEY_End,
        Gdk.KEY_Page_Up,
        Gdk.KEY_Page_Down,
        Gdk.KEY_Delete,
        Gdk.KEY_Escape,
    }

    CSS = b"""
    window { background-color: #0F172A; color: #F8FAFC; }
    .header-bar { background-color: #0F172A; padding: 10px 14px; }
    .badge { border-radius: 6px; padding: 4px 10px; font-weight: bold; font-size: 14px; color: #FFFFFF; }
    .badge-tan { background-color: #2563EB; }
    .badge-ins { background-color: #0284C7; }
    .badge-eng { background-color: #475569; }
    .mode-title { color: #F8FAFC; font-weight: bold; font-size: 13px; }
    .hint-lbl { color: #94A3B8; font-size: 11px; }
    button.mode-btn { background-image: none; background-color: #1E293B; color: #CBD5E1; border: none; border-radius: 6px; padding: 5px 12px; font-weight: bold; }
    button.mode-btn.active { background-color: #2563EB; color: #FFFFFF; }
    button.action-btn { background-image: none; background-color: #1E293B; color: #E2E8F0; border: none; border-radius: 6px; padding: 5px 12px; }
    button.primary-btn { background-image: none; background-color: #2563EB; color: #FFFFFF; border: none; border-radius: 6px; padding: 5px 14px; font-weight: bold; }
    textview, textview text { background-color: #1E293B; color: #F8FAFC; font-size: 16px; }
    """

    class GtkPad(Gtk.Window):
        def __init__(self) -> None:
            super().__init__(title="Telugu Dual Keyboard")
            self.set_default_size(740, 380)
            self.set_wmclass("telugu-dual-keyboard", "Telugu Dual Keyboard")
            icon_path = _find_icon_path()
            if icon_path:
                try:
                    self.set_icon_from_file(str(icon_path))
                except Exception:
                    pass

            provider = Gtk.CssProvider()
            provider.load_from_data(CSS)
            Gtk.StyleContext.add_provider_for_screen(
                Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

            self.engine = TeluguKeyboardEngine(InputMode.TANGLISH)
            self.clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)

            root_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            self.add(root_box)

            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            top.get_style_context().add_class("header-bar")
            root_box.pack_start(top, False, False, 0)

            self.badge = Gtk.Label(label="తె")
            self.badge.get_style_context().add_class("badge")
            top.pack_start(self.badge, False, False, 0)

            self.mode_lbl = Gtk.Label(label="Tanglish")
            self.mode_lbl.get_style_context().add_class("mode-title")
            top.pack_start(self.mode_lbl, False, False, 4)

            spacer = Gtk.Box()
            top.pack_start(spacer, True, True, 0)

            self.btn_tan = Gtk.Button(label="Tanglish")
            self.btn_ins = Gtk.Button(label="Direct (InScript)")
            self.btn_eng = Gtk.Button(label="EN Skip")
            for btn, mode in (
                (self.btn_tan, InputMode.TANGLISH),
                (self.btn_ins, InputMode.INSCRIPT),
                (self.btn_eng, InputMode.ENGLISH),
            ):
                btn.get_style_context().add_class("mode-btn")
                btn.connect("clicked", lambda _w, m=mode: self.set_mode(m))
                top.pack_start(btn, False, False, 0)

            btn_help = Gtk.Button(label="?")
            btn_help.get_style_context().add_class("action-btn")
            btn_help.set_tooltip_text("Tanglish & Shortcuts Reference")
            btn_help.connect("clicked", self._show_help)
            top.pack_start(btn_help, False, False, 0)

            scroll = Gtk.ScrolledWindow()
            scroll.set_margin_start(14)
            scroll.set_margin_end(14)
            scroll.set_margin_bottom(8)
            self.textview = Gtk.TextView()
            self.textview.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
            self.textview.set_left_margin(12)
            self.textview.set_right_margin(12)
            self.textview.set_top_margin(10)
            self.textview.set_bottom_margin(10)
            self.buffer = self.textview.get_buffer()
            self.textview.connect("key-press-event", self._on_key_press)
            self.textview.connect("button-press-event", lambda *_: self.engine.reset_buffer() and False)
            scroll.add(self.textview)
            root_box.pack_start(scroll, True, True, 0)

            bottom = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            bottom.set_margin_start(14)
            bottom.set_margin_end(14)
            bottom.set_margin_bottom(12)
            root_box.pack_start(bottom, False, False, 0)

            self.status_lbl = Gtk.Label(
                label="Ctrl+Space: Cycle  |  CapsLock: Skip  |  \\word: English Escape"
            )
            self.status_lbl.get_style_context().add_class("hint-lbl")
            bottom.pack_start(self.status_lbl, False, False, 0)

            bottom.pack_start(Gtk.Box(), True, True, 0)

            btn_clear = Gtk.Button(label="Clear")
            btn_clear.get_style_context().add_class("action-btn")
            btn_clear.connect("clicked", self._clear_all)
            bottom.pack_start(btn_clear, False, False, 0)

            btn_copy = Gtk.Button(label="Copy All")
            btn_copy.get_style_context().add_class("primary-btn")
            btn_copy.connect("clicked", self._copy_all)
            bottom.pack_start(btn_copy, False, False, 0)

            self.connect("destroy", Gtk.main_quit)
            self._refresh_ui()
            self.show_all()
            self.textview.grab_focus()

        def _refresh_ui(self) -> None:
            meta = {
                InputMode.TANGLISH: ("తె", "badge-tan", "Tanglish"),
                InputMode.INSCRIPT: ("అ", "badge-ins", "Direct (InScript)"),
                InputMode.ENGLISH: ("EN", "badge-eng", "English Skip"),
            }
            sym, cls, title = meta[self.engine.mode]
            self.badge.set_text(sym)
            ctx = self.badge.get_style_context()
            for c in ("badge-tan", "badge-ins", "badge-eng"):
                ctx.remove_class(c)
            ctx.add_class(cls)
            self.mode_lbl.set_text(title)

            for btn, active in (
                (self.btn_tan, self.engine.mode == InputMode.TANGLISH),
                (self.btn_ins, self.engine.mode == InputMode.INSCRIPT),
                (self.btn_eng, self.engine.mode == InputMode.ENGLISH),
            ):
                bctx = btn.get_style_context()
                if active:
                    bctx.add_class("active")
                else:
                    bctx.remove_class("active")

        def set_mode(self, mode: InputMode) -> None:
            self.engine.set_mode(mode)
            self._refresh_ui()
            self.textview.grab_focus()

        def _apply_diff(self, backspaces: int, insert_text: str) -> None:
            if backspaces > 0:
                end_it = self.buffer.get_iter_at_mark(self.buffer.get_insert())
                start_it = end_it.copy()
                start_it.backward_chars(backspaces)
                self.buffer.delete(start_it, end_it)
            if insert_text:
                self.buffer.insert_at_cursor(insert_text)

        def _on_key_press(self, _widget, event) -> bool:
            state = event.state
            ctrl = bool(state & Gdk.ModifierType.CONTROL_MASK)
            alt = bool(state & Gdk.ModifierType.MOD1_MASK)
            shift = bool(state & Gdk.ModifierType.SHIFT_MASK)
            keyval = event.keyval

            if ctrl and not alt and keyval == Gdk.KEY_space:
                self.engine.cycle_mode()
                self._refresh_ui()
                return True

            if keyval == Gdk.KEY_Caps_Lock and not shift and not ctrl and not alt:
                self.engine.toggle_english_skip()
                self._refresh_ui()
                return True

            if ctrl or alt:
                return False

            if self.engine.mode == InputMode.ENGLISH:
                return False

            if keyval in NAV_KEYS:
                self.engine.reset_buffer()
                return False

            if keyval == Gdk.KEY_BackSpace:
                res = self.engine.process_key("BACKSPACE")
                if res.consumed:
                    self._apply_diff(res.backspaces, res.insert_text)
                    return True
                return False

            if keyval in (Gdk.KEY_space, Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_Tab):
                self.engine.process_key("SPACE")
                return False

            uni = Gdk.keyval_to_unicode(keyval)
            ch = chr(uni) if uni else ""
            if ch and ord(ch) >= 32:
                res = self.engine.process_key(ch)
                if res.consumed:
                    self._apply_diff(res.backspaces, res.insert_text)
                    return True
            return False

        def _copy_all(self, _btn) -> None:
            start, end = self.buffer.get_bounds()
            text = self.buffer.get_text(start, end, True)
            self.clipboard.set_text(text, -1)
            self.clipboard.store()
            self.status_lbl.set_text("Copied to clipboard!")
            self.textview.grab_focus()

        def _clear_all(self, _btn) -> None:
            self.engine.reset_buffer()
            self.buffer.set_text("")
            self.status_lbl.set_text("Ctrl+Space: Cycle  |  CapsLock: Skip  |  \\word: English Escape")
            self.textview.grab_focus()

        def _show_help(self, _btn) -> None:
            dlg = Gtk.Dialog(title="Telugu Dual Keyboard — Reference", transient_for=self, flags=0)
            dlg.set_default_size(560, 440)
            dlg.add_button("Close", Gtk.ResponseType.CLOSE)
            box = dlg.get_content_area()
            sw = Gtk.ScrolledWindow()
            tv = Gtk.TextView()
            tv.set_editable(False)
            tv.set_wrap_mode(Gtk.WrapMode.WORD)
            tv.set_left_margin(12)
            tv.set_top_margin(10)
            tv.get_buffer().set_text(_format_reference_text())
            sw.add(tv)
            box.pack_start(sw, True, True, 0)
            dlg.show_all()
            dlg.run()
            dlg.destroy()

    GtkPad()
    Gtk.main()
    return True


def _run_tk() -> None:
    import tkinter as tk

    class TeluguLinuxPad:
        def __init__(self) -> None:
            self.engine = TeluguKeyboardEngine(InputMode.TANGLISH)
            self.root = tk.Tk()
            self.root.title("Telugu Dual Keyboard (Linux)")
            self.root.geometry("720x360")
            self.root.configure(bg="#0F172A")

            icon_path = _find_icon_path()
            if icon_path:
                try:
                    self._icon_img = tk.PhotoImage(file=str(icon_path))
                    self.root.iconphoto(True, self._icon_img)
                except tk.TclError:
                    pass

            self.mode_var = tk.StringVar()
            self._build_ui()
            self._refresh_ui()

        def _build_ui(self) -> None:
            top = tk.Frame(self.root, bg="#0F172A", padx=12, pady=10)
            top.pack(fill="x")

            tk.Label(top, textvariable=self.mode_var, fg="#F8FAFC", bg="#0F172A", font=("Sans", 11, "bold")).pack(
                side="left"
            )

            btn_box = tk.Frame(top, bg="#0F172A")
            btn_box.pack(side="right")

            self.btn_tan = tk.Button(
                btn_box, text="Tanglish", command=lambda: self.set_mode(InputMode.TANGLISH), relief="flat", padx=8, pady=4
            )
            self.btn_tan.pack(side="left", padx=2)
            self.btn_ins = tk.Button(
                btn_box,
                text="Direct (InScript)",
                command=lambda: self.set_mode(InputMode.INSCRIPT),
                relief="flat",
                padx=8,
                pady=4,
            )
            self.btn_ins.pack(side="left", padx=2)
            self.btn_eng = tk.Button(
                btn_box, text="EN Skip", command=lambda: self.set_mode(InputMode.ENGLISH), relief="flat", padx=8, pady=4
            )
            self.btn_eng.pack(side="left", padx=2)
            tk.Button(
                btn_box, text="?", command=self._show_help, bg="#1E293B", fg="#38BDF8", relief="flat", padx=8, pady=4
            ).pack(side="left", padx=(4, 0))

            self.text = tk.Text(
                self.root,
                bg="#1E293B",
                fg="#F8FAFC",
                insertbackground="#FFFFFF",
                font=("Sans", 15),
                wrap="word",
                padx=12,
                pady=10,
                relief="flat",
            )
            self.text.pack(fill="both", expand=True, padx=12, pady=(0, 8))
            self.text.bind("<KeyPress>", self._on_key)
            self.text.bind("<Button-1>", lambda _e: self.engine.reset_buffer())

            bottom = tk.Frame(self.root, bg="#0F172A", padx=12, pady=8)
            bottom.pack(fill="x")
            tk.Label(
                bottom,
                text="Ctrl+Space: Cycle  |  CapsLock: Skip  |  \\word: English Escape",
                fg="#94A3B8",
                bg="#0F172A",
                font=("Sans", 9),
            ).pack(side="left")
            tk.Button(
                bottom, text="Copy All", command=self.copy_all, bg="#2563EB", fg="#FFFFFF", relief="flat", padx=10, pady=4
            ).pack(side="right")
            tk.Button(
                bottom, text="Clear", command=self.clear_all, bg="#1E293B", fg="#CBD5E1", relief="flat", padx=10, pady=4
            ).pack(side="right", padx=6)

        def _refresh_ui(self) -> None:
            labels = {
                InputMode.TANGLISH: "MODE: Tanglish (తె)",
                InputMode.INSCRIPT: "MODE: Direct InScript (అ)",
                InputMode.ENGLISH: "MODE: English Skip (EN)",
            }
            self.mode_var.set(labels[self.engine.mode])
            for btn, active in (
                (self.btn_tan, self.engine.mode == InputMode.TANGLISH),
                (self.btn_ins, self.engine.mode == InputMode.INSCRIPT),
                (self.btn_eng, self.engine.mode == InputMode.ENGLISH),
            ):
                btn.configure(bg="#2563EB" if active else "#1E293B", fg="#FFFFFF" if active else "#CBD5E1")

        def set_mode(self, mode: InputMode) -> None:
            self.engine.set_mode(mode)
            self._refresh_ui()

        def _on_key(self, event: tk.Event) -> str | None:
            ctrl = bool(event.state & 0x4)
            shift = bool(event.state & 0x1)
            if ctrl and event.keysym == "space":
                self.engine.cycle_mode()
                self._refresh_ui()
                return "break"
            if event.keysym == "Caps_Lock" and not shift and not ctrl:
                self.engine.toggle_english_skip()
                self._refresh_ui()
                return "break"
            if ctrl:
                return None
            if event.keysym in ("Left", "Right", "Up", "Down", "Home", "End", "Prior", "Next", "Delete", "Escape"):
                self.engine.reset_buffer()
                return None
            if event.keysym == "BackSpace":
                res = self.engine.process_key("BACKSPACE")
                if res.consumed:
                    if res.backspaces:
                        self.text.delete(f"insert-{res.backspaces}c", "insert")
                    if res.insert_text:
                        self.text.insert("insert", res.insert_text)
                    return "break"
                return None
            if event.keysym in ("space", "Return", "Tab"):
                self.engine.process_key("SPACE")
                return None
            if event.char and len(event.char) == 1 and ord(event.char) >= 32:
                res = self.engine.process_key(event.char)
                if res.consumed:
                    if res.backspaces:
                        self.text.delete(f"insert-{res.backspaces}c", "insert")
                    if res.insert_text:
                        self.text.insert("insert", res.insert_text)
                    return "break"
            return None

        def _show_help(self) -> None:
            win = tk.Toplevel(self.root)
            win.title("Telugu Dual Keyboard — Reference")
            win.geometry("560x420")
            win.configure(bg="#0F172A")
            txt = tk.Text(win, bg="#1E293B", fg="#F8FAFC", font=("Monospace", 10), wrap="word", padx=12, pady=10)
            txt.pack(fill="both", expand=True, padx=10, pady=10)
            txt.insert("1.0", _format_reference_text())
            txt.configure(state="disabled")

        def copy_all(self) -> None:
            content = self.text.get("1.0", "end-1c")
            self.root.clipboard_clear()
            self.root.clipboard_append(content)

        def clear_all(self) -> None:
            self.engine.reset_buffer()
            self.text.delete("1.0", "end")

        def run(self) -> None:
            self.root.mainloop()

    TeluguLinuxPad().run()


def main() -> None:
    if not _run_gtk():
        _run_tk()


if __name__ == "__main__":
    main()
