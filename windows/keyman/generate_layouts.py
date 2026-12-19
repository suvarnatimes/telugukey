#!/usr/bin/env python3
"""
Generate Keyman (.kmn, .kps, welcome/readme HTML) and MSKLC (.klc) Windows Language Bar
keyboard layouts directly from core/telugu_engine.py so mappings never drift.
"""

from pathlib import Path
import shutil
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))

from core.telugu_engine import INSCRIPT_MAP  # noqa: E402


# Standard US QWERTY scan code + VK table for MSKLC .klc generation
QWERTY_KEYS = [
    ("02", "1", "1", "!"),
    ("03", "2", "2", "@"),
    ("04", "3", "3", "#"),
    ("05", "4", "4", "$"),
    ("06", "5", "5", "%"),
    ("07", "6", "6", "^"),
    ("08", "7", "7", "&"),
    ("09", "8", "8", "*"),
    ("0a", "9", "9", "("),
    ("0b", "0", "0", ")"),
    ("0c", "OEM_MINUS", "-", "_"),
    ("0d", "OEM_PLUS", "=", "+"),
    ("10", "Q", "q", "Q"),
    ("11", "W", "w", "W"),
    ("12", "E", "e", "E"),
    ("13", "R", "r", "R"),
    ("14", "T", "t", "T"),
    ("15", "Y", "y", "Y"),
    ("16", "U", "u", "U"),
    ("17", "I", "i", "I"),
    ("18", "O", "o", "O"),
    ("19", "P", "p", "P"),
    ("1a", "OEM_4", "[", "{"),
    ("1b", "OEM_6", "]", "}"),
    ("1e", "A", "a", "A"),
    ("1f", "S", "s", "S"),
    ("20", "D", "d", "D"),
    ("21", "F", "f", "F"),
    ("22", "G", "g", "G"),
    ("23", "H", "h", "H"),
    ("24", "J", "j", "J"),
    ("25", "K", "k", "K"),
    ("26", "L", "l", "L"),
    ("27", "OEM_1", ";", ":"),
    ("28", "OEM_7", "'", '"'),
    ("29", "OEM_3", "`", "~"),
    ("2b", "OEM_5", "\\", "|"),
    ("2c", "Z", "z", "Z"),
    ("2d", "X", "x", "X"),
    ("2e", "C", "c", "C"),
    ("2f", "V", "v", "V"),
    ("30", "B", "b", "B"),
    ("31", "N", "n", "N"),
    ("32", "M", "m", "M"),
    ("33", "OEM_COMMA", ",", "<"),
    ("34", "OEM_PERIOD", ".", ">"),
    ("35", "OEM_2", "/", "?"),
]


def _kmn_quote(s: str) -> str:
    """Format a string literal safely for Keyman .kmn."""
    if "'" in s and '"' not in s:
        return f'"{s}"'
    if '"' in s and "'" not in s:
        return f"'{s}'"
    if "'" in s and '"' in s:
        parts = [f"'{p}'" for p in s.split("'")]
        return " U+0027 ".join(parts)
    return f"'{s}'"


def _kmn_key_token(ch: str) -> str:
    if ch == "'":
        return '"' + "'" + '"'
    return f"'{ch}'"


