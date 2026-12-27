"""
Dual-Mode Telugu Keyboard Engine (Tanglish Phonetic + Direct InScript + Skip)
Supports Unicode Telugu (U+0C00 - U+0C7F) with automatic Virama conjuncts,
plus Google Input Tools-style smart candidate generation.
"""

from dataclasses import dataclass
from enum import Enum
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .trie import PrefixTrie

VIRAMA = "\u0C4D"  # ్
ANUSVARA = "\u0C02"  # ం
VISARGA = "\u0C03"  # ః
CHANDRABINDU = "\u0C01"  # ఁ

# Optional open-source indic-transliteration adapter (ITRANS / Harvard-Kyoto)
try:
    from indic_transliteration import sanscript as _sanscript  # type: ignore
except Exception:
    _sanscript = None


def is_indic_transliteration_available() -> bool:
    """Return True when the optional `indic-transliteration` package is installed."""
    return _sanscript is not None


def _indic_transliterate_candidates(text: str) -> List[str]:
    """Return extra Telugu candidates using `indic-transliteration` (ITRANS / HK) when installed."""
    if _sanscript is None or not text:
        return []
    out: List[str] = []
    for scheme in (_sanscript.ITRANS, _sanscript.HK):
        try:
            conv = _sanscript.transliterate(text, scheme, _sanscript.TELUGU)
            if conv and conv != text and conv not in out:
                # Only keep pure non-ASCII transliterations (skip partial failures)
                if all(ord(c) >= 0x0C00 or not c.isalpha() for c in conv):
                    out.append(conv)
        except Exception:
            continue
    return out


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
    "ae": "ఏ", "ea": "ఏ", "E": "ఏ",
    "ai": "ఐ", "ei": "ఐ",
    "o": "ఒ",
    "oe": "ఓ", "oa": "ఓ", "O": "ఓ",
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
    "ae": "ే", "ea": "ే", "E": "ే",
    "ai": "ై", "ei": "ై",
    "o": "ొ",
    "oe": "ో", "oa": "ో", "O": "ో",
    "au": "ౌ", "ou": "ౌ",
}

