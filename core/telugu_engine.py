"""
Dual-Mode Telugu Keyboard Engine (Tanglish Phonetic + Direct InScript + Skip)
Supports Unicode Telugu (U+0C00 - U+0C7F) with automatic Virama conjuncts.
"""

from dataclasses import dataclass
from enum import Enum
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

VIRAMA = "\u0C4D"  # ్
ANUSVARA = "\u0C02"  # ం
VISARGA = "\u0C03"  # ః
CHANDRABINDU = "\u0C01"  # ఁ


class InputMode(str, Enum):
    TANGLISH = "tanglish"
    INSCRIPT = "inscript"
    ENGLISH = "english"


# Standalone vowels (అచ్చులు)
VOWELS: Dict[str, str] = {
    "a": "అ",
    "aa": "ఆ", "A": "ఆ",
    "i": "ఇ",
    "ii": "ఈ", "ee": "ఈ", "I": "ఈ",
    "u": "ఉ",
    "uu": "ఊ", "oo": "ఊ", "U": "ఊ",
    "Ru": "ఋ", "R": "ఋ",
    "RU": "ౠ",
    "e": "ఎ",
    "ae": "ఏ", "E": "ఏ",
    "ai": "ఐ", "ei": "ఐ",
    "o": "ఒ",
    "oe": "ఓ", "O": "ఓ",
    "au": "ఔ", "ou": "ఔ",
}

# Vowel matras (గుణింతాలు) when following a consonant
MATRAS: Dict[str, str] = {
    "a": "",  # inherent vowel removes virama
    "aa": "ా", "A": "ా",
    "i": "ి",
    "ii": "ీ", "ee": "ీ", "I": "ీ",
    "u": "ు",
    "uu": "ూ", "oo": "ూ", "U": "ూ",
    "Ru": "ృ", "R": "ృ",
    "RU": "ౄ",
    "e": "ె",
    "ae": "ే", "E": "ే",
    "ai": "ై", "ei": "ై",
    "o": "ొ",
    "oe": "ో", "O": "ో",
    "au": "ౌ", "ou": "ౌ",
}

# Consonants (హల్లులు) - stored without virama; parser appends virama automatically
CONSONANTS: Dict[str, str] = {
    "k": "క", "kh": "ఖ", "K": "ఖ", "q": "క",
    "g": "గ", "gh": "ఘ", "G": "ఘ",
    "ng": "ఙ", "~n": "ఙ",
    "ch": "చ", "c": "చ", "chh": "ఛ", "Ch": "ఛ", "C": "ఛ",
    "j": "జ", "jh": "ఝ", "J": "ఝ", "z": "జ",
    "ny": "ఞ", "nj": "ఞ",
    "T": "ట", "Th": "ఠ",
    "D": "డ", "Dh": "ఢ",
    "N": "ణ",
    "t": "త", "th": "థ",
    "d": "ద", "dh": "ధ",
    "n": "న",
    "p": "ప", "ph": "ఫ", "f": "ఫ", "P": "ఫ",
    "b": "బ", "bh": "భ", "B": "భ",
    "m": "మ",
    "y": "య",
    "r": "ర", "rr": "ఱ",
    "l": "ల", "L": "ళ",
    "v": "వ", "w": "వ",
    "sh": "శ", "S": "శ",
    "Sh": "ష", "shh": "ష",
    "s": "స",
    "h": "హ",
    "ksh": "క్ష", "x": "క్ష",
    "tr": "త్ర",
    "jny": "జ్ఞ", "gy": "జ్ఞ",
}

# Special modifiers
MODIFIERS: Dict[str, str] = {
    "M": ANUSVARA,
    "H": VISARGA,
    "@": CHANDRABINDU,
}

