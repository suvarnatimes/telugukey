<p align="center">
  <img src="assets/icons/logo.png" alt="Telugu Dual Keyboard Logo" width="140" />
</p>

<h1 align="center">Telugu Dual Keyboard (<code>telugukey</code>)</h1>

<p align="center">
  A lightweight, offline, cross-platform Telugu Unicode keyboard for <strong>Windows</strong> and <strong>Linux</strong> featuring <strong>Tanglish (Phonetic)</strong>, <strong>Direct InScript</strong>, and instant <strong>English Skip</strong>.
</p>

<p align="center">
  <a href="https://github.com/suvarnatimes/telugukey/releases/latest"><strong>Download Latest Release</strong></a> ·
  <a href="docs/tanglish-guide.md">Tanglish Guide</a> ·
  <a href="docs/inscript-keymap.md">InScript Keymap</a> ·
  <a href="docs/troubleshooting.md">Troubleshooting</a>
</p>

---

## Features

- **Dual Telugu Modes + Instant Skip**
  - **Tanglish (`తె`)**: Intuitive Romanized phonetic typing with automatic Virama (`్`) conjuncts (ottulu) and Gunintalu (`namaskaaraM` -> `నమస్కారం`, `aaMdhra` -> `ఆంధ్ర`, `kRShNa` -> `కృష్ణ`).
  - **Direct InScript (`అ`)**: Standard 1-to-1 BIS Telugu InScript QWERTY layout.
  - **English Skip (`EN`)**: Instant pass-through to English without closing the app.
- **Fast Switching & Inline Escape**
  - **`Ctrl + Space`**: Cycle modes (`Tanglish` -> `Direct InScript` -> `English Skip`).
  - **`CapsLock`**: Instant toggle between your active Telugu mode and English Skip (`Shift + CapsLock` keeps normal uppercase).
  - **`\word`**: Inline English escape while staying in Telugu mode (e.g., `\laptop telugu` -> `laptop తెలుగు`).
- **Zero Bloat, 100% Offline**
  - Powered by a single shared Python Telugu Unicode engine ([`core/telugu_engine.py`](core/telugu_engine.py)) with no internet connection or cloud API required.

---

## Downloads

Grab the ready-to-install packages from the [**GitHub Releases**](https://github.com/suvarnatimes/telugukey/releases/latest) page:

| Platform | Package | Notes |
| :--- | :--- | :--- |
| **Windows 10 / 11 (Installer)** | `TeluguDualKeyboard-Setup.exe` | Start Menu & Desktop shortcuts, optional Run at Startup, clean uninstaller |
| **Windows 10 / 11 (Portable)** | `TeluguDualKeyboard.exe` | Standalone executable, no installation required |
| **Ubuntu / Debian / Mint** | `telugu-dual-keyboard_1.0.0_all.deb` | Installs both native **IBus Engine** and **Standalone Desktop Pad** |
| **Fedora / Arch / Other Linux** | `TeluguDualKeyboard-Linux.tar.gz` | Universal archive with install & uninstall scripts |

---

## Installation

### Windows (10 / 11)
- **Recommended:** Download and run **`TeluguDualKeyboard-Setup.exe`** from [Releases](https://github.com/suvarnatimes/telugukey/releases/latest).
- **Portable:** Download **`TeluguDualKeyboard.exe`** and double-click to launch the floating HUD (`తె` / `అ` / `EN`).
- **From Source (Python 3.10+):**
  ```bat
  windows\install_windows.bat
  ```

### Linux (Ubuntu, Debian, Linux Mint)
1. Download **`telugu-dual-keyboard_1.0.0_all.deb`** from [Releases](https://github.com/suvarnatimes/telugukey/releases/latest).
2. Install it:
   ```bash
   sudo apt install ./telugu-dual-keyboard_1.0.0_all.deb
   ```
3. Enable the system-wide IBus input source:
   - Open **Settings -> Keyboard -> Input Sources -> Add (`+`)** -> search **Telugu** -> select **Telugu Dual (Tanglish + Direct)**.
   - Or launch the standalone desktop pad anytime from your app menu (**Telugu Dual Keyboard**) or run `telugu-dual-keyboard`.

### Linux (Fedora, Arch, or Universal Archive)
1. Download and extract **`TeluguDualKeyboard-Linux.tar.gz`**:
   ```bash
   tar -xzf TeluguDualKeyboard-Linux.tar.gz
   cd telugu-dual-keyboard-linux
   ```
2. Install both the standalone pad and the system-wide IBus engine (or pass `--app` for user-only without `sudo`):
   ```bash
   ./linux/install.sh --all
   ```

---

## Repository Structure

```text
telugukey/
├── .github/workflows/release.yml   # Automated Windows + Linux builds & GitHub Release publishing
├── assets/icons/                   # Nano Banana logo & multi-size .png / .ico files
├── core/                           # Shared Telugu Unicode, Tanglish, InScript & Skip engine
├── windows/                        # Windows app, PyInstaller spec, Inno Setup installer, .bat helpers
├── linux/                          # Linux IBus engine, standalone app, .deb builder, install/uninstall scripts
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

Build Windows `.exe` and `-Setup.exe` locally (on Windows with Python 3.10+ & Inno Setup 6):
```bat
windows\build_windows_exe.bat
```

## License

MIT License — see [LICENSE](LICENSE).
