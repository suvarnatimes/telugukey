#!/usr/bin/env python3
"""
IBus Engine for Dual-Mode Telugu Keyboard (Tanglish + Direct InScript + Skip)
Features Google Input Tools-style live pre-edit + reliable floating candidate popup.
Works on Ubuntu, Linux Mint, Debian, Fedora, Arch (X11 and Wayland).
"""

import os
from pathlib import Path
import sys

import gi

# Optional GTK3 X11 non-focus-stealing candidate popup (guarantees visibility even when
# client apps like Terminal/Chrome/Electron don't report IBus cursor location).
# NOTE: Gdk 3.0 must be required BEFORE importing Gdk/Gtk or IBus (which may pull Gdk 4.0).
_GTK_AVAILABLE = False
if os.environ.get("XDG_SESSION_TYPE", "").lower() != "wayland" and (
    os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
):
    try:
        gi.require_version("Gdk", "3.0")
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, Gtk  # noqa: E402

        ok, _ = Gtk.init_check([])
        _GTK_AVAILABLE = bool(ok)
    except Exception:
        _GTK_AVAILABLE = False

gi.require_version("IBus", "1.0")
from gi.repository import GLib, IBus  # noqa: E402

for candidate in (
    Path(__file__).resolve().parent,
    Path(__file__).resolve().parent.parent.parent,
    Path("/usr/share/ibus-telugukey"),
    Path("/usr/local/share/ibus-telugukey"),
    Path("/usr/share/ibus-telugu-dual"),
    Path("/usr/local/share/ibus-telugu-dual"),
):
    if (candidate / "core" / "telugu_engine.py").exists():
        sys.path.insert(0, str(candidate))
        break

from core import __version__  # noqa: E402
from core.telugu_engine import InputMode, TeluguKeyboardEngine  # noqa: E402
from core.voice_typing import VoiceState, VoiceTypingController  # noqa: E402


def _find_icon() -> str:
    for candidate in (
        Path("/usr/share/icons/hicolor/128x128/apps/telugu-dual-keyboard.png"),
        Path("/usr/local/share/icons/hicolor/128x128/apps/telugu-dual-keyboard.png"),
        Path(__file__).resolve().parent.parent.parent / "assets" / "icons" / "icon-128.png",
    ):
        if candidate.exists():
            return str(candidate)
    return ""


ARROW_KEYVALS = {
    IBus.KEY_Left,
    IBus.KEY_Right,
    IBus.KEY_Up,
    IBus.KEY_Down,
}

NAV_COMMIT_KEYVALS = {
    IBus.KEY_Home,
    IBus.KEY_End,
    IBus.KEY_Page_Up,
    IBus.KEY_Page_Down,
    IBus.KEY_Delete,
}