# Consonants (హల్లులు) - stored without virama; parser appends virama automatically
CONSONANTS: Dict[str, str] = {
    "k": "క", "kh": "ఖ", "K": "ఖ", "q": "క",
    "g": "గ", "gh": "ఘ", "G": "ఘ",
    "~n": "ఙ",
    "ch": "చ", "c": "చ", "chh": "ఛ", "Ch": "ఛ", "C": "ఛ",
    "j": "జ", "jh": "ఝ", "J": "ఝ", "z": "జ",
    "nj": "ఞ",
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

# Phonetic ambiguity table for Google Input Tools-style alternatives
_CONSONANT_ALTS: Dict[str, List[str]] = {
    "s": ["sh", "Sh"],
    "sh": ["s", "Sh"],
    "S": ["s", "Sh"],
    "Sh": ["sh", "s"],
    "shh": ["sh", "s"],
    "t": ["T", "th", "Th"],
    "th": ["t", "Th", "T"],
    "T": ["t", "Th", "th"],
    "Th": ["T", "th", "t"],
    "d": ["D", "dh", "Dh"],
    "dh": ["d", "Dh", "D"],
    "D": ["d", "Dh", "dh"],
    "Dh": ["D", "dh", "d"],
    "n": ["N", "nj"],
    "N": ["n"],
    "l": ["L"],
    "L": ["l"],
    "k": ["kh"],
    "kh": ["k"],
    "K": ["k"],
    "g": ["gh"],
    "gh": ["g"],
    "G": ["g"],
    "ch": ["chh"],
    "c": ["chh"],
    "chh": ["ch"],
    "Ch": ["ch"],
    "C": ["ch"],
    "j": ["jh"],
    "jh": ["j"],
    "J": ["j"],
    "p": ["ph"],
    "ph": ["p"],
    "P": ["p"],
    "b": ["bh"],
    "bh": ["b"],
    "B": ["b"],
    "r": ["rr"],
    "rr": ["r"],
}

_VOWEL_ALTS: Dict[str, List[str]] = {
    "a": ["aa"],
    "aa": ["a"],
    "A": ["a"],
    "i": ["ee"],
    "ii": ["i"],
    "ee": ["i"],
    "I": ["i"],
    "u": ["uu"],
    "uu": ["u"],
    "oo": ["u"],
    "U": ["u"],
    "e": ["ae"],
    "ae": ["e"],
    "ea": ["e"],
    "E": ["e"],
    "o": ["oe"],
    "oe": ["o"],
    "oa": ["o"],
    "O": ["o"],
}


def _tokenize_tanglish(text: str) -> List[Tuple[str, str]]:
    """Split a Tanglish buffer into ('con'|'vow'|'mod'|'raw', token) segments."""
    tokens: List[Tuple[str, str]] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isspace() or (not ch.isalnum() and ch not in ("~", "@")):
            tokens.append(("raw", ch))
            i += 1
            continue

        matched_mod = next((mk for mk in ALL_MODIFIER_KEYS if text.startswith(mk, i)), None)
        if matched_mod:
            tokens.append(("mod", matched_mod))
            i += len(matched_mod)
            continue

        matched_con = next((ck for ck in ALL_CONSONANT_KEYS if text.startswith(ck, i)), None)
        if matched_con:
            tokens.append(("con", matched_con))
            i += len(matched_con)
            continue

        matched_vow = next((vk for vk in ALL_VOWEL_KEYS if text.startswith(vk, i)), None)
        if matched_vow:
            tokens.append(("vow", matched_vow))
            i += len(matched_vow)
            continue

        tokens.append(("raw", ch))
        i += 1
    return tokens


# Consonants after which a preceding 'm' or 'n' naturally becomes Anusvara (సున్న - ం)
_M_SUNNA_NEXT = frozenset("bBpPfkKgGcCjJzTDtdshS")
_N_SUNNA_NEXT = frozenset("kKgGcCjJzTDtd")


def _transliterate(text: str, auto_sunna: bool = True) -> str:
    """Convert Romanized Tanglish into Telugu Unicode with natural sunna (ం) handling."""
    out: List[str] = []
    i = 0
    n = len(text)
    pending_virama = False
    in_word = False

    while i < n:
        ch = text[i]

        # Inline escape: \word stays English; \\ outputs literal backslash
        if ch == "\\":
            pending_virama = False
            in_word = False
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
            in_word = False
            out.append(ch)
            i += 1
            continue

        # Automatic natural sunna (ం) for post-vocalic 'm' (word-final or pre-stop)
        # and pre-stop 'n' (e.g. midhunam -> మిధునం, ambaram -> అంబరం, sambaram -> సంబరం)
        if auto_sunna and in_word and not pending_virama:
            next_ch = text[i + 1] if i + 1 < n else ""
            is_word_end = (i + 1 == n) or next_ch.isspace() or (
                not next_ch.isalnum() and next_ch not in ("~", "@")
            )
            if ch == "m" and (i == 0 or text[i - 1] not in ("m", "M")):
                if is_word_end or next_ch in _M_SUNNA_NEXT:
                    out.append(ANUSVARA)
                    pending_virama = False
                    i += 1
                    continue
            elif ch == "n" and (i == 0 or text[i - 1] not in ("n", "N")):
                if next_ch in _N_SUNNA_NEXT:
                    out.append(ANUSVARA)
                    pending_virama = False
                    i += 1
                    continue

        # 1. Check modifiers (M, H, @)
        matched_mod = None
        for mk in ALL_MODIFIER_KEYS:
            if text.startswith(mk, i):
                matched_mod = mk
                break
        if matched_mod:
            pending_virama = False
            in_word = True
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
            in_word = True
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
            in_word = True
            i += len(matched_vow)
            continue

        # 4. Fallback (digits or unmapped ASCII)
        pending_virama = False
        in_word = False
        out.append(ch)
        i += 1

    return "".join(out)


def transliterate_tanglish(text: str) -> str:
    """Convert a Romanized Tanglish string into Telugu Unicode."""
    return _transliterate(text, auto_sunna=True)


def _transliterate_tanglish_literal(text: str) -> str:
    """Literal Tanglish conversion without automatic nasal->sunna replacement."""
    return _transliterate(text, auto_sunna=False)


_KEYMAP_CACHE: Optional[Dict[str, Any]] = None
_WORDS_CACHE: Optional[Dict[str, str]] = None
_FUZZY_WORDS_CACHE: Optional[Dict[str, List[str]]] = None
_LEX_EXACT_CACHE: Optional[Dict[str, List[str]]] = None
_LEX_PREFIX_CACHE: Optional[Dict[str, List[str]]] = None
_EXACT_TRIE_CACHE: Optional[PrefixTrie] = None
_FUZZY_TRIE_CACHE: Optional[PrefixTrie] = None


def _fuzzy_tanglish_key(word: str) -> str:
    """Normalize casual Reddit/X Tanglish spellings into a phonetic skeleton matching telugu_lexicon.txt."""
    # Map common multi-char tokens while keeping track of explicit 'M'
    s = word.strip()
    out: List[str] = []
    i = 0
    n = len(s)
    in_word = False
    after_vowel = False

    while i < n:
        low = s[i:].lower()
        ch = s[i]
        if ch == "M":
            out.append("M")
            after_vowel = False
            in_word = True
            i += 1
            continue
        matched = False
        for src, dst, is_vow in (
            ("ksh", "x", False),
            ("chh", "c", False),
            ("shh", "s", False),
            ("ch", "c", False),
            ("kh", "k", False),
            ("gh", "g", False),
            ("jh", "j", False),
            ("th", "t", False),
            ("dh", "d", False),
            ("ph", "p", False),
            ("bh", "b", False),
            ("sh", "s", False),
            ("nj", "n", False),
            ("~n", "n", False),
            ("aa", "a", True),
            ("ee", "i", True),
            ("ii", "i", True),
            ("oo", "u", True),
            ("uu", "u", True),
            ("ae", "e", True),
            ("ea", "e", True),
            ("oe", "o", True),
            ("oa", "o", True),
            ("ai", "ai", True),
            ("ei", "ai", True),
            ("au", "au", True),
            ("ou", "au", True),
            ("Ru", "ru", True),
            ("RU", "ru", True),
        ):
            if low.startswith(src.lower()):
                out.append(dst)
                after_vowel = is_vow
                in_word = True
                i += len(src)
                matched = True
                break
        if matched:
            continue

        c = ch.lower()
        next_c = s[i + 1].lower() if i + 1 < n else ""
        if in_word and after_vowel:
            if c == "m" and (i + 1 == n or next_c in "bpkggcjtTdDsSh"):
                out.append("M")
                after_vowel = False
                i += 1
                continue
            if c == "n" and next_c in "kggcjtd":
                out.append("M")
                after_vowel = False
                i += 1
                continue

        if c in "aeiou":
            out.append(c)
            after_vowel = True
            in_word = True
        elif c.isalpha():
            mapped = {"f": "p", "w": "v", "z": "j", "q": "k"}.get(c, c)
            out.append(mapped)
            after_vowel = False
            in_word = True
        i += 1

    collapsed: List[str] = []
    for c in "".join(out):
        if collapsed and c == collapsed[-1] and c.islower():
            continue
        collapsed.append(c)
    return "".join(collapsed)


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


def _load_word_lexicon() -> Tuple[Dict[str, str], Dict[str, List[str]], Dict[str, List[str]], Dict[str, List[str]]]:
    """Load curated Tanglish dictionary and 64k+ Telugu corpus lexicon lazily."""
    global _WORDS_CACHE, _FUZZY_WORDS_CACHE, _LEX_EXACT_CACHE, _LEX_PREFIX_CACHE
    global _EXACT_TRIE_CACHE, _FUZZY_TRIE_CACHE
    if (
        _WORDS_CACHE is not None
        and _FUZZY_WORDS_CACHE is not None
        and _LEX_EXACT_CACHE is not None
        and _LEX_PREFIX_CACHE is not None
        and _EXACT_TRIE_CACHE is not None
        and _FUZZY_TRIE_CACHE is not None
    ):
        return _WORDS_CACHE, _FUZZY_WORDS_CACHE, _LEX_EXACT_CACHE, _LEX_PREFIX_CACHE

    base_dir = Path(__file__).resolve().parent
    try:
        data = json.loads((base_dir / "telugu_words.json").read_text(encoding="utf-8"))
        words: Dict[str, str] = data.get("words", {})
    except OSError:
        words = {}

    exact_trie = PrefixTrie(max_per_node=6)
    fuzzy_trie = PrefixTrie(max_per_node=6)
    fuzzy: Dict[str, List[str]] = {}
    for idx, (k, v) in enumerate(words.items()):
        lk = k.lower()
        exact_trie.insert(lk, v, rank=idx)
        fk = _fuzzy_tanglish_key(k)
        bucket = fuzzy.setdefault(fk, [])
        if v not in bucket:
            bucket.append(v)
        fuzzy_trie.insert(fk, v, rank=idx)

    lex_exact: Dict[str, List[str]] = {}
    lex_prefix: Dict[str, List[str]] = {}
    lex_path = base_dir / "telugu_lexicon.txt"
    if lex_path.exists():
        try:
            for idx, row in enumerate(lex_path.read_text(encoding="utf-8").splitlines()):
                if "\t" not in row:
                    continue
                sk, w = row.split("\t", 1)
                eb = lex_exact.setdefault(sk, [])
                if len(eb) < 6:
                    eb.append(w)
                if idx < 18000:
                    fuzzy_trie.insert(sk, w, rank=10000 + idx)
                    for plen in (3, 4, 5):
                        if len(sk) >= plen:
                            pb = lex_prefix.setdefault(sk[:plen], [])
                            if len(pb) < 6:
                                pb.append(w)
        except OSError:
            pass

    _WORDS_CACHE = words
    _FUZZY_WORDS_CACHE = fuzzy
    _LEX_EXACT_CACHE = lex_exact
    _LEX_PREFIX_CACHE = lex_prefix
    _EXACT_TRIE_CACHE = exact_trie
    _FUZZY_TRIE_CACHE = fuzzy_trie
    return _WORDS_CACHE, _FUZZY_WORDS_CACHE, _LEX_EXACT_CACHE, _LEX_PREFIX_CACHE


def get_trie_indexes() -> Tuple[PrefixTrie, PrefixTrie]:
    """Return lazily loaded O(L) (exact_trie, fuzzy_trie) suggestion indexes."""
    _load_word_lexicon()
    assert _EXACT_TRIE_CACHE is not None and _FUZZY_TRIE_CACHE is not None
    return _EXACT_TRIE_CACHE, _FUZZY_TRIE_CACHE


def _add_unique(bucket: List[str], seen: set[str], candidate: str, limit: int) -> None:
    if candidate and candidate not in seen and len(bucket) < limit:
        seen.add(candidate)
        bucket.append(candidate)


def get_candidates(raw_buffer: str, max_results: int = 6) -> List[str]:
    """
    Generate ranked Google Input Tools-style candidates for a Tanglish buffer.

    Order:
      1. Exact primary Tanglish transliteration
      2. Literal మ్/న్ alternative + curated/corpus dictionary matches (64k+ words)
      3. Colloquial phonetic combos (th/t, dh/d, o/oe, etc.) + vowel/consonant variants
      Last: Exact raw English input (never first)
    """
    if not raw_buffer:
        return []

    if raw_buffer.startswith("\\"):
        word = raw_buffer[1:]
        return [word] if word else []

    max_results = max(2, max_results)
    telugu_limit = max_results - 1

    primary = transliterate_tanglish(raw_buffer)
    telugu_cands: List[str] = []
    seen: set[str] = {raw_buffer}

    if primary != raw_buffer:
        seen.add(primary)
        telugu_cands.append(primary)

    tokens = _tokenize_tanglish(raw_buffer)
    exact_words, fuzzy_words, lex_exact, _lex_prefix = _load_word_lexicon()
    exact_trie = _EXACT_TRIE_CACHE
    fuzzy_trie = _FUZZY_TRIE_CACHE
    lower_buf = raw_buffer.lower()
    fuzzy_buf = _fuzzy_tanglish_key(raw_buffer)

    # 2nd option when auto-sunna changed a word: preserve the literal మ్/న్ form
    literal = _transliterate_tanglish_literal(raw_buffer)
    if literal != primary:
        _add_unique(telugu_cands, seen, literal, telugu_limit)

    # Exact curated word dictionary hit (e.g. thodu -> తోడు, dhoni -> ధోని, edo -> ఏదో)
    if lower_buf in exact_words:
        _add_unique(telugu_cands, seen, exact_words[lower_buf], telugu_limit)

    # Double-consonant geminate disambiguation (e.g. tt -> త్త / ట్ట, tta -> త్త / ట్ట, ch -> చ / ఛ)
    if (
        len(tokens) >= 2
        and tokens[0][0] == "con"
        and tokens[1][0] == "con"
        and tokens[0][1] == tokens[1][1]
        and tokens[0][1] in ("t", "d", "n", "l")
    ):
        retro_pair = {"t": "T", "d": "D", "n": "N", "l": "L"}[tokens[0][1]]
        rest = "".join(t for _, t in tokens[2:])
        if not rest:
            _add_unique(telugu_cands, seen, transliterate_tanglish(retro_pair * 2 + "a"), telugu_limit)
            _add_unique(telugu_cands, seen, transliterate_tanglish(tokens[0][1] * 2 + "a"), telugu_limit)
        else:
            _add_unique(telugu_cands, seen, transliterate_tanglish(retro_pair * 2 + rest), telugu_limit)

    # Optional open-source indic-transliteration (ITRANS / HK) alternatives
    for cand in _indic_transliterate_candidates(raw_buffer):
        _add_unique(telugu_cands, seen, cand, telugu_limit)

    # Fuzzy social-Tanglish dictionary hit + 64k corpus exact skeleton hit
    if len(lower_buf) >= 3:
        for word in fuzzy_words.get(fuzzy_buf, ()):
            _add_unique(telugu_cands, seen, word, telugu_limit)
        for word in lex_exact.get(fuzzy_buf, ()):
            _add_unique(telugu_cands, seen, word, telugu_limit)

    # O(L) Trie prefix suggestions from curated & 64k+ corpus (3+ chars at top)
    if len(lower_buf) >= 3:
        lex_hits = 0
        if exact_trie is not None:
            for word in exact_trie.prefix(lower_buf, limit=telugu_limit):
                if lex_hits >= 2:
                    break
                before = len(telugu_cands)
                _add_unique(telugu_cands, seen, word, telugu_limit)
                if len(telugu_cands) > before:
                    lex_hits += 1
        if fuzzy_trie is not None:
            for word in fuzzy_trie.prefix(fuzzy_buf, limit=telugu_limit):
                if lex_hits >= 3:
                    break
                before = len(telugu_cands)
                _add_unique(telugu_cands, seen, word, telugu_limit)
                if len(telugu_cands) > before:
                    lex_hits += 1
            if lex_hits < 3 and len(fuzzy_buf) > 3:
                for pkey in (fuzzy_buf[:5], fuzzy_buf[:4], fuzzy_buf[:3]):
                    if len(pkey) >= 3 and pkey != fuzzy_buf:
                        for word in fuzzy_trie.prefix(pkey, limit=telugu_limit):
                            if lex_hits >= 3:
                                break
                            before = len(telugu_cands)
                            _add_unique(telugu_cands, seen, word, telugu_limit)
                            if len(telugu_cands) > before:
                                lex_hits += 1

    # Single bare vowel: offer long/short + O(L) Trie dictionary hits
    if len(tokens) == 1 and tokens[0][0] == "vow":
        vow_tok = tokens[0][1]
        for alt in _VOWEL_ALTS.get(vow_tok, []):
            if alt in VOWELS:
                _add_unique(telugu_cands, seen, VOWELS[alt], telugu_limit)
        if exact_trie is not None:
            for word in exact_trie.prefix(lower_buf, limit=telugu_limit):
                if len(telugu_cands) >= telugu_limit:
                    break
                if len(word) > 1:
                    _add_unique(telugu_cands, seen, word, telugu_limit)

    # Single bare consonant: offer inherent-'a' forms + consonant variants first
    if len(tokens) == 1 and tokens[0][0] == "con":
        con_tok = tokens[0][1]
        _add_unique(telugu_cands, seen, CONSONANTS[con_tok], telugu_limit)
        for alt in _CONSONANT_ALTS.get(con_tok, []):
            if alt in CONSONANTS:
                _add_unique(telugu_cands, seen, CONSONANTS[alt], telugu_limit)
        for alt in _CONSONANT_ALTS.get(con_tok, []):
            if alt in CONSONANTS:
                _add_unique(telugu_cands, seen, CONSONANTS[alt] + VIRAMA, telugu_limit)
        if con_tok in ("n", "m"):
            _add_unique(telugu_cands, seen, ANUSVARA, telugu_limit)

    # Trailing nasal: 'n'/'m' at end of word -> sunna (ం) & literal virama
    if tokens and tokens[-1] in (("con", "n"), ("con", "m")) and len(tokens) > 1:
        prefix = "".join(tok for _, tok in tokens[:-1])
        _add_unique(telugu_cands, seen, transliterate_tanglish(prefix + "M"), telugu_limit)
        _add_unique(telugu_cands, seen, _transliterate_tanglish_literal(raw_buffer), telugu_limit)

    # Colloquial Reddit/X Tanglish combos:
    # 'th'/'dh' + vowel length (e.g., tho -> తో/తొ/థో, dho -> దో/దొ/ధో, thopu -> తోపు)
    vow_indices = [idx for idx, (kind, tok) in enumerate(tokens) if kind == "vow" and tok in _VOWEL_ALTS]
    has_aspirate_td = any(kind == "con" and tok in ("th", "dh") for kind, tok in tokens)
    if has_aspirate_td:
        deaspirated = [
            "t" if (kind == "con" and tok == "th") else ("d" if (kind == "con" and tok == "dh") else tok)
            for kind, tok in tokens
        ]
        if vow_indices:
            deasp_long = list(deaspirated)
            vi0 = vow_indices[0]
            deasp_long[vi0] = _VOWEL_ALTS[tokens[vi0][1]][0]
            _add_unique(telugu_cands, seen, transliterate_tanglish("".join(deasp_long)), telugu_limit)
        _add_unique(telugu_cands, seen, transliterate_tanglish("".join(deaspirated)), telugu_limit)

    # For 2-token CV syllables with non-'a' vowel (e.g. jo, do, to, mo, ku, du, ju),
    # include the long-vowel form (జో, దో, తో, మో, కూ, దూ, జూ) right near the top
    if (
        len(tokens) == 2
        and tokens[0][0] == "con"
        and tokens[1][0] == "vow"
        and tokens[1][1] in _VOWEL_ALTS
        and tokens[1][1] != "a"
    ):
        long_v = _VOWEL_ALTS[tokens[1][1]][0]
        _add_unique(telugu_cands, seen, transliterate_tanglish(tokens[0][1] + long_v), telugu_limit)
        if tokens[0][1] in ("t", "d"):
            retro = "T" if tokens[0][1] == "t" else "D"
            _add_unique(telugu_cands, seen, transliterate_tanglish(retro + tokens[1][1]), telugu_limit)
            _add_unique(telugu_cands, seen, transliterate_tanglish(retro + long_v), telugu_limit)

    # Consonant ambiguity substitutions (retroflex/aspirated/sibilant variants)
    for idx, (kind, tok) in enumerate(tokens):
        if kind == "con" and tok in _CONSONANT_ALTS:
            for alt in _CONSONANT_ALTS[tok]:
                swapped = [t for _, t in tokens]
                swapped[idx] = alt
                _add_unique(telugu_cands, seen, transliterate_tanglish("".join(swapped)), telugu_limit)

    # Single vowel length alternatives (placed after consonant swaps, before trailing bare consonant)
    for idx in vow_indices:
        for alt in _VOWEL_ALTS[tokens[idx][1]]:
            swapped = [t for _, t in tokens]
            swapped[idx] = alt
            _add_unique(telugu_cands, seen, transliterate_tanglish("".join(swapped)), telugu_limit)

    # Two-vowel length toggle (e.g. 'Edo'/'edo' -> 'ఏదో', 'emi' -> 'ఏమీ')
    if len(vow_indices) == 2:
        combined = [t for _, t in tokens]
        for idx in vow_indices:
            combined[idx] = _VOWEL_ALTS[tokens[idx][1]][0]
        _add_unique(telugu_cands, seen, transliterate_tanglish("".join(combined)), telugu_limit)

    # Trailing bare consonant (e.g. 'telug' -> 'తెలుగ' or 'bhaarat' -> 'భారత')
    if len(tokens) > 1 and tokens[-1][0] == "con":
        _add_unique(telugu_cands, seen, transliterate_tanglish(raw_buffer + "a"), telugu_limit)

    # Common Telugu word suggestions for 2-char prefixes via O(L) Trie (fill remaining slots)
    if len(lower_buf) == 2 and exact_trie is not None:
        for word in exact_trie.prefix(lower_buf, limit=telugu_limit):
            if len(telugu_cands) >= telugu_limit:
                break
            _add_unique(telugu_cands, seen, word, telugu_limit)

    # Mandatory rule: exact raw English input is ALWAYS the last option
    return telugu_cands[:telugu_limit] + [raw_buffer]


@dataclass
class KeyResult:
    """Differential update instruction for OS input hooks or IBus."""

    backspaces: int
    insert_text: str
    preedit_text: str
    mode: InputMode
    consumed: bool = True
    committed_text: str = ""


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
        self.selected_index: int = 0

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
        self.selected_index = 0

    def get_candidates(self, max_results: int = 6) -> List[str]:
        """Return ranked candidates for the current raw_buffer."""
        if self.mode != InputMode.TANGLISH or not self.raw_buffer:
            return []
        return get_candidates(self.raw_buffer, max_results=max_results)

    def move_selection(self, delta: int, max_results: int = 6) -> int:
        """Move the highlighted candidate index circularly."""
        cands = self.get_candidates(max_results=max_results)
        if not cands:
            self.selected_index = 0
            return 0
        self.selected_index = (self.selected_index + delta) % len(cands)
        return self.selected_index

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

    def commit_candidate(self, index: Optional[int] = None, max_results: int = 6) -> KeyResult:
        """Commit candidate at `index` (default `selected_index`) and reset pre-edit buffer."""
        cands = self.get_candidates(max_results=max_results)
        if not cands:
            self.reset_buffer()
            return KeyResult(0, "", "", self.mode, consumed=False, committed_text="")

        chosen_idx = self.selected_index if index is None else index
        if chosen_idx < 0 or chosen_idx >= len(cands):
            chosen_idx = 0
        chosen = cands[chosen_idx]

        old = self.preedit_telugu
        cpl = 0
        limit = min(len(old), len(chosen))
        while cpl < limit and old[cpl] == chosen[cpl]:
            cpl += 1
        backspaces = len(old) - cpl
        insert_text = chosen[cpl:]

        self.reset_buffer()
        return KeyResult(
            backspaces=backspaces,
            insert_text=insert_text,
            preedit_text="",
            mode=self.mode,
            consumed=True,
            committed_text=chosen,
        )

    def process_key(self, char: str) -> KeyResult:
        """Process a single printable character or control token ('BACKSPACE', 'SPACE', 'ENTER', 'TAB', 'ESCAPE')."""
        if self.mode == InputMode.ENGLISH:
            return KeyResult(0, "", "", self.mode, consumed=False)

        if char == "BACKSPACE":
            if self.mode == InputMode.TANGLISH and self.raw_buffer:
                self.raw_buffer = self.raw_buffer[:-1]
                self.selected_index = 0
                if not self.raw_buffer:
                    self.inline_escape = False
                    return self._diff_update("")
                if self.inline_escape:
                    return self._diff_update(self.raw_buffer[1:])
                return self._diff_update(transliterate_tanglish(self.raw_buffer))
            return KeyResult(0, "", "", self.mode, consumed=False)

        if char in ("SPACE", "ENTER", "TAB"):
            if self.mode == InputMode.TANGLISH and self.raw_buffer and not self.inline_escape:
                res = self.commit_candidate(self.selected_index)
                res.consumed = False
                return res
            committed = self.preedit_telugu
            self.reset_buffer()
            return KeyResult(0, "", "", self.mode, consumed=False, committed_text=committed)

        if char == "ESCAPE" or (len(char) == 1 and char.isspace()):
            self.reset_buffer()
            return KeyResult(0, "", "", self.mode, consumed=False)

        if len(char) != 1:
            self.reset_buffer()
            return KeyResult(0, "", "", self.mode, consumed=False)

        if self.mode == InputMode.INSCRIPT:
            mapped = INSCRIPT_MAP.get(char)
            if mapped is not None:
                return KeyResult(0, mapped, mapped, self.mode, consumed=True, committed_text=mapped)
            return KeyResult(0, "", "", self.mode, consumed=False)

        # Tanglish Phonetic Mode
        if char == "\\" and not self.raw_buffer:
            self.raw_buffer = "\\"
            self.inline_escape = True
            self.selected_index = 0
            return KeyResult(0, "", "", self.mode, consumed=True)

        if self.inline_escape:
            if char == "\\" and self.raw_buffer == "\\":
                self.reset_buffer()
                return KeyResult(0, "\\", "", self.mode, consumed=True, committed_text="\\")
            if char.isalnum() or char in ("_", "-", "."):
                self.raw_buffer += char
                return self._diff_update(self.raw_buffer[1:])
            committed = self.preedit_telugu
            self.reset_buffer()
            return KeyResult(0, "", "", self.mode, consumed=False, committed_text=committed)

        # Number keys 1-9 select and commit candidate when candidate popup is active
        if self.raw_buffer and "1" <= char <= "9":
            cands = self.get_candidates()
            idx = int(char) - 1
            if idx < len(cands):
                return self.commit_candidate(idx)
            committed = self.preedit_telugu
            self.reset_buffer()
            return KeyResult(0, "", "", self.mode, consumed=False, committed_text=committed)

        # Standalone digits pass straight through without opening candidate popup
        if not self.raw_buffer and char.isdigit():
            return KeyResult(0, "", "", self.mode, consumed=False)

        if char.isalnum() or char in ("~", "@"):
            self.raw_buffer += char
            self.selected_index = 0
            new_te = transliterate_tanglish(self.raw_buffer)
            return self._diff_update(new_te)

        # Punctuation commits current word
        if self.raw_buffer:
            res = self.commit_candidate(self.selected_index)
            res.consumed = False
            return res
        self.reset_buffer()
        return KeyResult(0, "", "", self.mode, consumed=False)
