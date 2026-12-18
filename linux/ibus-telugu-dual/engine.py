#!/usr/bin/env python3
"""
IBus Engine for Dual-Mode Telugu Keyboard (Tanglish + Direct InScript + Skip)
Features Google Input Tools-style live pre-edit + IBus.LookupTable candidates.
Works on Ubuntu, Fedora, Debian, Arch (X11 and Wayland).
"""

from pathlib import Path
import sys

import gi

gi.require_version("IBus", "1.0")
from gi.repository import GLib, IBus  # noqa: E402

for candidate in (
    Path(__file__).resolve().parent,
    Path(__file__).resolve().parent.parent.parent,
    Path("/usr/share/ibus-telugu-dual"),
    Path("/usr/local/share/ibus-telugu-dual"),
):
    if (candidate / "core" / "telugu_engine.py").exists():
        sys.path.insert(0, str(candidate))
        break

from core.telugu_engine import InputMode, TeluguKeyboardEngine  # noqa: E402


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


class TeluguDualIBusEngine(IBus.Engine):
    def __init__(self) -> None:
        super().__init__()
        self.te_engine = TeluguKeyboardEngine(InputMode.TANGLISH)
        self.icon_path = _find_icon()
        self.lookup_table = IBus.LookupTable.new(6, 0, True, True)
        self.lookup_table.set_orientation(IBus.Orientation.HORIZONTAL)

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
        self.sub_props.append(self.prop_tanglish)
        self.sub_props.append(self.prop_inscript)
        self.sub_props.append(self.prop_english)

        self.mode_prop = IBus.Property(
            key="mode_menu",
            prop_type=IBus.PropType.MENU,
            label=IBus.Text.new_from_string("Tanglish (తె)"),
            symbol=IBus.Text.new_from_string("తె"),
            icon=self.icon_path,
            tooltip=IBus.Text.new_from_string(
                "Telugu Dual Keyboard — Ctrl+Space: Cycle | CapsLock: Skip | \\word: EN"
            ),
            sensitive=True,
            visible=True,
            sub_props=self.sub_props,
        )
        self.prop_list.append(self.mode_prop)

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
            self.hide_preedit_text()
            self.hide_lookup_table()
            self.hide_auxiliary_text()
            return

        if self.te_engine.inline_escape:
            self._show_preedit_text(self.te_engine.preedit_telugu or "\\")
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
        self.hide_preedit_text()
        self.hide_lookup_table()
        self.hide_auxiliary_text()

    def _commit_pending(self) -> None:
        if self.te_engine.raw_buffer:
            if self.te_engine.inline_escape:
                if self.te_engine.preedit_telugu:
                    self.commit_text(IBus.Text.new_from_string(self.te_engine.preedit_telugu))
                self.te_engine.reset_buffer()
            else:
                res = self.te_engine.commit_candidate(self.te_engine.selected_index)
                if res.committed_text:
                    self.commit_text(IBus.Text.new_from_string(res.committed_text))
        else:
            self.te_engine.reset_buffer()
        self._hide_all_popups()

    def do_enable(self) -> None:
        self.register_properties(self.prop_list)
        self._update_mode_prop()

    def do_disable(self) -> None:
        self._commit_pending()

    def do_reset(self) -> None:
        self.te_engine.reset_buffer()
        self._hide_all_popups()

    def do_focus_in(self) -> None:
        self.register_properties(self.prop_list)
        self._update_mode_prop()

    def do_focus_out(self) -> None:
        self._commit_pending()

    def do_candidate_clicked(self, index: int, button: int, state: int) -> None:
        if not self.te_engine.raw_buffer:
            return
        res = self.te_engine.commit_candidate(index)
        if res.committed_text:
            self.commit_text(IBus.Text.new_from_string(res.committed_text))
        self._hide_all_popups()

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

        # Tanglish mode: live pre-edit + LookupTable candidates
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

        if res.committed_text:
            self._hide_all_popups()
            self.commit_text(IBus.Text.new_from_string(res.committed_text))
        elif self.te_engine.raw_buffer:
            self._commit_pending()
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
                "Telugu Dual Keyboard (Tanglish + Direct + Skip)",
                "1.1.0",
                "MIT",
                "Telugu Dual Keyboard",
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
