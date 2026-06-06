# -*- coding: utf-8 -*-
"""
regex_tester.py
===============

But :
-----
Tester rapidement une regex sur un fichier de lignes OCR reconstruites (dump_lines.txt).

Pourquoi c'est utile (cas d'école) :
------------------------------------
Quand une priorité ne matche pas :
- tu ne sais pas si la regex est mauvaise
- ou si l'OCR a transformé les lettres (ex: É->E, L->I, etc.)
- ou si la ligne est "cassée"

Avec ce script :
- tu prends dump_lines.txt (généré par diagnostics/ocr_dump.py)
- tu testes une regex
- tu vois exactement quelles lignes matchent

Usage :
-------
python diagnostics/regex_tester.py --file C:\\debug\\dump_lines.txt --pattern "(?im)^\\s*LIB"
python diagnostics/regex_tester.py --file dump_lines.txt --pattern "(?im)DESCRIPTION.*NON"

Option :
--------
--ignorecase : force IGNORECASE
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Tester une regex sur dump_lines.txt")
    parser.add_argument("--file", required=True, help="Chemin vers dump_lines.txt")
    parser.add_argument("--pattern", required=True, help="Regex à tester (string)")
    parser.add_argument("--ignorecase", action="store_true", help="Ajoute re.IGNORECASE")
    parser.add_argument("--max", type=int, default=50, help="Nb max résultats affichés")

    args = parser.parse_args()

    fpath = Path(args.file)
    if not fpath.exists():
        print("❌ Fichier introuvable :", fpath)
        return

    text = fpath.read_text(encoding="utf-8", errors="replace").splitlines()

    flags = re.MULTILINE
    if args.ignorecase:
        flags |= re.IGNORECASE

    try:
        rx = re.compile(args.pattern, flags)
    except re.error as e:
        print("❌ Regex invalide :", e)
        return

    hits = 0
    for i, ln in enumerate(text, start=1):
        if rx.search(ln):
            hits += 1
            print(f"[L{i:04d}] {ln}")
            if hits >= args.max:
                print("... (limite atteinte)")
                break

    if hits == 0:
        print("Aucun match.")
    else:
        print(f"\n✅ Matches: {hits} (affichés <= {args.max})")


if __name__ == "__main__":
    main()
