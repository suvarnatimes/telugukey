<p align="center">
  <img src="assets/icons/logo.png" alt="Telugu Dual Keyboard Logo" width="140" />
</p>

<h1 align="center">Telugu Dual Keyboard (<code>telugukey</code>)</h1>

<p align="center">
  A lightweight, offline, cross-platform Telugu Unicode keyboard for <strong>Windows</strong> and <strong>Linux</strong> featuring <strong>Tanglish (Phonetic)</strong> with a <strong>Google Input Tools–style Live Pre-edit &amp; Candidate Window</strong>, <strong>Direct InScript</strong>, and instant <strong>English Skip</strong>.
</p>

<p align="center">
  <a href="https://github.com/suvarnatimes/telugukey/releases/latest"><strong>Download Latest Release (v2.0.0)</strong></a> ·
  <a href="docs/tanglish-guide.md">Tanglish Guide</a> ·
  <a href="docs/inscript-keymap.md">InScript Keymap</a> ·
  <a href="docs/troubleshooting.md">Troubleshooting</a>
</p>

---

## Highlights (v2.0.0)
- **Adobe Photoshop / Legacy App Clipboard Fallback (`Ctrl+Alt+P`)**: Auto-detects Photoshop, Illustrator, After Effects, InDesign, Premiere, GIMP, and CorelDRAW. Composes Tanglish cleanly in the floating popup and pastes complete shaped Telugu Unicode words via `CF_UNICODETEXT` backup → `Ctrl+V` → restore clipboard, eliminating dropped *vattulu* and *guninthalu* (enable *World-Ready Layout* in Photoshop).
- **Offline Telugu Voice Typing (`F9` / `Ctrl+Alt+V`)**: Privacy-first local `whisper.cpp` integration locked to Telugu (`-l te`) with on-demand quantized model download (`ggml-small-q5_1.bin` default — never bundled inside the installer) and a minimal floating `"Listening..."` overlay.
- **O(L) Trie Candidate Engine**: Ranked `PrefixTrie` prefix suggestions across our curated Tanglish dictionary and 64,500+ word offline Telugu corpus, double-consonant disambiguation (`tt` → `త్త` / `ట్ట`, `ch` → `చ`, `chh` → `ఛ`), optional `indic-transliteration` (ITRANS/HK) adapter, and raw English always last.
- **Windows System Tray & Startup**: Native Win32 notification area icon (`Shell_NotifyIconW`) with mode toggles, Photoshop output selector, Voice Typing trigger, and optional **Start with Windows** toggle.
- **Real-World Social Tanglish + 64,500+ Word Lexicon**: Supports natural Reddit/X/WhatsApp spellings (`thodu` -> `తోడు`, `dhoni` -> `ధోని`, `natho` -> `నాతో`, `edho`/`edo` -> `ఏదో`, `ledhu` -> `లేదు`, `midhunam` -> `మిధునం`, `ambaram` -> `అంబరం`, `sambaram` -> `సంబరం`) plus a 64,500+ word offline dictionary spanning pure Telugu (*Achha Telugu*), Sanskrit-mixed poetic vocabulary (`పయోధి`, `కనుదోయి`, `వెన్నెల`), everyday speech, and AP/Telangana places in [`core/telugu_words.json`](core/telugu_words.json) & [`core/telugu_lexicon.txt`](core/telugu_lexicon.txt).
- **No Shift Memorization Needed**: Ambiguous consonants (`s` -> `స`/`శ`/`ష`, `t` -> `త`/`ట`/`థ`/`ఠ`, `d` -> `ద`/`డ`/`ధ`/`ఢ`, `n` -> `న`/`ణ`, `l` -> `ల`/`ళ`), vowel lengths, trailing nasals (`andam` -> `అందం`), and common Telugu words are automatically suggested.
- **Seamless Punctuation (`?`, `/`, `"`, `'`)**: Typing punctuation with `Shift` right after a Telugu word (`అమ్మ?`, `అమ్మ/`, `అమ్మ"`) commits atomically with zero extra space.
- **Raw English Always Last**: Your exact typed English word is always placed as the **final candidate** so you can pick it with a number key, arrow keys, or mouse click anytime.

---

## Features

- **Dual Telugu Modes + Instant Skip**
  - **Tanglish (`తె`)**: Romanized phonetic typing with live pre-edit, smart suggestions, automatic Virama (`్`) conjuncts (ottulu), and Gunintalu (`namaskaaraM` -> `నమస్కారం`, `aaMdhra` -> `ఆంధ్ర`, `kRShNa` -> `కృష్ణ`).
  - **Direct InScript (`అ`)**: Standard 1-to-1 BIS Telugu InScript QWERTY layout.
  - **English Skip (`EN`)**: Instant pass-through to English without closing the app.
- **Candidate Selection Controls**
  - **`Up` / `Down` / `Left` / `Right`**: Highlight a Telugu alternative or the final English word.
  - **`1`–`9` or Mouse Click**: Select and commit any candidate immediately.
  - **`Space` / `Enter`**: Commit the currently highlighted candidate (default `#1`).
  - **`Esc`**: Cancel/clear the current pre-edit buffer and hide the popup.
- **Mode Switching & Inline Escape**
  - **`Ctrl + Space`**: Cycle modes (`Tanglish` -> `Direct InScript` -> `English Skip`).
  - **`CapsLock`**: Instant toggle between your active Telugu mode and English Skip (`Shift + CapsLock` keeps normal uppercase).
  - **`\word`**: Inline English escape while staying in Telugu mode (e.g., `\laptop telugu` -> `laptop తెలుగు`).
