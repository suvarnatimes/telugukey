#!/usr/bin/env python3
"""
Standalone Linux Telugu Dual-Mode Keyboard Pad (Tanglish + Direct InScript + Skip).
Includes a unified Live Pre-edit + clickable Suggestions bar above the editor.
Uses GTK 3 when available (best Telugu shaping on Wayland/X11) with Tkinter fallback.
"""

from pathlib import Path
import sys

for candidate in (
    Path(__file__).resolve().parent.parent,
    Path("/usr/share/telugu-dual-keyboard"),
    Path.home() / ".local" / "share" / "telugu-dual-keyboard",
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
    lines.append("\nCANDIDATE WINDOW")
    lines.append("----------------")
    lines.append("  Arrow Keys         Move between Telugu alternatives & raw English")
    lines.append("  1 - 9 or Click     Select and insert candidate immediately")
    lines.append("  Space / Enter      Commit highlighted candidate")
    lines.append("  Esc                Clear current pre-edit buffer")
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

    ARROW_KEYS = {Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_Up, Gdk.KEY_Down}
    NAV_RESET_KEYS = {
        Gdk.KEY_Home,
        Gdk.KEY_End,
        Gdk.KEY_Page_Up,
        Gdk.KEY_Page_Down,
        Gdk.KEY_Delete,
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
    .cand-bar { background-color: #162032; border-radius: 8px; padding: 6px 10px; margin: 0 14px 8px 14px; border: 1px solid #1E3A5F; }
    .preedit-pill { background-color: #0F172A; color: #38BDF8; border-radius: 5px; padding: 3px 8px; font-weight: bold; font-family: monospace; font-size: 13px; }
    button.cand-chip { background-image: none; background-color: #1E293B; color: #F8FAFC; border: none; border-radius: 6px; padding: 3px 10px; font-size: 13px; }
    button.cand-chip.active { background-color: #2563EB; color: #FFFFFF; font-weight: bold; }
    button.cand-chip.raw { color: #94A3B8; }
    button.mode-btn { background-image: none; background-color: #1E293B; color: #CBD5E1; border: none; border-radius: 6px; padding: 5px 12px; font-weight: bold; }
    button.mode-btn.active { background-color: #2563EB; color: #FFFFFF; }
    button.action-btn { background-image: none; background-color: #1E293B; color: #E2E8F0; border: none; border-radius: 6px; padding: 5px 12px; }
    button.primary-btn { background-image: none; background-color: #2563EB; color: #FFFFFF; border: none; border-radius: 6px; padding: 5px 14px; font-weight: bold; }
    textview, textview text { background-color: #1E293B; color: #F8FAFC; font-size: 16px; }
    """

    class GtkPad(Gtk.Window):
        def __init__(self) -> None:
            super().__init__(title="Telugu Dual Keyboard")
            self.set_default_size(780, 420)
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

            top.pack_start(Gtk.Box(), True, True, 0)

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

            # Unified Live Pre-edit + Clickable Suggestions bar
            self.cand_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.cand_bar.get_style_context().add_class("cand-bar")
            root_box.pack_start(self.cand_bar, False, False, 0)

            self.preedit_lbl = Gtk.Label(label="Pre-edit: —")
            self.preedit_lbl.get_style_context().add_class("preedit-pill")
            self.cand_bar.pack_start(self.preedit_lbl, False, False, 0)

            self.cand_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            self.cand_bar.pack_start(self.cand_box, True, True, 0)

            self.cand_hint = Gtk.Label(label="1–9 / Click / Arrows")
            self.cand_hint.get_style_context().add_class("hint-lbl")
            self.cand_bar.pack_end(self.cand_hint, False, False, 0)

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
            self.textview.connect("button-press-event", lambda *_: self._reset_and_refresh() and False)
            scroll.add(self.textview)
            root_box.pack_start(scroll, True, True, 0)

            bottom = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            bottom.set_margin_start(14)
            bottom.set_margin_end(14)
            bottom.set_margin_bottom(12)
            root_box.pack_start(bottom, False, False, 0)

            self.status_lbl = Gtk.Label(
                label="Ctrl+Space: Cycle  |  CapsLock: Skip  |  1–9/Click: Pick  |  \\word: EN"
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

        def _reset_and_refresh(self) -> bool:
            self.engine.reset_buffer()
            self._refresh_candidates()
            return False

        def _refresh_candidates(self) -> None:
            for child in self.cand_box.get_children():
                self.cand_box.remove(child)

            raw = self.engine.raw_buffer
            if self.engine.mode != InputMode.TANGLISH or not raw:
                self.preedit_lbl.set_text("Pre-edit: ready")
                idle = Gtk.Label(label="Type Tanglish to see live Telugu + English suggestions")
                idle.get_style_context().add_class("hint-lbl")
                self.cand_box.pack_start(idle, False, False, 4)
                self.cand_box.show_all()
                return

            self.preedit_lbl.set_text(f"Pre-edit: {raw}")
            if self.engine.inline_escape:
                esc_lbl = Gtk.Label(label="Inline English escape (Space to commit)")
                esc_lbl.get_style_context().add_class("hint-lbl")
                self.cand_box.pack_start(esc_lbl, False, False, 4)
                self.cand_box.show_all()
                return

            cands = self.engine.get_candidates()
            sel = self.engine.selected_index
            for idx, cand in enumerate(cands):
                btn = Gtk.Button(label=f"{idx + 1}. {cand}")
                ctx = btn.get_style_context()
                ctx.add_class("cand-chip")
                if idx == sel:
                    ctx.add_class("active")
                elif idx == len(cands) - 1 and cand == raw:
                    ctx.add_class("raw")
                btn.connect("clicked", lambda _w, i=idx: self._pick_candidate(i))
                self.cand_box.pack_start(btn, False, False, 0)
            self.cand_box.show_all()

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
            self._refresh_candidates()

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

        def _pick_candidate(self, index: int) -> None:
            res = self.engine.commit_candidate(index)
            self._apply_diff(res.backspaces, res.insert_text)
            self._refresh_candidates()
            self.textview.grab_focus()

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

            if keyval == Gdk.KEY_Escape:
                if self.engine.raw_buffer:
                    self.engine.reset_buffer()
                    self._refresh_candidates()
                    return True
                return False

            if keyval in ARROW_KEYS:
                if (
                    self.engine.mode == InputMode.TANGLISH
                    and self.engine.raw_buffer
                    and not self.engine.inline_escape
                ):
                    delta = 1 if keyval in (Gdk.KEY_Down, Gdk.KEY_Right) else -1
                    self.engine.move_selection(delta)
                    self._refresh_candidates()
                    return True
                self.engine.reset_buffer()
                self._refresh_candidates()
                return False

            if keyval in NAV_RESET_KEYS:
                self.engine.reset_buffer()
                self._refresh_candidates()
                return False

            if keyval == Gdk.KEY_BackSpace:
                res = self.engine.process_key("BACKSPACE")
                if res.consumed:
                    self._apply_diff(res.backspaces, res.insert_text)
                    self._refresh_candidates()
                    return True
                return False

            if keyval in (Gdk.KEY_space, Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_Tab):
                res = self.engine.process_key("SPACE")
                self._apply_diff(res.backspaces, res.insert_text)
                self._refresh_candidates()
                return False

            uni = Gdk.keyval_to_unicode(keyval)
            ch = chr(uni) if uni else ""
            if ch and ord(ch) >= 32:
                res = self.engine.process_key(ch)
                if res.consumed:
                    self._apply_diff(res.backspaces, res.insert_text)
                    self._refresh_candidates()
                    return True
                if res.backspaces or res.insert_text:
                    self._apply_diff(res.backspaces, res.insert_text)
                self._refresh_candidates()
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
            self._refresh_candidates()
            self.status_lbl.set_text(
                "Ctrl+Space: Cycle  |  CapsLock: Skip  |  1–9/Click: Pick  |  \\word: EN"
            )
            self.textview.grab_focus()

        def _show_help(self, _btn) -> None:
            dlg = Gtk.Dialog(title="Telugu Dual Keyboard — Reference", transient_for=self, flags=0)
            dlg.set_default_size(560, 460)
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
            self.root.geometry("760x410")
            self.root.configure(bg="#0F172A")

            icon_path = _find_icon_path()
            if icon_path:
                try:
                    self._icon_img = tk.PhotoImage(file=str(icon_path))
                    self.root.iconphoto(True, self._icon_img)
                except tk.TclError:
                    pass

            self.mode_var = tk.StringVar()
            self.preedit_var = tk.StringVar(value="Pre-edit: ready")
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

            # Unified Live Pre-edit + Clickable Suggestions bar
            self.cand_bar = tk.Frame(self.root, bg="#162032", padx=10, pady=6)
            self.cand_bar.pack(fill="x", padx=12, pady=(0, 8))

            tk.Label(
                self.cand_bar,
                textvariable=self.preedit_var,
                fg="#38BDF8",
                bg="#0F172A",
                font=("Monospace", 10, "bold"),
                padx=8,
                pady=3,
            ).pack(side="left")

            self.cand_strip = tk.Frame(self.cand_bar, bg="#162032")
            self.cand_strip.pack(side="left", fill="x", expand=True, padx=(8, 0))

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
            self.text.bind("<Button-1>", lambda _e: self._reset_and_refresh())

            bottom = tk.Frame(self.root, bg="#0F172A", padx=12, pady=8)
            bottom.pack(fill="x")
            tk.Label(
                bottom,
                text="Ctrl+Space: Cycle  |  CapsLock: Skip  |  1–9/Click: Pick  |  \\word: EN",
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

        def _reset_and_refresh(self) -> None:
            self.engine.reset_buffer()
            self._refresh_candidates()

        def _refresh_candidates(self) -> None:
            for w in self.cand_strip.winfo_children():
                w.destroy()
            raw = self.engine.raw_buffer
            if self.engine.mode != InputMode.TANGLISH or not raw:
                self.preedit_var.set("Pre-edit: ready")
                return
            self.preedit_var.set(f"Pre-edit: {raw}")
            if self.engine.inline_escape:
                return
            cands = self.engine.get_candidates()
            sel = self.engine.selected_index
            for idx, cand in enumerate(cands):
                active = idx == sel
                tk.Button(
                    self.cand_strip,
                    text=f"{idx + 1}. {cand}",
                    command=lambda i=idx: self._pick_candidate(i),
                    bg="#2563EB" if active else "#1E293B",
                    fg="#FFFFFF" if active else "#F8FAFC",
                    relief="flat",
                    padx=8,
                    pady=2,
                ).pack(side="left", padx=2)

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
            self._refresh_candidates()

        def _apply_diff(self, backspaces: int, insert_text: str) -> None:
            if backspaces:
                self.text.delete(f"insert-{backspaces}c", "insert")
            if insert_text:
                self.text.insert("insert", insert_text)

        def _pick_candidate(self, index: int) -> None:
            res = self.engine.commit_candidate(index)
            self._apply_diff(res.backspaces, res.insert_text)
            self._refresh_candidates()
            self.text.focus_set()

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
            if event.keysym == "Escape" and self.engine.raw_buffer:
                self._reset_and_refresh()
                return "break"
            if event.keysym in ("Left", "Right", "Up", "Down"):
                if (
                    self.engine.mode == InputMode.TANGLISH
                    and self.engine.raw_buffer
                    and not self.engine.inline_escape
                ):
                    delta = 1 if event.keysym in ("Down", "Right") else -1
                    self.engine.move_selection(delta)
                    self._refresh_candidates()
                    return "break"
                self._reset_and_refresh()
                return None
            if event.keysym in ("Home", "End", "Prior", "Next", "Delete"):
                self._reset_and_refresh()
                return None
            if event.keysym == "BackSpace":
                res = self.engine.process_key("BACKSPACE")
                if res.consumed:
                    self._apply_diff(res.backspaces, res.insert_text)
                    self._refresh_candidates()
                    return "break"
                return None
            if event.keysym in ("space", "Return", "Tab"):
                res = self.engine.process_key("SPACE")
                self._apply_diff(res.backspaces, res.insert_text)
                self._refresh_candidates()
                return None
            if event.char and len(event.char) == 1 and ord(event.char) >= 32:
                res = self.engine.process_key(event.char)
                if res.consumed:
                    self._apply_diff(res.backspaces, res.insert_text)
                    self._refresh_candidates()
                    return "break"
                self._apply_diff(res.backspaces, res.insert_text)
                self._refresh_candidates()
            return None

        def _show_help(self) -> None:
            win = tk.Toplevel(self.root)
            win.title("Telugu Dual Keyboard — Reference")
            win.geometry("560x440")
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
            self._refresh_candidates()

        def run(self) -> None:
            self.root.mainloop()

    TeluguLinuxPad().run()


def main() -> None:
    if not _run_gtk():
        _run_tk()


if __name__ == "__main__":
    main()
