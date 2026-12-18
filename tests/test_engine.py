import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.telugu_engine import (
    INSCRIPT_MAP,
    InputMode,
    TeluguKeyboardEngine,
    get_candidates,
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
            if res.backspaces:
                del buf[-res.backspaces :]
            buf.extend(res.insert_text)
            buf.append(" ")
        elif len(key) == 1:
            if res.backspaces:
                del buf[-res.backspaces :]
            buf.extend(res.insert_text)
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
            ("ga", "గ"), ("gha", "ఘ"), ("Ga", "ఘ"), ("~na", "ఙ"),
            ("cha", "చ"), ("chha", "ఛ"), ("Cha", "ఛ"),
            ("ja", "జ"), ("jha", "ఝ"), ("Ja", "ఝ"), ("nja", "ఞ"),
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
        # Natural sunna (ం) words without needing Shift+M
        self.assertEqual(transliterate_tanglish("midhunam"), "మిధునం")
        self.assertEqual(transliterate_tanglish("ambaram"), "అంబరం")
        self.assertEqual(transliterate_tanglish("sambaram"), "సంబరం")
        self.assertEqual(transliterate_tanglish("bangaaram"), "బంగారం")
        self.assertEqual(transliterate_tanglish("dhanyavaadaalu"), "ధన్యవాదాలు")

    def test_inline_escape(self):
        self.assertEqual(transliterate_tanglish("\\laptop telugu"), "laptop తెలుగు")
        self.assertEqual(transliterate_tanglish("\\\\ telugu"), "\\ తెలుగు")

        eng = TeluguKeyboardEngine(InputMode.TANGLISH)
        out = replay_keys(eng, list("\\laptop") + ["SPACE"] + list("telugu"))
        self.assertEqual(out, "laptop తెలుగు")

        eng.reset_buffer()
        out2 = replay_keys(eng, ["\\", "a", "b", "BACKSPACE", "c", "SPACE"])
        self.assertEqual(out2, "ac ")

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

        eng.reset_buffer()
        replay_keys(eng, list("telugu"))
        res = eng.process_key("BACKSPACE")
        self.assertEqual(res.preedit_text, "తెలుగ్")

        eng2 = TeluguKeyboardEngine(InputMode.TANGLISH)
        buf = list(replay_keys(eng2, list("ksha")))
        self.assertEqual("".join(buf), "క్ష")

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

        self.assertEqual(eng.toggle_english_skip(), InputMode.ENGLISH)
        res_en = eng.process_key("k")
        self.assertFalse(res_en.consumed)
        self.assertEqual(eng.toggle_english_skip(), InputMode.INSCRIPT)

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

    def test_candidates_ambiguous_letters(self):
        s_cands = get_candidates("s")
        self.assertEqual(s_cands[0], "స్")
        for expected in ("స", "శ", "ష"):
            self.assertIn(expected, s_cands)

        t_cands = get_candidates("t")
        for expected in ("త", "ట", "థ", "ఠ"):
            self.assertIn(expected, t_cands)

        d_cands = get_candidates("d")
        for expected in ("ద", "డ", "ధ", "ఢ"):
            self.assertIn(expected, d_cands)

        n_cands = get_candidates("n")
        for expected in ("న", "ణ"):
            self.assertIn(expected, n_cands)

        l_cands = get_candidates("l")
        for expected in ("ల", "ళ"):
            self.assertIn(expected, l_cands)

        sa_cands = get_candidates("sa")
        self.assertEqual(sa_cands[0], "స")
        self.assertIn("శ", sa_cands)
        self.assertIn("ష", sa_cands)
        self.assertIn("సా", sa_cands)

        andam_cands = get_candidates("andam")
        self.assertEqual(andam_cands[0], "అందం")
        self.assertIn("అన్దమ్", andam_cands)

        midhunam_cands = get_candidates("midhunam")
        self.assertEqual(midhunam_cands[0], "మిధునం")
        self.assertEqual(midhunam_cands[1], "మిధునమ్")
        self.assertEqual(midhunam_cands[-1], "midhunam")

        ambaram_cands = get_candidates("ambaram")
        self.assertEqual(ambaram_cands[0], "అంబరం")
        self.assertEqual(ambaram_cands[1], "అమ్బరమ్")

        sambaram_cands = get_candidates("sambaram")
        self.assertEqual(sambaram_cands[0], "సంబరం")
        self.assertEqual(sambaram_cands[1], "సమ్బరమ్")

        namas_cands = get_candidates("namas")
        self.assertEqual(namas_cands[0], "నమస్")
        self.assertIn("నమస్కారం", namas_cands)

        self.assertEqual(transliterate_tanglish("Edoe"), "ఏదో")
        self.assertEqual(transliterate_tanglish("aedoe"), "ఏదో")
        edo_cands = get_candidates("edo")
        self.assertEqual(edo_cands[0], "ఎదొ")
        self.assertEqual(edo_cands[1], "ఏదో")
        e_cands = get_candidates("e")
        self.assertIn("ఏ", e_cands)
        self.assertGreater(len(e_cands), 3)

        # Social/Reddit Tanglish: tho/dho/thodu/dhoni/natho/ledhu
        self.assertIn("తో", get_candidates("tho"))
        self.assertIn("దో", get_candidates("dho"))
        self.assertIn("తోడు", get_candidates("thodu"))
        self.assertIn("ధోని", get_candidates("dhoni"))
        self.assertIn("నాతో", get_candidates("natho"))
        self.assertIn("లేదు", get_candidates("ledhu"))
        self.assertIn("తోపు", get_candidates("thopu"))

        # All CV syllables offer long vowels & retroflexes cleanly
        self.assertIn("జో", get_candidates("jo"))
        self.assertIn("మో", get_candidates("mo"))
        self.assertIn("డో", get_candidates("do"))
        self.assertIn("టో", get_candidates("to"))
        self.assertIn("కూ", get_candidates("ku"))
        self.assertIn("దూ", get_candidates("du"))
        self.assertIn("తూ", get_candidates("tu"))
        self.assertIn("జూ", get_candidates("ju"))

        # 64k+ lexicon: poetic, Sanskrit-mixed, pure Telugu, and places
        self.assertIn("కనుదోయి", get_candidates("kanudoyi"))
        self.assertIn("పయోధి", get_candidates("payodhi"))
        self.assertIn("వెన్నెల", get_candidates("vennela"))
        self.assertIn("శ్రీశైలం", get_candidates("srishailam"))
        self.assertIn("భద్రాచలం", get_candidates("bhadrachalam"))
        self.assertIn("విజయవాడ", get_candidates("vijayawada"))

    def test_candidates_raw_english_last_and_unique(self):
        samples = [
            "s", "sa", "t", "d", "n", "l", "k", "g", "ch", "p", "b",
            "aa", "namas", "namaskaaraM", "telugu", "andam",
        ]
        for word in samples:
            with self.subTest(word=word):
                cands = get_candidates(word)
                self.assertGreaterEqual(len(cands), 2)
                self.assertEqual(cands[-1], word)
                self.assertNotEqual(cands[0], word)
                self.assertEqual(len(cands), len(set(cands)))

    def test_commit_candidate_and_selection(self):
        # 1. Arrow selection + Space commits highlighted Telugu candidate
        eng = TeluguKeyboardEngine(InputMode.TANGLISH)
        out = replay_keys(eng, ["s", "a"])
        self.assertEqual(out, "స")
        eng.move_selection(1)  # -> 'శ'
        res = eng.process_key("SPACE")
        self.assertEqual(res.committed_text, "శ")
        self.assertEqual(res.backspaces, 1)
        self.assertEqual(res.insert_text, "శ")
        self.assertEqual(eng.raw_buffer, "")
        self.assertEqual(eng.selected_index, 0)

        # 2. Selecting last candidate (raw English) commits raw input cleanly
        eng2 = TeluguKeyboardEngine(InputMode.TANGLISH)
        buf = list(replay_keys(eng2, ["s", "a"]))
        cands = eng2.get_candidates()
        last_key = str(len(cands))
        res_raw = eng2.process_key(last_key)
        self.assertTrue(res_raw.consumed)
        self.assertEqual(res_raw.committed_text, "sa")
        if res_raw.backspaces:
            del buf[-res_raw.backspaces :]
        buf.extend(res_raw.insert_text)
        self.assertEqual("".join(buf), "sa")
        self.assertEqual(eng2.raw_buffer, "")

        # 3. Direct commit_candidate by index (lexicon match in 'namas')
        eng3 = TeluguKeyboardEngine(InputMode.TANGLISH)
        buf3 = list(replay_keys(eng3, list("namas")))
        cands3 = eng3.get_candidates()
        idx_namaskaram = cands3.index("నమస్కారం")
        res3 = eng3.commit_candidate(idx_namaskaram)
        self.assertEqual(res3.committed_text, "నమస్కారం")
        if res3.backspaces:
            del buf3[-res3.backspaces :]
        buf3.extend(res3.insert_text)
        self.assertEqual("".join(buf3), "నమస్కారం")
        self.assertEqual(eng3.raw_buffer, "")

        # 4. Standalone digits pass through without opening candidate buffer
        eng4 = TeluguKeyboardEngine(InputMode.TANGLISH)
        res_digit = eng4.process_key("5")
        self.assertFalse(res_digit.consumed)
        self.assertEqual(eng4.raw_buffer, "")

        # 5. Punctuation (?, /, ", ') immediately after a Telugu word commits cleanly with no extra space
        for punct in ("?", "/", '"', "'"):
            eng5 = TeluguKeyboardEngine(InputMode.TANGLISH)
            out5 = replay_keys(eng5, list("amma") + [punct])
            self.assertEqual(out5, f"అమ్మ{punct}")
            self.assertEqual(eng5.raw_buffer, "")


if __name__ == "__main__":
    unittest.main()
