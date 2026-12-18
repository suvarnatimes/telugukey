import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.telugu_engine import (
    INSCRIPT_MAP,
    InputMode,
    TeluguKeyboardEngine,
    get_keymap_reference,
    transliterate_tanglish,
)


def replay_keys(engine: TeluguKeyboardEngine, keys: list[str]) -> str:
    """Simulate an OS input target receiving KeyResult backspaces & inserts."""
    buf: list[str] = []
    for key in keys:
        res = engine.process_key(key)
        if res.consumed:
            if res.backspaces:
                del buf[-res.backspaces :]
            buf.extend(res.insert_text)
        elif key == "BACKSPACE":
            if buf:
                buf.pop()
        elif key == "SPACE":
            buf.append(" ")
        elif len(key) == 1:
            buf.append(key)
    return "".join(buf)


class TestTeluguEngine(unittest.TestCase):
    def test_all_vowels(self):
        cases = [
            ("a", "అ"),
            ("aa", "ఆ"),
            ("A", "ఆ"),
            ("i", "ఇ"),
            ("ii", "ఈ"),
            ("ee", "ఈ"),
            ("I", "ఈ"),
            ("u", "ఉ"),
            ("uu", "ఊ"),
            ("oo", "ఊ"),
            ("U", "ఊ"),
            ("Ru", "ఋ"),
            ("R", "ఋ"),
            ("RU", "ౠ"),
            ("e", "ఎ"),
            ("ae", "ఏ"),
            ("E", "ఏ"),
            ("ai", "ఐ"),
            ("ei", "ఐ"),
            ("o", "ఒ"),
            ("oe", "ఓ"),
            ("O", "ఓ"),
            ("au", "ఔ"),
            ("ou", "ఔ"),
        ]
        for latin, expected in cases:
            with self.subTest(latin=latin):
                self.assertEqual(transliterate_tanglish(latin), expected)

    def test_all_consonants_with_inherent_a(self):
        cases = [
            ("ka", "క"), ("kha", "ఖ"), ("Ka", "ఖ"),
            ("ga", "గ"), ("gha", "ఘ"), ("Ga", "ఘ"), ("nga", "ఙ"),
            ("cha", "చ"), ("chha", "ఛ"), ("Cha", "ఛ"),
            ("ja", "జ"), ("jha", "ఝ"), ("Ja", "ఝ"), ("nya", "ఞ"),
            ("Ta", "ట"), ("Tha", "ఠ"), ("Da", "డ"), ("Dha", "ఢ"), ("Na", "ణ"),
            ("ta", "త"), ("tha", "థ"), ("da", "ద"), ("dha", "ధ"), ("na", "న"),
            ("pa", "ప"), ("pha", "ఫ"), ("fa", "ఫ"), ("ba", "బ"), ("bha", "భ"), ("ma", "మ"),
            ("ya", "య"), ("ra", "ర"), ("rra", "ఱ"), ("la", "ల"), ("La", "ళ"),
            ("va", "వ"), ("wa", "వ"), ("sha", "శ"), ("Sa", "శ"),
            ("Sha", "ష"), ("shha", "ష"), ("sa", "స"), ("ha", "హ"),
            ("ksha", "క్ష"), ("xa", "క్ష"), ("tra", "త్ర"), ("jnya", "జ్ఞ"), ("gya", "జ్ఞ"),
        ]
        for latin, expected in cases:
            with self.subTest(latin=latin):
                self.assertEqual(transliterate_tanglish(latin), expected)

    def test_gunintalu(self):
        expected = "క కా కి కీ కు కూ కృ కౄ కె కే కై కొ కో కౌ"
        actual = transliterate_tanglish("ka kaa ki kii ku kuu kRu kRU ke kae kai ko koe kau")
        self.assertEqual(actual, expected)

    def test_modifiers_and_ottulu_words(self):
        self.assertEqual(transliterate_tanglish("telugu"), "తెలుగు")
        self.assertEqual(transliterate_tanglish("namaskaaraM"), "నమస్కారం")
        self.assertEqual(transliterate_tanglish("amma"), "అమ్మ")
        self.assertEqual(transliterate_tanglish("akkaDa"), "అక్కడ")
        self.assertEqual(transliterate_tanglish("bhaarat"), "భారత్")
        self.assertEqual(transliterate_tanglish("aaMdhra"), "ఆంధ్ర")
        self.assertEqual(transliterate_tanglish("vidya"), "విద్య")
        self.assertEqual(transliterate_tanglish("kRShNa"), "కృష్ణ")
        self.assertEqual(transliterate_tanglish("strI"), "స్త్రీ")
        self.assertEqual(transliterate_tanglish("lakShmi"), "లక్ష్మి")
        self.assertEqual(transliterate_tanglish("duHkhaM"), "దుఃఖం")
        self.assertEqual(transliterate_tanglish("aa@"), "ఆఁ")

    def test_inline_escape(self):
        self.assertEqual(transliterate_tanglish("\\laptop telugu"), "laptop తెలుగు")
        self.assertEqual(transliterate_tanglish("\\\\ telugu"), "\\ తెలుగు")

        eng = TeluguKeyboardEngine(InputMode.TANGLISH)
        out = replay_keys(eng, list("\\laptop") + ["SPACE"] + list("telugu"))
        self.assertEqual(out, "laptop తెలుగు")

        # Backspace inside inline escape
        eng.reset_buffer()
        out2 = replay_keys(eng, ["\\", "a", "b", "BACKSPACE", "c", "SPACE"])
        self.assertEqual(out2, "ac ")

        # Cancel inline escape right after backslash
        eng.reset_buffer()
        res_slash = eng.process_key("\\")
        self.assertTrue(res_slash.consumed)
        res_bs = eng.process_key("BACKSPACE")
        self.assertTrue(res_bs.consumed)
        self.assertFalse(eng.inline_escape)

    def test_key_by_key_diff_and_backspace_in_conjuncts(self):
        eng = TeluguKeyboardEngine(InputMode.TANGLISH)
        out = replay_keys(eng, list("telugu"))
        self.assertEqual(out, "తెలుగు")

        # Step back through gunintam & conjuncts
        res = eng.process_key("BACKSPACE")
        self.assertEqual(res.preedit_text, "తెలుగ్")

        eng2 = TeluguKeyboardEngine(InputMode.TANGLISH)
        buf = list(replay_keys(eng2, list("ksha")))
        self.assertEqual("".join(buf), "క్ష")

        # Backspacing 'a' leaves virama on క్ష -> క్ష్
        for key, expected in [
            ("BACKSPACE", "క్ష్"),
            ("BACKSPACE", "క్స్"),
            ("BACKSPACE", "క్"),
            ("BACKSPACE", ""),
        ]:
            res = eng2.process_key(key)
            if res.backspaces:
                del buf[-res.backspaces :]
            buf.extend(res.insert_text)
            self.assertEqual("".join(buf), expected)

    def test_skip_and_inscript_modes(self):
        eng = TeluguKeyboardEngine(InputMode.TANGLISH)
        self.assertEqual(eng.cycle_mode(), InputMode.INSCRIPT)
        res = eng.process_key("k")
        self.assertEqual(res.insert_text, "క")

        # CapsLock toggle from InScript -> English -> restores InScript
        self.assertEqual(eng.toggle_english_skip(), InputMode.ENGLISH)
        res_en = eng.process_key("k")
        self.assertFalse(res_en.consumed)
        self.assertEqual(eng.toggle_english_skip(), InputMode.INSCRIPT)

        # Cycle InScript -> English -> Tanglish
        self.assertEqual(eng.cycle_mode(), InputMode.ENGLISH)
        self.assertEqual(eng.cycle_mode(), InputMode.TANGLISH)

    def test_inscript_extended_keys(self):
        eng = TeluguKeyboardEngine(InputMode.INSCRIPT)
        self.assertEqual(eng.process_key("D").insert_text, "అ")
        self.assertEqual(eng.process_key("%").insert_text, "జ్ఞ")
        self.assertEqual(eng.process_key("^").insert_text, "త్ర")
        self.assertEqual(eng.process_key("&").insert_text, "క్ష")
        self.assertEqual(eng.process_key("*").insert_text, "శ్ర")
        self.assertEqual(eng.process_key("_").insert_text, "ః")
        self.assertEqual(eng.process_key("=").insert_text, "ృ")
        self.assertEqual(eng.process_key("+").insert_text, "ఋ")
        self.assertGreater(len(INSCRIPT_MAP), 65)

    def test_escape_and_non_char_tokens(self):
        eng = TeluguKeyboardEngine(InputMode.TANGLISH)
        replay_keys(eng, list("telugu"))
        res = eng.process_key("ESCAPE")
        self.assertFalse(res.consumed)
        self.assertEqual(eng.raw_buffer, "")
        self.assertEqual(eng.preedit_telugu, "")

    def test_keymap_reference_helper(self):
        ref = get_keymap_reference()
        self.assertIn("shortcuts", ref)
        self.assertIn("tanglish_vowels", ref)
        self.assertIn("tanglish_consonants", ref)
        self.assertGreater(len(ref["tanglish_vowels"]), 10)


if __name__ == "__main__":
    unittest.main()