def build_kmn() -> str:
    inscript_rules = []
    for k, v in INSCRIPT_MAP.items():
        inscript_rules.append(f"  + {_kmn_key_token(k)} > {_kmn_quote(v)}")

    return f"""c Telugu Dual Keyboard (Tanglish + Direct InScript + English Skip)
c Generated from core/telugu_engine.py — https://github.com/suvarnatimes/telugukey
store(&VERSION) '10.0'
store(&NAME) 'Telugu Dual Keyboard'
store(&COPYRIGHT) 'Copyright (c) 2026 suvarnatimes (MIT)'
store(&KEYBOARDVERSION) '0.0.1'
store(&TARGETS) 'windows'
store(&BITMAP) 'telugukey.ico'

c Active input mode: 'tanglish', 'inscript', or 'english'
store(mode) 'tanglish'
store(last_te_mode) 'tanglish'
store(escape_mode) '0'

c Telugu consonants (base codepoints)
store(te_con) 'కఖగఘఙచఛజఝఞటఠడఢణతథదధనపఫబభమయరఱలళవశషసహ'

c Vowels & matras following a bare consonant
store(te_post_vowel) 'అఆఇఈఉఊఋౠఎఏఐఒఓఔకఖగఘఙచఛజఝఞటఠడఢణతథదధనపఫబభమయరఱలళవశషసహాిీుూృౄెేైొోౌ'

c Single-key vowel -> matra mapping
store(vow1_key)   'AiIuUReEoO'
store(vow1_matra) 'ాిీుూృెేొో'

c Pre-consonantal 'n' -> sunna before stops
store(n_sunna_key) 'kKgGcCjJtTdD'
store(n_sunna_tel) 'కఖగఘచఛజఝతథదధ'

c Punctuation that auto-commits word-final 'm' -> sunna (ం)
store(punct_key) '.,!?;:/()-' '"' "'"

c Inline escape (\\word) pass-through characters
store(esc_pass) 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.'

begin Unicode > use(main)

group(main) using keys
  c Ctrl+Space cycles modes: Tanglish -> Direct InScript -> English Skip
  if(mode = 'tanglish') + [CTRL K_SPACE] > set(mode = 'inscript') set(last_te_mode = 'inscript') set(escape_mode = '0')
  if(mode = 'inscript') + [CTRL K_SPACE] > set(mode = 'english') set(escape_mode = '0')
  if(mode = 'english')  + [CTRL K_SPACE] > set(mode = 'tanglish') set(last_te_mode = 'tanglish') set(escape_mode = '0')

  c CapsLock tap toggles English Skip; Shift+CapsLock preserves system CapsLock
  if(mode = 'english') if(last_te_mode = 'tanglish') + [K_CAPS] > set(mode = 'tanglish') set(escape_mode = '0')
  if(mode = 'english') if(last_te_mode = 'inscript') + [K_CAPS] > set(mode = 'inscript') set(escape_mode = '0')
  if(mode != 'english') + [K_CAPS] > set(mode = 'english') set(escape_mode = '0')

  c Inline English escape (\\word) active
  if(escape_mode = '1') dk(esc_start) + '\\' > '\\' set(escape_mode = '0')
  if(escape_mode = '1') dk(esc_start) + any(esc_pass) > index(esc_pass, 3)
  if(escape_mode = '1') + any(esc_pass) > index(esc_pass, 2)
  if(escape_mode = '1') + [K_SPACE] > ' ' set(escape_mode = '0')
  if(escape_mode = '1') + [K_ENTER] > set(escape_mode = '0')
  if(escape_mode = '1') + [K_TAB] > set(escape_mode = '0')
  if(escape_mode = '1') + any(punct_key) > index(punct_key, 2) set(escape_mode = '0')

  c Dispatch to active mode
  nomatch > use(dispatch)

group(dispatch)
  if(mode = 'english')  > use(english_pass)
  if(mode = 'inscript') > use(inscript)
  if(mode = 'tanglish') > use(tanglish)

group(english_pass) using keys
  c Pass keys unmodified in English Skip mode

group(inscript) using keys
{chr(10).join(inscript_rules)}

group(tanglish) using keys
  c Inline escape (\\word)
  + '\\' > dk(esc_start) set(escape_mode = '1')

  c Special modifiers (M = Anusvara, H = Visarga, @ = Chandrabindu)
  + 'M' > 'ం'
  + 'H' > 'ః'
  + '@' > 'ఁ'

  c Natural sunna (ం): pre-consonantal m/n and word-final m
  any(te_post_vowel) 'మ్' + 'b' > index(te_post_vowel, 1) 'ంబ్'
  any(te_post_vowel) 'మ్' + 'B' > index(te_post_vowel, 1) 'ంభ్'
  any(te_post_vowel) 'మ్' + 'p' > index(te_post_vowel, 1) 'ంప్'
  any(te_post_vowel) 'మ్' + 'P' > index(te_post_vowel, 1) 'ంఫ్'
  any(te_post_vowel) 'మ్' + 'f' > index(te_post_vowel, 1) 'ంఫ్'
  any(te_post_vowel) 'మ్' + any(n_sunna_key) > index(te_post_vowel, 1) 'ం' index(n_sunna_tel, 4) '్'
  any(te_post_vowel) 'మ్' + 's' > index(te_post_vowel, 1) 'ంస్'
  any(te_post_vowel) 'మ్' + 'S' > index(te_post_vowel, 1) 'ంశ్'
  any(te_post_vowel) 'మ్' + 'h' > index(te_post_vowel, 1) 'ంహ్'
  any(te_post_vowel) 'మ్' + [K_SPACE] > index(te_post_vowel, 1) 'ం '
  any(te_post_vowel) 'మ్' + any(punct_key) > index(te_post_vowel, 1) 'ం' index(punct_key, 4)
  any(te_post_vowel) 'న్' + any(n_sunna_key) > index(te_post_vowel, 1) 'ం' index(n_sunna_tel, 4) '్'

  c Multi-character consonant upgrades & conjuncts
  'క్' + 'h' > 'ఖ్'
  'గ్' + 'h' > 'ఘ్'
  'చ్' dk(c_raw) + 'h' > 'చ్'
  'చ్' + 'h' > 'ఛ్'
  'జ్' + 'h' > 'ఝ్'
  'ట్' + 'h' > 'ఠ్'
  'డ్' + 'h' > 'ఢ్'
  'త్' + 'h' > 'థ్'
  'ద్' + 'h' > 'ధ్'
  'ప్' + 'h' > 'ఫ్'
  'బ్' + 'h' > 'భ్'
  'ర్' + 'r' > 'ఱ్'
  'స్' + 'h' > 'శ్'
  'శ్' + 'h' > 'ష్'
  'క్' + 's' > 'క్స్'
  'క్స్' + 'h' > 'క్ష్'
  'త్' + 'r' > 'త్ర్'
  'జ్' + 'n' > 'జ్న్'
  'జ్న్' + 'y' > 'జ్ఞ్'
  'గ్' + 'y' > 'జ్ఞ్'
  'న్' + 'j' > 'ఞ్'
  '~' + 'n' > 'ఙ్'

  c Vowel / matra application on bare 'c' (strip c_raw deadkey first)
  'చ్' dk(c_raw) + 'a' > 'చ'
  'చ్' dk(c_raw) + any(vow1_key) > 'చ' index(vow1_matra, 4)

  c Inherent 'a' and single-key matras on any consonant + virama
  any(te_con) '్' + 'a' > index(te_con, 1)
  any(te_con) '్' + any(vow1_key) > index(te_con, 1) index(vow1_matra, 3)

  c Long vowel / diphthong chaining after a consonant
  any(te_con) + 'a' > index(te_con, 1) 'ా'
  any(te_con) + 'e' > index(te_con, 1) 'ే'
  any(te_con) + 'i' > index(te_con, 1) 'ై'
  any(te_con) + 'u' > index(te_con, 1) 'ౌ'
  any(te_con) 'ి' + 'i' > index(te_con, 1) 'ీ'
  any(te_con) 'ె' + 'e' > index(te_con, 1) 'ీ'
  any(te_con) 'ె' + 'a' > index(te_con, 1) 'ే'
  any(te_con) 'ె' + 'i' > index(te_con, 1) 'ై'
  any(te_con) 'ు' + 'u' > index(te_con, 1) 'ూ'
  any(te_con) 'ొ' + 'o' > index(te_con, 1) 'ూ'
  any(te_con) 'ొ' + 'e' > index(te_con, 1) 'ో'
  any(te_con) 'ొ' + 'a' > index(te_con, 1) 'ో'
  any(te_con) 'ొ' + 'u' > index(te_con, 1) 'ౌ'
  any(te_con) 'ృ' + 'u' > index(te_con, 1) 'ృ'
  any(te_con) 'ృ' + 'U' > index(te_con, 1) 'ౄ'

  c Base consonants (emit with virama so conjuncts form automatically)
  + 'k' > 'క్'
  + 'K' > 'ఖ్'
  + 'q' > 'క్'
  + 'g' > 'గ్'
  + 'G' > 'ఘ్'
  + 'c' > 'చ్' dk(c_raw)
  + 'C' > 'ఛ్'
  + 'j' > 'జ్'
  + 'J' > 'ఝ్'
  + 'z' > 'జ్'
  + 'T' > 'ట్'
  + 'D' > 'డ్'
  + 'N' > 'ణ్'
  + 't' > 'త్'
  + 'd' > 'ద్'
  + 'n' > 'న్'
  + 'p' > 'ప్'
  + 'P' > 'ఫ్'
  + 'f' > 'ఫ్'
  + 'b' > 'బ్'
  + 'B' > 'భ్'
  + 'm' > 'మ్'
  + 'y' > 'య్'
  + 'r' > 'ర్'
  + 'l' > 'ల్'
  + 'L' > 'ళ్'
  + 'v' > 'వ్'
  + 'w' > 'వ్'
  + 's' > 'స్'
  + 'S' > 'శ్'
  + 'h' > 'హ్'
  + 'x' > 'క్ష్'

  c Standalone vowel chaining
  'అ' + 'a' > 'ఆ'
  'ఇ' + 'i' > 'ఈ'
  'ఎ' + 'e' > 'ఈ'
  'ఉ' + 'u' > 'ఊ'
  'ఒ' + 'o' > 'ఊ'
  'ఋ' + 'u' > 'ఋ'
  'ఋ' + 'U' > 'ౠ'
  'అ' + 'e' > 'ఏ'
  'ఎ' + 'a' > 'ఏ'
  'అ' + 'i' > 'ఐ'
  'ఎ' + 'i' > 'ఐ'
  'ఒ' + 'e' > 'ఓ'
  'ఒ' + 'a' > 'ఓ'
  'అ' + 'u' > 'ఔ'
  'ఒ' + 'u' > 'ఔ'

  c Standalone vowels
  + 'a' > 'అ'
  + 'A' > 'ఆ'
  + 'i' > 'ఇ'
  + 'I' > 'ఈ'
  + 'u' > 'ఉ'
  + 'U' > 'ఊ'
  + 'R' > 'ఋ'
  + 'e' > 'ఎ'
  + 'E' > 'ఏ'
  + 'o' > 'ఒ'
  + 'O' > 'ఓ'
"""


