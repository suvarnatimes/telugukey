import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import __version__
from core.telugu_engine import (
    get_candidates,
    get_trie_indexes,
    is_indic_transliteration_available,
)
from core.trie import PrefixTrie
from core.voice_typing import (
    DEFAULT_MODEL_KEY,
    WHISPER_MODELS,
    VoiceState,
    VoiceTypingController,
    build_whisper_command,
    clean_transcript,
)


class TestPrefixTrie(unittest.TestCase):
    def test_insert_exact_and_prefix_ranking(self) -> None:
        trie = PrefixTrie(max_per_node=4)
        trie.insert("namas", "నమస్తే", rank=20)
        trie.insert("namaskaaram", "నమస్కారం", rank=5)
        trie.insert("namas", "నమస్", rank=10)
        trie.insert("nanna", "నాన్న", rank=2)
        trie.insert("nanna", "నాన్న", rank=1)  # improve rank, no duplicate

        self.assertEqual(trie.exact("namas"), ["నమస్", "నమస్తే"])
        self.assertEqual(trie.prefix("nam"), ["నమస్కారం", "నమస్", "నమస్తే"])
        self.assertEqual(trie.prefix("na", limit=2), ["నాన్న", "నమస్కారం"])
        self.assertEqual(trie.exact("missing"), [])
        self.assertEqual(trie.prefix("zzz"), [])

    def test_loaded_engine_trie_indexes(self) -> None:
        exact_trie, fuzzy_trie = get_trie_indexes()
        self.assertGreater(len(exact_trie), 500)
        self.assertGreater(len(fuzzy_trie), 10000)
        self.assertIn("నమస్కారం", exact_trie.prefix("namas"))


class TestDoubleConsonantsAndAdapters(unittest.TestCase):
    def test_double_consonant_disambiguation(self) -> None:
        tt = get_candidates("tt")
        self.assertIn("ట్ట", tt)
        self.assertIn("త్త", tt)
        self.assertEqual(tt[-1], "tt")

        tta = get_candidates("tta")
        self.assertIn("త్త", tta)
        self.assertIn("ట్ట", tta)
        self.assertEqual(tta[-1], "tta")

        ch = get_candidates("ch")
        self.assertIn("చ", ch)
        self.assertEqual(ch[-1], "ch")

        chh = get_candidates("chh")
        self.assertIn("ఛ", chh)
        self.assertEqual(chh[-1], "chh")

    def test_optional_indic_transliteration_flag(self) -> None:
        self.assertIsInstance(is_indic_transliteration_available(), bool)
        self.assertEqual(__version__, "2.0.0")


class TestVoiceTypingModule(unittest.TestCase):
    def test_models_registry_and_urls(self) -> None:
        self.assertIn(DEFAULT_MODEL_KEY, WHISPER_MODELS)
        for key in ("base", "small-q5_1", "medium-q5_0"):
            info = WHISPER_MODELS[key]
            self.assertTrue(info.url.startswith("https://huggingface.co/ggerganov/whisper.cpp/"))
            self.assertTrue(info.filename.endswith(".bin"))

    def test_build_whisper_command_locked_to_telugu(self) -> None:
        cmd = build_whisper_command(
            Path("/usr/bin/whisper-cli"),
            Path("/tmp/ggml-small-q5_1.bin"),
            Path("/tmp/audio.wav"),
            threads=4,
        )
        self.assertIn("-l", cmd)
        idx = cmd.index("-l")
        self.assertEqual(cmd[idx + 1], "te")
        self.assertIn("-nt", cmd)
        self.assertIn("--no-prints", cmd)
        self.assertEqual(cmd[cmd.index("-t") + 1], "4")

    def test_clean_transcript(self) -> None:
        raw = "\n".join(
            [
                "whisper_init_from_file: loading model",
                "[BLANK_AUDIO]",
                "[00:00:00.000 --> 00:00:02.000] నమస్కారం తెలుగు",
                "(music)",
                "మీరు ఎలా ఉన్నారు",
            ]
        )
        self.assertEqual(clean_transcript(raw), "నమస్కారం తెలుగు మీరు ఎలా ఉన్నారు")

    def test_controller_initial_state(self) -> None:
        ctrl = VoiceTypingController()
        self.assertEqual(ctrl.state, VoiceState.IDLE)
        ctrl.cancel()
        self.assertEqual(ctrl.state, VoiceState.IDLE)


class TestPlatformIntegrations(unittest.TestCase):
    def test_windows_photoshop_detection_and_tray_symbols(self) -> None:
        src = (ROOT / "windows" / "telugu_keyboard_win.py").read_text(encoding="utf-8")
        tree = ast.parse(src)

        # Verify pure Photoshop detection helpers even on headless Linux without python3-tk
        ns: dict = {"Path": Path}
        wanted = {"PHOTOSHOP_LIKE_EXES", "PHOTOSHOP_TITLE_HINTS", "is_creative_app_name"}
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name in wanted:
                exec(compile(ast.Module([node], type_ignores=[]), "<win>", "exec"), ns)
            elif isinstance(node, ast.Assign):
                if any(isinstance(t, ast.Name) and t.id in wanted for t in node.targets):
                    exec(compile(ast.Module([node], type_ignores=[]), "<win>", "exec"), ns)

        is_creative = ns["is_creative_app_name"]
        self.assertTrue(is_creative("Photoshop.exe", ""))
        self.assertTrue(is_creative("C:\\Program Files\\Adobe\\Illustrator.exe"))
        self.assertTrue(is_creative("gimp-2.10.exe"))
        self.assertTrue(is_creative("app.exe", "Poster.psd - Adobe Photoshop 2025"))
        self.assertFalse(is_creative("notepad.exe", "Untitled - Notepad"))
        self.assertFalse(is_creative("chrome.exe", "Google - Chrome"))

        for token in (
            "class OutputMode",
            "class Win32TrayIcon",
            "class ClipboardPasteWorker",
            "Shell_NotifyIconW",
            "CF_UNICODETEXT",
            "def is_startup_enabled",
            "def set_startup_enabled",
            "VK_F9",
        ):
            self.assertIn(token, src)

    def test_linux_ibus_engine_syntax_and_features(self) -> None:
        src = (ROOT / "linux" / "ibus-telugu-dual" / "engine.py").read_text(encoding="utf-8")
        ast.parse(src)
        for token in (
            "/usr/share/ibus-telugukey",
            "IBus.KEY_space",
            "IBus.KEY_F9",
            "voice.toggle",
            "GtkVoiceOverlay",
            "do_focus_out",
            "do_disable",
        ):
            self.assertIn(token, src)

    def test_installer_and_ci_workflow(self) -> None:
        iss = (ROOT / "windows" / "installer.iss").read_text(encoding="utf-8")
        self.assertIn("TeluguKey-Setup-v{#MyAppVersion}", iss)
        self.assertIn('Name: "startup"', iss)
        self.assertNotIn("ggml-small", iss.split("[Files]")[1])

        wf = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn("softprops/action-gh-release@v2", wf)
        self.assertIn("TeluguKey-Setup-v*.exe", wf)
        self.assertIn("ISCC.exe", wf)
        self.assertIn("build_deb.sh", wf)


if __name__ == "__main__":
    unittest.main()