- **Zero Bloat, 100% Offline**
  - Powered by a single shared Python Telugu Unicode engine ([`core/telugu_engine.py`](core/telugu_engine.py)) + bundled offline lexicon ([`core/telugu_words.json`](core/telugu_words.json)).
- **Native OS Integration (Windows Language Bar & Linux IBus)**
  - **Windows:** Installs a native **Windows Text Services Framework (TSF) IME** (`TeluguKeyTSF64.dll` / `TeluguKeyTSF32.dll`, **zero Keyman required**) that appears directly inside the Windows Language Bar (`Win + Space`) and **Settings → Time & Language → Typing** under Telugu (`te-IN`). Includes live dotted pre-edit composition, floating Candidate Window with 65k+ Telugu words, and `Ctrl+Space` / `CapsLock` mode switching. An optional standalone `TeluguDualKeyboard.exe` Floating HUD is also included and automatically steps aside when the native Language Bar layout is active.
  - **Linux:** Native IBus input method (`Ctrl+Space` / `CapsLock` + X11/Wayland candidate lookup) plus Standalone Pad.

---

## Downloads

Grab the ready-to-install packages from the [**GitHub Releases**](https://github.com/suvarnatimes/telugukey/releases/latest) page:

| Platform | Package | Notes |
| :--- | :--- | :--- |
| **Windows 10 / 11 (Installer)** | `TeluguKey-Setup-v2.0.0.exe` | **System Tray + Photoshop Paste + Voice (`F9`)** + native **Windows Language Bar TSF IME** (`Win+Space`) |
| **Windows 10 / 11 (Portable)** | `TeluguDualKeyboard.exe` | Standalone executable, no installation required |
| **Ubuntu / Debian / Mint** | `telugu-dual-keyboard_2.0.0_all.deb` | Installs both native **IBus Engine** and **Standalone Desktop Pad** |
| **Fedora / Arch / Other Linux** | `TeluguDualKeyboard-Linux.tar.gz` | Universal archive with install & uninstall scripts |

---

## Installation & Upgrading

### Windows (10 / 11)
- **Installer (Recommended — Native Language Bar):** Download and run **`TeluguKey-Setup-v2.0.0.exe`** from [Releases](https://github.com/suvarnatimes/telugukey/releases/latest).
  - Setup installs TeluguKey (System Tray, Photoshop Clipboard Fallback `Ctrl+Alt+P`, Voice Typing `F9`) and registers our native Windows Text Services Framework (TSF) IME (`TeluguKeyTSF64.dll` / `TeluguKeyTSF32.dll`) directly into **Windows Settings** and the **Taskbar Language Bar (`ENG` / `తె`)** — **no Keyman installation required**.
  - Press **`Win + Space`** to switch between English and **Telugu Dual Keyboard**, then use **`Ctrl + Space`** to cycle **Tanglish → Direct InScript → English Skip** or **`CapsLock`** to toggle skip.
- **Portable (No Install / No Admin):** Download **`TeluguDualKeyboard.exe`** and double-click to launch the floating HUD (`తె` / `అ` / `EN`) and Candidate Window.
- **From Source (Python 3.10+):**
  ```bat
  windows\install_windows.bat
  ```

### Linux (Ubuntu, Debian, Linux Mint)
1. Download **`telugu-dual-keyboard_2.0.0_all.deb`** from [Releases](https://github.com/suvarnatimes/telugukey/releases/latest).
2. Install or upgrade cleanly:
   ```bash
   sudo apt install ./telugu-dual-keyboard_2.0.0_all.deb
   ```
3. Enable the system-wide IBus input source (first-time setup):
   - Open **Settings -> Keyboard -> Input Sources -> Add (`+`)** -> search **Telugu** -> select **Telugu Dual (Tanglish + Direct)**.
   - Or launch the standalone desktop pad anytime from your app menu (**Telugu Dual Keyboard**) or run `telugu-dual-keyboard`.

### Linux (Fedora, Arch, or Universal Archive)
1. Download and extract **`TeluguDualKeyboard-Linux.tar.gz`**:
   ```bash
   tar -xzf TeluguDualKeyboard-Linux.tar.gz
   cd telugu-dual-keyboard-linux
   ```
2. Install or upgrade both the standalone pad and the system-wide IBus engine (or pass `--app` for user-only without `sudo`):
   ```bash
   ./linux/install.sh --all
   ```

---

## Repository Structure

```text
telugukey/
├── .github/workflows/release.yml   # Automated Windows + Linux builds & GitHub Release publishing
├── assets/icons/                   # Nano Banana logo & multi-size .png / .ico files
├── core/                           # Shared Telugu Unicode, candidate engine & offline lexicon
├── windows/                        # Windows app, Keyman (.kmn/.kps), MSKLC (.klc), PyInstaller, Inno Setup
├── linux/                          # Linux IBus engine, standalone pad, .deb & .tar.gz builders
├── docs/                           # Tanglish guide, Direct InScript keymap table, troubleshooting
├── tests/                          # Unit tests
├── LICENSE                         # MIT License
└── README.md                       # Overview, downloads, install & usage guide
```

---

## Development & Building from Source

Run unit tests:
```bash
python3 -m unittest discover -s tests -v
```

Build Linux `.deb` and `.tar.gz` locally:
```bash
./linux/build_deb.sh
./linux/build_tarball.sh
```

Build Windows `.exe`, Keyman `.kmp`, and `-Setup.exe` locally (on Windows with Python 3.10+, Node.js for `@keymanapp/kmc`, & Inno Setup 6):
```bat
windows\build_windows_exe.bat
```

Install the native Windows Language Bar layout manually via Keyman for Windows:
```bat
windows\install_language_bar.bat
```

## License

MIT License — see [LICENSE](LICENSE).
