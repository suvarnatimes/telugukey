# Troubleshooting Guide

## Windows (10 / 11)

### Typing doesn't convert inside an Administrator window (e.g., Admin PowerShell / Task Manager)
Windows UIPI (User Interface Privilege Isolation) prevents non-elevated `WH_KEYBOARD_LL` hooks from injecting keystrokes into elevated (Administrator) windows. Right-click `TeluguDualKeyboard.exe` and choose **Run as administrator** if you need to type Telugu inside elevated apps.

### Windows SmartScreen "Windows protected your PC"
Unsigned open-source executables may trigger SmartScreen on first launch. Click **More info** -> **Run anyway**, or build locally from source using `windows\build_windows_exe.bat`.

### Uppercase / CapsLock behavior
- Tap **`CapsLock`** alone to quickly toggle between your active Telugu mode and **English Skip**.
- Press **`Shift + CapsLock`** to toggle standard system CapsLock uppercase.

### Windows Language Bar integration (`telugukey.kmp` / `telugu_inscript.klc`)
- During installation, `TeluguDualKeyboard-Setup.exe` copies `telugukey.kmp`, `telugukey.kmx`, `telugu_inscript.klc`, and `install_language_bar.bat` into `{app}\language-bar\`, and automatically registers `telugukey.kmp` if Keyman for Windows (`kmshell.exe`) is present.
- If you install [Keyman for Windows](https://keyman.com/windows/) later, run **Windows Language Bar Setup** from the Start Menu (or `windows\install_language_bar.bat`) to add **Telugu Dual Keyboard** to `Win+Space` / the taskbar Language Bar.
- When a native Windows Telugu (`te-IN`) layout is selected in the Language Bar, `TeluguDualKeyboard.exe` shows `Language Bar (TE)` in its HUD and yields keystroke interception automatically to avoid double-conversion.

---

## Linux (Ubuntu, Debian, Fedora, Arch — X11 & Wayland)

### IBus engine does not appear in GNOME / Settings -> Keyboard -> Input Sources
1. Make sure IBus is running and restart it:
   ```bash
   ibus restart
   ```
2. Log out and log back in (or reboot) once after installing so GNOME/KDE refreshes its IBus component cache.
3. Verify the engine is registered:
   ```bash
   ibus list-engine | grep -i telugu
   ```
   You should see `telugu-dual - Telugu Dual (Tanglish + Direct)`.
4. In GNOME Settings -> **Keyboard** -> **Input Sources** -> **+** -> search **Telugu** (or **Other**) and select **Telugu Dual (Tanglish + Direct)**.

### Fedora / Arch missing dependencies
Ensure Python GI, GTK 3, and IBus introspection packages are installed:
- **Ubuntu / Debian / Linux Mint:**
  ```bash
  sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-ibus-1.0 ibus
  ```
- **Fedora:**
  ```bash
  sudo dnf install python3-gobject gtk3 ibus
  ```
- **Arch Linux:**
  ```bash
  sudo pacman -S python-gobject gtk3 ibus
  ```

### Need to type Telugu right away without configuring IBus?
Run the standalone desktop pad from your application menu (**Telugu Dual Keyboard**) or terminal:
```bash
telugu-dual-keyboard
```
Type in Tanglish or Direct InScript, then click **Copy All** to paste into any app.
