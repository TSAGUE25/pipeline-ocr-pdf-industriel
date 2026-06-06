# -*- coding: utf-8 -*-
"""
completer_p1b.py
================
Complete les lignes p_ok=False dans cas_P1b.xlsx
en appliquant le sandwich P1B avec des regex OCR ultra-tolerantes.

Ancre debut : DESCRIPTION DE L'ECART
Ancre fin   : PLANS / INDICES / LIBELLES  (+ alternatives)
"""
from __future__ import annotations

import re
import sys
import io
from pathlib import Path

import fitz as _fitz
import openpyxl

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

# ── Chemins (passés en arguments CLI) ──────────────────────────────────────
import argparse as _argparse
_ap = _argparse.ArgumentParser(description="Complète les lignes P1B KO par extraction directe PDF.")
_ap.add_argument("xlsx_in",  help="Fichier Excel source (cas_P1b.xlsx)")
_ap.add_argument("xlsx_out", help="Fichier Excel de sortie")
_ap.add_argument("pdf_base", help="Dossier racine des PDFs source")
_args, _ = _ap.parse_known_args()

XLSX_IN  = Path(_args.xlsx_in)
XLSX_OUT = Path(_args.xlsx_out)
PDF_BASE = Path(_args.pdf_base)

MIN_GARNITURE_LEN = 10
FLAGS = re.IGNORECASE | re.DOTALL

# ── Separateur inter-lettres OCR ────────────────────────────────────────────
_S = r"[ \t\.\-_,;]{0,3}"

# ── Separateur inter-mots (/, espace, ponctuation variee) ─────────────────
_W = r"[\s/\\|'`\.\-_,;:]{0,10}"

# ── Map OCR par lettre ──────────────────────────────────────────────────────
_OCR = {
    "A": r"[Aa4Tt]",        # A/T confusion courante en OCR serif
    "B": r"[Bb8]",
    "C": r"[Cc6Gg]",
    "D": r"[Dd]",
    "E": r"[Ee3]",
    "F": r"[Ff]",
    "G": r"[Gg6Cc]",
    "H": r"[Hh]",
    "I": r"[Ii1lLrTt]",    # I/T confusion + l/1
    "J": r"[Jj]",
    "K": r"[Kk]",
    "L": r"[Ll1iIT]",       # L/I/T confusion
    "M": r"[Mm]",
    "N": r"[Nn]",
    "O": r"[Oo0Qq]",
    "P": r"[Pp]",
    "Q": r"[Qq]",
    "R": r"[Rr]",
    "S": r"[Ss5]",
    "T": r"[Tt7Il1]",       # T/I/l confusion
    "U": r"[Uu]",
    "V": r"[Vv]",
    "W": r"[Ww]",
    "X": r"[Xx]",
    "Y": r"[Yy]",
    "Z": r"[Zz2]",
}

def _w(word: str) -> str:
    """Pattern OCR-tolerant pour un mot (lettre par lettre avec _S entre)."""
    return _S.join(_OCR.get(c.upper(), re.escape(c.upper())) for c in word)


# ── Ancre DEBUT : DESCRIPTION DE L'ECART ───────────────────────────────────
_PAT_START = (
    _w("DESCRIPTION") + _W
    + _w("DE") + _W
    + r"[Ll]" + r"[\s\.\'/`\\]{0,3}"   # L'/ L ./ L`  etc.
    + _w("ECART")
)
RE_START = re.compile(_PAT_START, FLAGS)

# ── Ancre FIN principale : PLAN(S) ... LIBELLE(S) ──────────────────────────
# Strategie : reperer PLAN puis LIBEL dans une fenetre de 60 chars max
# (tolere INDICES corrompus entre les deux, ex: TNDICES, rNprcES, ILIBELLES)
_PAT_END = (
    _w("PLAN") + r"[Ss]?"
    + r"[\s\S]{0,60}?"   # tout ce qui peut etre entre (INDICES corrompu)
    + _w("LIBEL") + r"[Ll]?" + r"[Ee3]" + r"[Ss]?"
)
RE_END = re.compile(_PAT_END, FLAGS)