class GtkCandidatePopup:
    """Non-focus-stealing floating Pre-edit + Candidate popup for X11 desktops."""

    CSS = b"""
    window.tgk-popup { background-color: #0F172A; border: 1px solid #38BDF8; border-radius: 8px; }
    .tgk-top { background-color: #162032; padding: 5px 10px; border-top-left-radius: 7px; border-top-right-radius: 7px; }
    .tgk-label { color: #94A3B8; font-size: 11px; font-weight: bold; }
    .tgk-raw { color: #38BDF8; font-family: monospace; font-size: 13px; font-weight: bold; }
    .tgk-hint { color: #64748B; font-size: 10px; }
    .tgk-strip { background-color: #0F172A; padding: 6px 8px; border-bottom-left-radius: 7px; border-bottom-right-radius: 7px; }
    button.tgk-chip { background-image: none; background-color: #1E293B; color: #F8FAFC; border: none; border-radius: 6px; padding: 4px 10px; font-size: 14px; }
    button.tgk-chip.active { background-color: #2563EB; color: #FFFFFF; font-weight: bold; }
    button.tgk-chip.raw { color: #94A3B8; }
    """

    def __init__(self, on_pick) -> None:
        self.on_pick = on_pick
        self.cursor_rect: tuple[int, int, int, int] | None = None

        provider = Gtk.CssProvider()
        provider.load_from_data(self.CSS)
        screen = Gdk.Screen.get_default()
        if screen is not None:
            Gtk.StyleContext.add_provider_for_screen(
                screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

        self.win = Gtk.Window(type=Gtk.WindowType.POPUP)
        self.win.set_decorated(False)
        self.win.set_skip_taskbar_hint(True)
        self.win.set_skip_pager_hint(True)
        self.win.set_keep_above(True)
        self.win.set_accept_focus(False)
        self.win.get_style_context().add_class("tgk-popup")

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.win.add(outer)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        top.get_style_context().add_class("tgk-top")
        outer.pack_start(top, False, False, 0)

        lbl = Gtk.Label(label="Pre-edit:")
        lbl.get_style_context().add_class("tgk-label")
        top.pack_start(lbl, False, False, 0)

        self.raw_lbl = Gtk.Label(label="")
        self.raw_lbl.get_style_context().add_class("tgk-raw")
        top.pack_start(self.raw_lbl, False, False, 2)

        hint = Gtk.Label(label="1–9 / Click / Space")
        hint.get_style_context().add_class("tgk-hint")
        top.pack_end(hint, False, False, 0)

        self.strip = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.strip.get_style_context().add_class("tgk-strip")
        outer.pack_start(self.strip, False, False, 0)

    def set_cursor_location(self, x: int, y: int, w: int, h: int) -> None:
        if x > 0 or y > 0:
            self.cursor_rect = (x, y, max(1, w), max(16, h))

    def clear_cursor_location(self) -> None:
        self.cursor_rect = None

    def show(self, raw_buffer: str, candidates: list[str], selected_index: int) -> None:
        if not raw_buffer or not candidates:
            self.hide()
            return

        self.raw_lbl.set_text(raw_buffer)
        for child in self.strip.get_children():
            self.strip.remove(child)

        for idx, cand in enumerate(candidates):
            btn = Gtk.Button(label=f"{idx + 1}. {cand}")
            ctx = btn.get_style_context()
            ctx.add_class("tgk-chip")
            if idx == selected_index:
                ctx.add_class("active")
            elif idx == len(candidates) - 1 and cand == raw_buffer:
                ctx.add_class("raw")
            btn.connect("clicked", lambda _w, i=idx: self.on_pick(i))
            self.strip.pack_start(btn, False, False, 0)

        self.win.show_all()
        _, nat = self.win.get_preferred_size()
        pw = max(240, nat.width)
        ph = max(64, nat.height)

        display = Gdk.Display.get_default()
        mon_geo = None
        if display is not None:
            if self.cursor_rect is not None:
                mon = display.get_monitor_at_point(self.cursor_rect[0], self.cursor_rect[1])
            else:
                mon = display.get_primary_monitor() or display.get_monitor(0)
            if mon is not None:
                mon_geo = mon.get_workarea()

        if self.cursor_rect is not None:
            cx, cy, _cw, ch = self.cursor_rect
            px = cx
            py = cy + ch + 6
        elif mon_geo is not None:
            px = mon_geo.x + (mon_geo.width - pw) // 2
            py = mon_geo.y + mon_geo.height - ph - 36
        else:
            px, py = 300, 300

        if mon_geo is not None:
            if self.cursor_rect is not None and py + ph > mon_geo.y + mon_geo.height - 8:
                py = max(mon_geo.y + 8, self.cursor_rect[1] - ph - 6)
            px = max(mon_geo.x + 8, min(px, mon_geo.x + mon_geo.width - pw - 8))
            py = max(mon_geo.y + 8, min(py, mon_geo.y + mon_geo.height - ph - 8))

        self.win.move(px, py)

    def hide(self) -> None:
        self.win.hide()


class GtkVoiceOverlay:
    """Minimal non-focus-stealing floating indicator for offline Telugu voice typing."""

    def __init__(self) -> None:
        self.win = Gtk.Window(type=Gtk.WindowType.POPUP)
        self.win.set_decorated(False)
        self.win.set_skip_taskbar_hint(True)
        self.win.set_skip_pager_hint(True)
        self.win.set_keep_above(True)
        self.win.set_accept_focus(False)
        self.win.get_style_context().add_class("tgk-popup")

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        box.get_style_context().add_class("tgk-top")
        self.win.add(box)

        self.dot = Gtk.Label(label="●")
        self.lbl = Gtk.Label(label="")
        self.lbl.get_style_context().add_class("tgk-raw")
        box.pack_start(self.dot, False, False, 0)
        box.pack_start(self.lbl, False, False, 0)

    def show(self, state: VoiceState, message: str) -> None:
        if state == VoiceState.IDLE or not message:
            self.hide()
            return
        self.lbl.set_text(message)
        color = {
            VoiceState.LISTENING: "#EF4444",
            VoiceState.TRANSCRIBING: "#38BDF8",
            VoiceState.DOWNLOADING: "#F59E0B",
            VoiceState.ERROR: "#F97316",
        }.get(state, "#38BDF8")
        self.dot.set_markup(f'<span foreground="{color}">●</span>')
        self.win.show_all()
        _, nat = self.win.get_preferred_size()
        pw = max(180, nat.width)
        display = Gdk.Display.get_default()
        if display is not None:
            mon = display.get_primary_monitor() or display.get_monitor(0)
            if mon is not None:
                geo = mon.get_workarea()
                self.win.move(geo.x + (geo.width - pw) // 2, geo.y + 28)

    def hide(self) -> None:
        self.win.hide()


class TeluguDualIBusEngine(IBus.Engine):
    def __init__(self) -> None:
        super().__init__()
        self.te_engine = TeluguKeyboardEngine(InputMode.TANGLISH)
        self.icon_path = _find_icon()
        self.lookup_table = IBus.LookupTable.new(6, 0, True, True)
        self.lookup_table.set_orientation(IBus.Orientation.HORIZONTAL)
        self.gtk_popup = GtkCandidatePopup(self._on_popup_clicked) if _GTK_AVAILABLE else None
        self.gtk_voice = GtkVoiceOverlay() if _GTK_AVAILABLE else None
        self.voice = VoiceTypingController(
            on_state_change=lambda st, msg: GLib.idle_add(self._apply_voice_state, st, msg),
            on_text=lambda txt: GLib.idle_add(self._commit_voice_text, txt),
        )

        self.prop_list = IBus.PropList()
        self.sub_props = IBus.PropList()

        self.prop_tanglish = IBus.Property(
            key="mode.tanglish",
            prop_type=IBus.PropType.RADIO,
            label=IBus.Text.new_from_string("Tanglish Phonetic (తె)"),
            state=IBus.PropState.CHECKED,
            sensitive=True,
            visible=True,
        )
        self.prop_inscript = IBus.Property(
            key="mode.inscript",
            prop_type=IBus.PropType.RADIO,
            label=IBus.Text.new_from_string("Direct InScript (అ)"),
            state=IBus.PropState.UNCHECKED,
            sensitive=True,
            visible=True,
        )
        self.prop_english = IBus.Property(
            key="mode.english",
            prop_type=IBus.PropType.RADIO,
            label=IBus.Text.new_from_string("English Skip (EN)"),
            state=IBus.PropState.UNCHECKED,
            sensitive=True,
            visible=True,
        )
        self.prop_voice = IBus.Property(
            key="voice.toggle",
            prop_type=IBus.PropType.NORMAL,
            label=IBus.Text.new_from_string("Voice Typing (F9)"),
            tooltip=IBus.Text.new_from_string("Offline Telugu Voice Typing via whisper.cpp"),
            sensitive=True,
            visible=True,
        )
        self.sub_props.append(self.prop_tanglish)
        self.sub_props.append(self.prop_inscript)
        self.sub_props.append(self.prop_english)
        self.sub_props.append(self.prop_voice)

        self.mode_prop = IBus.Property(
            key="mode_menu",
            prop_type=IBus.PropType.MENU,
            label=IBus.Text.new_from_string("Tanglish (తె)"),
            symbol=IBus.Text.new_from_string("తె"),
            icon=self.icon_path,
            tooltip=IBus.Text.new_from_string(
                "TeluguKey — Ctrl+Space: Cycle | CapsLock: Skip | F9: Voice | \\word: EN"
            ),
            sensitive=True,
            visible=True,
            sub_props=self.sub_props,
        )
        self.prop_list.append(self.mode_prop)

    def _apply_voice_state(self, state: VoiceState, message: str) -> bool:
        if self.gtk_voice is not None:
            self.gtk_voice.show(state, message)
            if state == VoiceState.ERROR:
                GLib.timeout_add_seconds(4, lambda: (self.gtk_voice.hide(), False)[1])
        elif message:
            self.update_auxiliary_text(IBus.Text.new_from_string(message), True)
        else:
            self.hide_auxiliary_text()
        return False

    def _commit_voice_text(self, text: str) -> bool:
        if text:
            self.commit_text(IBus.Text.new_from_string(text))
        return False

    def _on_popup_clicked(self, index: int) -> None:
        self.do_candidate_clicked(index, 1, 0)

    def _update_mode_prop(self) -> None:
        meta = {
            InputMode.TANGLISH: ("Tanglish (తె)", "తె"),
            InputMode.INSCRIPT: ("Direct (అ)", "అ"),
            InputMode.ENGLISH: ("English (EN)", "EN"),
        }
        label_text, sym_text = meta[self.te_engine.mode]
        self.mode_prop.set_label(IBus.Text.new_from_string(label_text))
        self.mode_prop.set_symbol(IBus.Text.new_from_string(sym_text))

        states = {
            self.prop_tanglish: self.te_engine.mode == InputMode.TANGLISH,
            self.prop_inscript: self.te_engine.mode == InputMode.INSCRIPT,
            self.prop_english: self.te_engine.mode == InputMode.ENGLISH,
        }
        for prop, active in states.items():
            prop.set_state(IBus.PropState.CHECKED if active else IBus.PropState.UNCHECKED)
            self.update_property(prop)

        self.update_property(self.mode_prop)

    def _show_preedit_text(self, text: str) -> None:
        ibus_text = IBus.Text.new_from_string(text)
        ibus_text.append_attribute(
            IBus.AttrType.UNDERLINE,
            IBus.AttrUnderline.SINGLE,
            0,
            len(text),
        )
        if hasattr(self, "update_preedit_text_with_mode"):
            self.update_preedit_text_with_mode(
                ibus_text, len(text), True, IBus.PreeditFocusMode.COMMIT
            )
        else:
            self.update_preedit_text(ibus_text, len(text), True)

    def _refresh_preedit_and_lookup(self) -> None:
        raw = self.te_engine.raw_buffer
        if not raw:
            self._hide_all_popups()
            return

        if self.te_engine.inline_escape:
            self._show_preedit_text(self.te_engine.preedit_telugu or "\\")
            if self.gtk_popup is not None:
                self.gtk_popup.hide()
            self.hide_lookup_table()
            self.hide_auxiliary_text()
            return

        cands = self.te_engine.get_candidates()
        sel = self.te_engine.selected_index
        if cands and 0 <= sel < len(cands):
            display_text = cands[sel]
        else:
            display_text = self.te_engine.preedit_telugu or raw

        self._show_preedit_text(display_text)

        if self.gtk_popup is not None:
            self.gtk_popup.show(raw, cands, sel)
            self.hide_lookup_table()
            self.hide_auxiliary_text()
        else:
            self.update_auxiliary_text(IBus.Text.new_from_string(f"Tanglish: {raw}"), True)
            self.lookup_table.clear()
            for cand in cands:
                self.lookup_table.append_candidate(IBus.Text.new_from_string(cand))
            if cands:
                self.lookup_table.set_cursor_pos(sel)
                self.update_lookup_table(self.lookup_table, True)
            else:
                self.hide_lookup_table()

    def _hide_all_popups(self) -> None:
        if self.gtk_popup is not None:
            self.gtk_popup.hide()
        self.hide_preedit_text()
        self.hide_lookup_table()
        self.hide_auxiliary_text()

    def _commit_pending(self, suffix: str = "") -> None:
        text_to_commit = ""
        if self.te_engine.raw_buffer:
            if self.te_engine.inline_escape:
                text_to_commit = self.te_engine.preedit_telugu
                self.te_engine.reset_buffer()
            else:
                res = self.te_engine.commit_candidate(self.te_engine.selected_index)
                text_to_commit = res.committed_text
        else:
            self.te_engine.reset_buffer()

        self._hide_all_popups()
        full = text_to_commit + suffix
        if full:
            self.commit_text(IBus.Text.new_from_string(full))

    def do_set_cursor_location(self, x: int, y: int, w: int, h: int) -> None:
        if self.gtk_popup is not None:
            self.gtk_popup.set_cursor_location(x, y, w, h)

    def do_enable(self) -> None:
        self.register_properties(self.prop_list)
        self._update_mode_prop()

    def do_disable(self) -> None:
        self._commit_pending()
        if self.gtk_voice is not None:
            self.gtk_voice.hide()

    def do_reset(self) -> None:
        self.te_engine.reset_buffer()
        self._hide_all_popups()

    def do_focus_in(self) -> None:
        if self.gtk_popup is not None:
            self.gtk_popup.clear_cursor_location()
        self.register_properties(self.prop_list)
        self._update_mode_prop()

    def do_focus_out(self) -> None:
        self._commit_pending()
        if self.gtk_popup is not None:
            self.gtk_popup.clear_cursor_location()

    def do_candidate_clicked(self, index: int, button: int, state: int) -> None:
        if not self.te_engine.raw_buffer:
            return
        res = self.te_engine.commit_candidate(index)
        self._hide_all_popups()
        if res.committed_text:
            self.commit_text(IBus.Text.new_from_string(res.committed_text))

    def do_property_activate(self, prop_name: str, state: int) -> None:
        if prop_name == "mode.tanglish" and state == IBus.PropState.CHECKED:
            self._commit_pending()
            self.te_engine.set_mode(InputMode.TANGLISH)
            self._update_mode_prop()
        elif prop_name == "mode.inscript" and state == IBus.PropState.CHECKED:
            self._commit_pending()
            self.te_engine.set_mode(InputMode.INSCRIPT)
            self._update_mode_prop()
        elif prop_name == "mode.english" and state == IBus.PropState.CHECKED:
            self._commit_pending()
            self.te_engine.set_mode(InputMode.ENGLISH)
            self._update_mode_prop()
        elif prop_name == "voice.toggle":
            self._commit_pending()
            self.voice.toggle()
        elif prop_name == "mode_menu":
            self._commit_pending()
            self.te_engine.cycle_mode()
            self._update_mode_prop()

    def do_process_key_event(self, keyval: int, keycode: int, state: int) -> bool:
        if state & IBus.ModifierType.RELEASE_MASK:
            return False

        ctrl = bool(state & IBus.ModifierType.CONTROL_MASK)
        alt = bool(state & IBus.ModifierType.MOD1_MASK)
        super_key = bool(state & (IBus.ModifierType.SUPER_MASK | IBus.ModifierType.META_MASK))
        shift = bool(state & IBus.ModifierType.SHIFT_MASK)

        if super_key:
            return False

        # Voice typing toggle: F9 or Ctrl+Alt+V
        if (keyval == IBus.KEY_F9 and not ctrl and not alt) or (
            ctrl and alt and keyval in (IBus.KEY_v, IBus.KEY_V)
        ):
            self._commit_pending()
            self.voice.toggle()
            return True

        # Ctrl+Space cycles Tanglish -> Direct Telugu -> English Skip
        if ctrl and not alt and keyval == IBus.KEY_space:
            self._commit_pending()
            self.te_engine.cycle_mode()
            self._update_mode_prop()
            return True

        # CapsLock toggles English Skip (Shift+CapsLock keeps normal CapsLock)
        if keyval == IBus.KEY_Caps_Lock and not shift and not ctrl and not alt:
            self._commit_pending()
            self.te_engine.toggle_english_skip()
            self._update_mode_prop()
            return True

        if ctrl or alt:
            if self.te_engine.raw_buffer:
                self._commit_pending()
            return False

        if self.te_engine.mode == InputMode.ENGLISH:
            return False

        if keyval == IBus.KEY_Escape:
            if self.te_engine.raw_buffer or self.te_engine.preedit_telugu:
                self.te_engine.reset_buffer()
                self._hide_all_popups()
                return True
            return False

        if keyval in ARROW_KEYVALS:
            if self.te_engine.raw_buffer and not self.te_engine.inline_escape:
                delta = 1 if keyval in (IBus.KEY_Down, IBus.KEY_Right) else -1
                self.te_engine.move_selection(delta)
                self._refresh_preedit_and_lookup()
                return True
            if self.te_engine.raw_buffer:
                self._commit_pending()
            return False

        if keyval in NAV_COMMIT_KEYVALS:
            if self.te_engine.raw_buffer:
                self._commit_pending()
            return False

        if keyval == IBus.KEY_BackSpace:
            res = self.te_engine.process_key("BACKSPACE")
            if res.consumed:
                self._refresh_preedit_and_lookup()
                return True
            return False

        if keyval in (IBus.KEY_space, IBus.KEY_Return, IBus.KEY_KP_Enter, IBus.KEY_Tab):
            if self.te_engine.raw_buffer:
                self._commit_pending()
            return False

        uni = IBus.keyval_to_unicode(keyval)
        if isinstance(uni, int):
            ch = chr(uni) if uni >= 32 else ""
        else:
            ch = uni if (uni and ord(uni[0]) >= 32) else ""
        if not ch:
            return False

        if self.te_engine.mode == InputMode.INSCRIPT:
            res = self.te_engine.process_key(ch)
            if res.consumed:
                self.commit_text(IBus.Text.new_from_string(res.insert_text))
                return True
            return False

        # Tanglish mode: live pre-edit + candidate popup
        if ch == "\\" and self.te_engine.raw_buffer and not self.te_engine.inline_escape:
            self._commit_pending()

        res = self.te_engine.process_key(ch)
        if res.consumed:
            if res.committed_text and not self.te_engine.raw_buffer:
                self._hide_all_popups()
                self.commit_text(IBus.Text.new_from_string(res.committed_text))
            else:
                self._refresh_preedit_and_lookup()
            return True

        # Punctuation (e.g. ?, /, ", ', !, ., ,) after a buffered word: commit word + symbol
        # atomically in one commit_text call and consume the key so apps never add spaces or reorder.
        if res.committed_text:
            self._hide_all_popups()
            self.commit_text(IBus.Text.new_from_string(res.committed_text + ch))
            return True
        if self.te_engine.raw_buffer:
            self._commit_pending(suffix=ch)
            return True
        return False


class IMApp:
    def __init__(self, exec_by_ibus: bool) -> None:
        self.mainloop = GLib.MainLoop()
        self.bus = IBus.Bus()
        self.bus.connect("disconnected", lambda *_: self.mainloop.quit())
        self.factory = IBus.Factory.new(self.bus.get_connection())
        self.factory.add_engine("telugu-dual", TeluguDualIBusEngine)
        if exec_by_ibus:
            self.bus.request_name("org.freedesktop.IBus.TeluguDual", 0)
        else:
            icon_path = _find_icon()
            component = IBus.Component.new(
                "org.freedesktop.IBus.TeluguDual",
                "TeluguKey — Dual-Mode Telugu Keyboard (Tanglish + Direct + Skip + Voice)",
                __version__,
                "MIT",
                "TeluguKey",
                "https://github.com/suvarnatimes/telugukey",
                icon_path,
                "ibus-telugu-dual",
            )
            component.add_engine(
                IBus.EngineDesc.new(
                    "telugu-dual",
                    "Telugu Dual (Tanglish + Direct)",
                    "Tanglish phonetic, Direct InScript, and instant English Skip",
                    "te",
                    "MIT",
                    "Telugu Dual Keyboard",
                    icon_path,
                    "us",
                )
            )
            self.bus.register_component(component)

    def run(self) -> None:
        self.mainloop.run()


if __name__ == "__main__":
    IBus.init()
    IMApp("--ibus" in sys.argv).run()