# Direct Telugu InScript (standard QWERTY -> Telugu 1-to-1)
INSCRIPT_MAP: Dict[str, str] = {
    # Number row
    "1": "౧", "2": "౨", "3": "౩", "4": "౪", "5": "౫",
    "6": "౬", "7": "౭", "8": "౮", "9": "౯", "0": "౦",
    "#": "్", "$": "₹", "%": "జ్ఞ", "^": "త్ర", "&": "క్ష", "*": "శ్ర",
    "_": "ః", "=": "ృ", "+": "ఋ",
    # Top row
    "q": "ౌ", "Q": "ఔ",
    "w": "ై", "W": "ఐ",
    "e": "ా", "E": "ఆ",
    "r": "ీ", "R": "ఈ",
    "t": "ూ", "T": "ఊ",
    "y": "బ", "Y": "భ",
    "u": "హ", "U": "ఙ",
    "i": "గ", "I": "ఘ",
    "o": "ద", "O": "ధ",
    "p": "జ", "P": "ఝ",
    # Home row
    "a": "ో", "A": "ఓ",
    "s": "ే", "S": "ఏ",
    "d": "్", "D": "అ",
    "f": "ి", "F": "ఇ",
    "g": "ు", "G": "ఉ",
    "h": "ప", "H": "ఫ",
    "j": "ర", "J": "ఱ",
    "k": "క", "K": "ఖ",
    "l": "త", "L": "థ",
    ";": "చ", ":": "ఛ",
    "'": "ట", "\"": "ఠ",
    # Bottom row
    "z": "ె", "Z": "ఎ",
    "x": "ం", "X": "ఁ",
    "c": "మ", "C": "ణ",
    "v": "న", "V": "న",
    "b": "వ", "B": "వ",
    "n": "ల", "N": "ళ",
    "m": "స", "M": "శ",
    "<": "ష", ">": "।",
    "[": "డ", "{": "ఢ",
    "]": "ఞ", "}": "ణ",
}

ALL_VOWEL_KEYS = sorted(VOWELS.keys(), key=len, reverse=True)
ALL_CONSONANT_KEYS = sorted(CONSONANTS.keys(), key=len, reverse=True)
ALL_MODIFIER_KEYS = sorted(MODIFIERS.keys(), key=len, reverse=True)


def transliterate_tanglish(text: str) -> str:
    """Convert a Romanized Tanglish string into Telugu Unicode."""
    out: List[str] = []
    i = 0
    n = len(text)
    pending_virama = False

    while i < n:
        ch = text[i]

        # Inline escape: \word stays English; \\ outputs literal backslash
        if ch == "\\":
            pending_virama = False
            i += 1
            if i < n and text[i] == "\\":
                out.append("\\")
                i += 1
                continue
            while i < n and not text[i].isspace():
                out.append(text[i])
                i += 1
            continue

        # Whitespace or punctuation resets syllable state
        if ch.isspace() or (not ch.isalnum() and ch not in ("~", "@")):
            pending_virama = False
            out.append(ch)
            i += 1
            continue

        # 1. Check modifiers (M, H, @)
        matched_mod = None
        for mk in ALL_MODIFIER_KEYS:
            if text.startswith(mk, i):
                matched_mod = mk
                break
        if matched_mod:
            if pending_virama:
                # remove virama so consonant has inherent 'a' before anusvara/visarga if needed?
                # Wait: 'kM' -> 'కం', so if user types 'kaM', 'a' already removed virama.
                # If user types 'kM', keep 'క్ం' or remove virama? Removing virama makes 'naM' -> 'నం'
                pass
            pending_virama = False
            out.append(MODIFIERS[matched_mod])
            i += len(matched_mod)
            continue

        # 2. Check consonants (longest match first)
        matched_con = None
        for ck in ALL_CONSONANT_KEYS:
            if text.startswith(ck, i):
                matched_con = ck
                break
        if matched_con:
            base = CONSONANTS[matched_con]
            out.append(base + VIRAMA)
            pending_virama = True
            i += len(matched_con)
            continue

        # 3. Check vowels / matras (longest match first)
        matched_vow = None
        for vk in ALL_VOWEL_KEYS:
            if text.startswith(vk, i):
                matched_vow = vk
                break
        if matched_vow:
            if pending_virama and out and out[-1].endswith(VIRAMA):
                # Strip trailing virama and apply matra
                out[-1] = out[-1][:-1] + MATRAS[matched_vow]
            else:
                out.append(VOWELS[matched_vow])
            pending_virama = False
            i += len(matched_vow)
            continue

        # 4. Fallback (digits or unmapped ASCII)
        pending_virama = False
        out.append(ch)
        i += 1

    return "".join(out)


@dataclass
class KeyResult:
    """Differential update instruction for OS input hooks or IBus."""
    backspaces: int
    insert_text: str
    preedit_text: str
    mode: InputMode
    consumed: bool = True


_KEYMAP_CACHE: Optional[Dict[str, Any]] = None


def get_keymap_reference() -> Dict[str, Any]:
    """Load the compact reference chart JSON lazily for UI help dialogs."""
    global _KEYMAP_CACHE
    if _KEYMAP_CACHE is not None:
        return _KEYMAP_CACHE

    ref_path = Path(__file__).resolve().parent / "keymap_reference.json"
    try:
        _KEYMAP_CACHE = json.loads(ref_path.read_text(encoding="utf-8"))
    except OSError:
        _KEYMAP_CACHE = {
            "shortcuts": [],
            "tanglish_vowels": [],
            "tanglish_consonants": [],
        }
    return _KEYMAP_CACHE


