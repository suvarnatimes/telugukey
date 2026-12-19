import ast
import codecs
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.telugu_engine import INSCRIPT_MAP
from windows.keyman.generate_layouts import build_klc, build_kmn, build_kps, main as generate_main
from windows.tsf.generate_tsf_dict import main as generate_tsf_dict_main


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

    def test_tsf_cpp_core_and_dictionary_parity(self) -> None:
        generate_tsf_dict_main()
        dict_path = ROOT / "windows" / "tsf" / "telugu_tsf_dict.tsv"
        self.assertTrue(dict_path.exists())
        self.assertGreater(dict_path.stat().st_size, 1_000_000)

        tsf_cpp = (ROOT / "windows" / "tsf" / "tsf_ime.cpp").read_text(encoding="utf-8")
        self.assertIn("ITfTextInputProcessorEx", tsf_cpp)
        self.assertIn("InstallLayoutOrTip", tsf_cpp)
        self.assertIn("0x044A", tsf_cpp)

        if shutil.which("g++"):
            with tempfile.TemporaryDirectory() as tmpdir:
                exe = Path(tmpdir) / "test_telugu_core"
                subprocess.run(
                    [
                        "g++",
                        "-std=c++17",
                        "-O2",
                        "-Wall",
                        "-Wextra",
                        "-Werror",
                        str(ROOT / "windows" / "tsf" / "telugu_core.cpp"),
                        str(ROOT / "windows" / "tsf" / "test_core.cpp"),
                        "-o",
                        str(exe),
                    ],
                    check=True,
                )
                subprocess.run([str(exe), str(dict_path)], check=True)


if __name__ == "__main__":
    unittest.main()