def build_kps() -> str:
    return r"""<?xml version="1.0" encoding="utf-8"?>
<Package>
  <System>
    <KeymanDeveloperVersion>18.0.0.0</KeymanDeveloperVersion>
    <FileVersion>7.0</FileVersion>
  </System>
  <Options>
    <ExecuteProgram></ExecuteProgram>
    <ReadMeFile>readme.htm</ReadMeFile>
    <MSIFileName></MSIFileName>
    <MSIOptions></MSIOptions>
    <FollowKeyboardVersion/>
  </Options>
  <StartMenu>
    <Folder></Folder>
    <Items/>
  </StartMenu>
  <Info>
    <Name URL="">Telugu Dual Keyboard</Name>
    <Copyright URL="">Copyright (c) 2026 suvarnatimes (MIT)</Copyright>
    <Author URL="">suvarnatimes</Author>
    <Version URL="">0.0.1</Version>
    <WebSite URL="https://github.com/suvarnatimes/telugukey">https://github.com/suvarnatimes/telugukey</WebSite>
    <Description URL="">Native Windows Language Bar keyboard for Telugu Dual Keyboard: Tanglish Phonetic, Direct InScript, and English Skip (Ctrl+Space / CapsLock / \\word).</Description>
  </Info>
  <Files>
    <File>
      <Name>..\build\telugukey.kmx</Name>
      <Description></Description>
      <CopyLocation>0</CopyLocation>
      <FileType>.kmx</FileType>
    </File>
    <File>
      <Name>welcome.htm</Name>
      <Description>File welcome.htm</Description>
      <CopyLocation>0</CopyLocation>
      <FileType>.htm</FileType>
    </File>
    <File>
      <Name>readme.htm</Name>
      <Description>File readme.htm</Description>
      <CopyLocation>0</CopyLocation>
      <FileType>.htm</FileType>
    </File>
  </Files>
  <Keyboards>
    <Keyboard>
      <Name>Telugu Dual Keyboard</Name>
      <ID>telugukey</ID>
      <Version>0.0.1</Version>
      <Languages>
        <Language ID="te">Telugu</Language>
      </Languages>
    </Keyboard>
  </Keyboards>
  <Strings/>
</Package>
"""


