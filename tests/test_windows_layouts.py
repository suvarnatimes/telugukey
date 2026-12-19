import ast
import codecs
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.telugu_engine import INSCRIPT_MAP
from windows.keyman.generate_layouts import build_klc, build_kmn, build_kps, main as generate_main


class TestWindowsLanguageBarLayouts(unittest.TestCase):
    def test_kmn_contains_all_modes_and_inscript_mappings(self) -> None:
        kmn = build_kmn()
        self.assertIn("store(&KEYBOARDVERSION) '0.0.1'", kmn)
        self.assertIn("[CTRL K_SPACE]", kmn)
        self.assertIn("[K_CAPS]", kmn)
        self.assertIn("group(tanglish)", kmn)
        self.assertIn("group(inscript)", kmn)
        self.assertIn("group(english_pass)", kmn)
        self.assertIn("dk(esc_start)", kmn)
        for ch in INSCRIPT_MAP.values():
            self.assertIn(ch, kmn)

    def test_kps_metadata_valid(self) -> None:
        kps = build_kps()
        self.assertIn("<Name>Telugu Dual Keyboard</Name>", kps)
        self.assertIn(r"..\build\telugukey.kmx", kps)
        self.assertIn('<Language ID="te">Telugu</Language>', kps)
        self.assertIn('<Author URL="">suvarnatimes</Author>', kps)

    def test_klc_format_and_utf16_output(self) -> None:
        generate_main()
        klc_path = ROOT / "windows" / "msklc" / "telugu_inscript.klc"
        raw = klc_path.read_bytes()
        self.assertTrue(raw.startswith(codecs.BOM_UTF16_LE))
        text = raw.decode("utf-16")
        self.assertIn('LOCALEID\t"0000044a"', text)
        self.assertIn('LOCALENAME\t"te-IN"', text)
        self.assertIn("LIGATURE", text)
        self.assertEqual(text, build_klc())

    def test_windows_hook_declares_language_bar_coexistence(self) -> None:
        win_path = ROOT / "windows" / "telugu_keyboard_win.py"
        src = win_path.read_text(encoding="utf-8")
        ast.parse(src)
        self.assertIn("TELUGU_LANGID = 0x044A", src)
        self.assertIn("def is_native_telugu_layout_active", src)
        self.assertIn("GetKeyboardLayout", src)


if __name__ == "__main__":
    unittest.main()
