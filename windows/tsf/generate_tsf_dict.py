#!/usr/bin/env python3
"""
Generate UTF-8 TSV dictionary for the native Windows TSF IME (TeluguKeyTSF.dll)
from core/telugu_words.json and core/telugu_lexicon.txt.
"""

import json
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))

from core.telugu_engine import _fuzzy_tanglish_key  # noqa: E402


def main() -> None:
    core_dir = ROOT_DIR / "core"
    out_path = Path(__file__).resolve().parent / "telugu_tsf_dict.tsv"

    lines: list[str] = []

    words_path = core_dir / "telugu_words.json"
    if words_path.exists():
        data = json.loads(words_path.read_text(encoding="utf-8"))
        words = data.get("words", {})
        for k, v in words.items():
            lk = k.strip().lower()
            fk = _fuzzy_tanglish_key(k)
            val = v.strip()
            if lk and fk and val:
                lines.append(f"W\t{lk}\t{fk}\t{val}")

    lex_path = core_dir / "telugu_lexicon.txt"
    if lex_path.exists():
        for row in lex_path.read_text(encoding="utf-8").splitlines():
            if "\t" not in row:
                continue
            sk, w = row.split("\t", 1)
            sk = sk.strip()
            w = w.strip()
            if sk and w:
                lines.append(f"L\t{sk}\t{w}")

    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Generated {len(lines)} dictionary entries in {out_path}")


if __name__ == "__main__":
    main()