def build_welcome_htm() -> str:
    return r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Telugu Dual Keyboard (telugukey)</title>
  <style>
    body { font-family: "Segoe UI", sans-serif; margin: 24px; color: #0f172a; line-height: 1.5; }
    h1 { color: #1d4ed8; }
    code { background: #e2e8f0; padding: 2px 6px; border-radius: 4px; }
    table { border-collapse: collapse; margin-top: 12px; }
    th, td { border: 1px solid #cbd5e1; padding: 6px 12px; text-align: left; }
    th { background: #f1f5f9; }
  </style>
</head>
<body>
  <h1>Telugu Dual Keyboard (telugukey)</h1>
  <p>Native Windows Language Bar keyboard supporting <strong>Tanglish (Phonetic)</strong>, <strong>Direct InScript</strong>, and <strong>English Skip</strong>.</p>
  <table>
    <tr><th>Shortcut</th><th>Action</th></tr>
    <tr><td><code>Win + Space</code></td><td>Switch Windows Language Bar between English and Telugu Dual Keyboard</td></tr>
    <tr><td><code>Ctrl + Space</code></td><td>Cycle mode: Tanglish &rarr; Direct InScript &rarr; English Skip</td></tr>
    <tr><td><code>CapsLock</code></td><td>Toggle English Skip (<code>Shift + CapsLock</code> for uppercase)</td></tr>
    <tr><td><code>\\word</code></td><td>Inline English escape while staying in Telugu mode</td></tr>
  </table>
</body>
</html>
"""


def build_klc() -> str:
    """Build a valid Microsoft Keyboard Layout Creator (.klc) file for Direct Telugu InScript."""
    layout_lines = []
    ligature_lines = []

    for sc, vk, base_ch, shift_ch in QWERTY_KEYS:
        te_base = INSCRIPT_MAP.get(base_ch)
        te_shift = INSCRIPT_MAP.get(shift_ch)

        def fmt_cell(val: str | None, fallback_ascii: str) -> str:
            if val is None:
                return f"{ord(fallback_ascii):04x}" if fallback_ascii.isascii() else "-1"
            if len(val) == 1:
                return f"{ord(val):04x}"
            return "%%"  # Multi-codepoint ligature defined in LIGATURE table

        c0 = fmt_cell(te_base, base_ch)
        c1 = fmt_cell(te_shift, shift_ch)
        desc = f"{base_ch}->{te_base or base_ch} / {shift_ch}->{te_shift or shift_ch}"
        layout_lines.append(f"{sc}\t{vk:<12}\t0\t{c0}\t{c1}\t-1\t\t// {desc}")

        if te_base and len(te_base) > 1:
            pts = "\t".join(f"{ord(c):04x}" for c in te_base)
            ligature_lines.append(f"{vk}\t\t0\t{pts}\t\t// {te_base}")
        if te_shift and len(te_shift) > 1:
            pts = "\t".join(f"{ord(c):04x}" for c in te_shift)
            ligature_lines.append(f"{vk}\t\t1\t{pts}\t\t// {te_shift}")

    klc = [
        'KBD\tTeluguIn\t"Telugu Dual InScript (telugukey)"',
        "",
        'COPYRIGHT\t"(c) 2026 suvarnatimes (MIT)"',
        "",
        'COMPANY\t"suvarnatimes"',
        "",
        'LOCALENAME\t"te-IN"',
        "",
        'LOCALEID\t"0000044a"',
        "",
        "VERSION\t1.0",
        "",
        "SHIFTSTATE",
        "",
        "0\t//Column 4 (Base)",
        "1\t//Column 5 (Shift)",
        "2\t//Column 6 (Ctrl)",
        "",
        "LAYOUT\t\t;an extra '@' at the end is a dead key",
        "",
        "//SC\tVK_\t\tCap\t0\t1\t2",
        "//--\t----\t\t----\t----\t----\t----",
        *layout_lines,
        "39\tSPACE\t\t0\t0020\t0020\t-1\t\t// SPACE",
        "",
        "LIGATURE",
        "",
        "//VK_\tMod#\tNo0\tNo1\tNo2",
        "//----\t----\t----\t----\t----",
        *ligature_lines,
        "",
        "KEYNAME",
        "01\tEsc",
        "0e\tBackspace",
        "0f\tTab",
        "1c\tEnter",
        "1d\tCtrl",
        "2a\tShift",
        "36\tRight Shift",
        "37\tNum *",
        "38\tAlt",
        "39\tSpace",
        "3a\tCaps Lock",
        "",
        "DESCRIPTIONS",
        "0409\tTelugu Dual InScript (telugukey)",
        "",
        "LANGUAGENAMES",
        "0409\tTelugu (India)",
        "",
        "ENDKBD",
        "",
    ]
    return "\r\n".join(klc)


def main() -> None:
    km_src = ROOT_DIR / "windows" / "keyman" / "source"
    km_src.mkdir(parents=True, exist_ok=True)
    msklc_dir = ROOT_DIR / "windows" / "msklc"
    msklc_dir.mkdir(parents=True, exist_ok=True)

    (km_src / "telugukey.kmn").write_text(build_kmn(), encoding="utf-8")
    (km_src / "telugukey.kps").write_text(build_kps(), encoding="utf-8")
    (km_src / "welcome.htm").write_text(build_welcome_htm(), encoding="utf-8")
    (km_src / "readme.htm").write_text(build_welcome_htm(), encoding="utf-8")

    ico_src = ROOT_DIR / "assets" / "icons" / "app.ico"
    if ico_src.exists():
        shutil.copy2(ico_src, km_src / "telugukey.ico")

    # MSKLC .klc MUST be UTF-16 LE with BOM
    (msklc_dir / "telugu_inscript.klc").write_bytes(b"\xff\xfe" + build_klc().encode("utf-16-le"))
    print("Generated Keyman source in", km_src)
    print("Generated MSKLC .klc in", msklc_dir / "telugu_inscript.klc")


if __name__ == "__main__":
    main()