class TeluguKeyboardEngine:
    """Stateful dual-mode IME engine shared across Windows and Linux."""

    MODE_ORDER = [InputMode.TANGLISH, InputMode.INSCRIPT, InputMode.ENGLISH]

    def __init__(self, initial_mode: InputMode = InputMode.TANGLISH) -> None:
        self.mode: InputMode = initial_mode
        self._last_telugu_mode: InputMode = (
            initial_mode if initial_mode != InputMode.ENGLISH else InputMode.TANGLISH
        )
        self.raw_buffer: str = ""
        self.preedit_telugu: str = ""
        self.inline_escape: bool = False

    def cycle_mode(self) -> InputMode:
        """Skip/Cycle button: Tanglish -> Direct Telugu -> English -> Tanglish."""
        self.reset_buffer()
        idx = (self.MODE_ORDER.index(self.mode) + 1) % len(self.MODE_ORDER)
        self.mode = self.MODE_ORDER[idx]
        if self.mode != InputMode.ENGLISH:
            self._last_telugu_mode = self.mode
        return self.mode

    def toggle_english_skip(self) -> InputMode:
        """Quick-skip toggle: active Telugu mode <-> English."""
        self.reset_buffer()
        if self.mode == InputMode.ENGLISH:
            self.mode = self._last_telugu_mode
        else:
            self._last_telugu_mode = self.mode
            self.mode = InputMode.ENGLISH
        return self.mode

    def set_mode(self, mode: InputMode) -> InputMode:
        self.reset_buffer()
        self.mode = mode
        if mode != InputMode.ENGLISH:
            self._last_telugu_mode = mode
        return self.mode

    def reset_buffer(self) -> None:
        self.raw_buffer = ""
        self.preedit_telugu = ""
        self.inline_escape = False

    def _diff_update(self, new_telugu: str) -> KeyResult:
        old = self.preedit_telugu
        cpl = 0
        limit = min(len(old), len(new_telugu))
        while cpl < limit and old[cpl] == new_telugu[cpl]:
            cpl += 1
        backspaces = len(old) - cpl
        insert_text = new_telugu[cpl:]
        self.preedit_telugu = new_telugu
        return KeyResult(
            backspaces=backspaces,
            insert_text=insert_text,
            preedit_text=new_telugu,
            mode=self.mode,
            consumed=True,
        )

    def process_key(self, char: str) -> KeyResult:
        """Process a single printable character or control token ('BACKSPACE', 'SPACE', 'ENTER', 'TAB', 'ESCAPE')."""
        if self.mode == InputMode.ENGLISH:
            return KeyResult(0, "", "", self.mode, consumed=False)

        if char == "BACKSPACE":
            if self.mode == InputMode.TANGLISH and self.raw_buffer:
                self.raw_buffer = self.raw_buffer[:-1]
                if not self.raw_buffer:
                    self.inline_escape = False
                    return self._diff_update("")
                if self.inline_escape:
                    return self._diff_update(self.raw_buffer[1:])
                return self._diff_update(transliterate_tanglish(self.raw_buffer))
            return KeyResult(0, "", "", self.mode, consumed=False)

        if char in ("SPACE", "ENTER", "TAB", "ESCAPE") or (len(char) == 1 and char.isspace()):
            self.reset_buffer()
            return KeyResult(0, "", "", self.mode, consumed=False)

        if len(char) != 1:
            self.reset_buffer()
            return KeyResult(0, "", "", self.mode, consumed=False)

        if self.mode == InputMode.INSCRIPT:
            mapped = INSCRIPT_MAP.get(char)
            if mapped is not None:
                return KeyResult(0, mapped, mapped, self.mode, consumed=True)
            return KeyResult(0, "", "", self.mode, consumed=False)

        # Tanglish Phonetic Mode
        if char == "\\" and not self.raw_buffer:
            self.raw_buffer = "\\"
            self.inline_escape = True
            return KeyResult(0, "", "", self.mode, consumed=True)

        if self.inline_escape:
            if char == "\\" and self.raw_buffer == "\\":
                self.reset_buffer()
                return KeyResult(0, "\\", "", self.mode, consumed=True)
            if char.isalnum() or char in ("_", "-", "."):
                self.raw_buffer += char
                return self._diff_update(self.raw_buffer[1:])
            self.reset_buffer()
            return KeyResult(0, "", "", self.mode, consumed=False)

        if char.isalnum() or char in ("~", "@"):
            self.raw_buffer += char
            new_te = transliterate_tanglish(self.raw_buffer)
            return self._diff_update(new_te)

        # Punctuation commits current word
        self.reset_buffer()
        return KeyResult(0, "", "", self.mode, consumed=False)