# ── Ancres FIN alternatives ─────────────────────────────────────────────────
RE_END_ALTS = [
    re.compile(r"PROPOSITION\s+DE\s+MODIFICATION", re.IGNORECASE),
    re.compile(r"AVIS\s+ET\s+D[Ee3]CISION",        re.IGNORECASE),
    re.compile(r"NOM\s*:",                          re.IGNORECASE),
    re.compile(r"SOLDE\s+DE\s+LA\s+FC",            re.IGNORECASE),
    re.compile(r"VISA\s*:",                         re.IGNORECASE),
]


def extract_p1b(text: str):
    """Retourne (ok: bool, garniture: str, erreur: str)."""
    m_start = RE_START.search(text)
    if not m_start:
        return False, "", "START_NOT_FOUND"

    pos = m_start.end()

    # Ancre fin principale
    m_end = RE_END.search(text, pos)

    # Ancres fin alternatives si principale echoue
    if not m_end:
        candidates = [rx.search(text, pos) for rx in RE_END_ALTS]
        candidates = [m for m in candidates if m]
        if candidates:
            m_end = min(candidates, key=lambda x: x.start())

    if not m_end:
        return False, "", "END_NOT_FOUND"

    garniture = text[pos:m_end.start()].strip()

    if len(garniture) < MIN_GARNITURE_LEN:
        return False, garniture, "LIBELLE_TOO_SHORT"

    return True, garniture, ""


def get_pdf_text(pdf_path: Path) -> str:
    doc = _fitz.open(str(pdf_path))
    txt = "".join(doc[i].get_text() for i in range(min(2, len(doc))))
    doc.close()
    return txt


def main():
    print(f"Lecture : {XLSX_IN}")
    wb = openpyxl.load_workbook(XLSX_IN)
    ws = wb.active

    C_POK      = 4   # E : p_ok
    C_LIBELLE  = 5   # F : libelle
    C_FILENAME = 1   # B : filename
    C_ANNEE    = 3   # D : annee
    C_ERROR    = 11  # L : error

    total_rows    = ws.max_row - 1
    already_ok    = 0
    newly_ok      = 0
    still_fail    = 0
    pdf_not_found = 0

    for i, row in enumerate(ws.iter_rows(min_row=2), start=2):
        if row[C_POK].value is True:
            already_ok += 1
            continue

        fname    = row[C_FILENAME].value
        annee    = str(row[C_ANNEE].value)
        pdf_path = PDF_BASE / annee / fname

        if not pdf_path.exists():
            pdf_not_found += 1
            row[C_ERROR].value = "PDF_NOT_FOUND"
            continue

        try:
            text = get_pdf_text(pdf_path)
            ok, garniture, error = extract_p1b(text)
        except Exception as e:
            row[C_ERROR].value = f"ERREUR:{e}"
            still_fail += 1
            continue

        if ok:
            row[C_POK].value     = True
            row[C_LIBELLE].value = garniture
            row[C_ERROR].value   = None
            newly_ok += 1
        else:
            row[C_ERROR].value = error
            still_fail += 1

        if (i - 1) % 2000 == 0:
            pct = (i - 1) / total_rows * 100
            print(f"  {i-1:>6}/{total_rows}  ({pct:5.1f}%)  "
                  f"nouveaux OK: {newly_ok}  echecs: {still_fail}")

    print(f"\nSauvegarde : {XLSX_OUT}")
    wb.save(XLSX_OUT)

    total_ok = already_ok + newly_ok
    print()
    print("=" * 50)
    print(f"Total lignes          : {total_rows}")
    print(f"Deja OK (non touches) : {already_ok}")
    print(f"Nouvellement extraits : {newly_ok}")
    print(f"Encore en echec       : {still_fail}")
    print(f"PDF introuvables      : {pdf_not_found}")
    print(f"TOTAL OK final        : {total_ok} / {total_rows} "
          f"({total_ok/total_rows*100:.1f}%)")
    print("=" * 50)


if __name__ == "__main__":
    main()
