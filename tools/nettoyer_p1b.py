# -*- coding: utf-8 -*-
"""
nettoyer_p1b.py
===============
Nettoie les libelles dans cas_P1b.xlsx :
1. Supprime le contenu fuyant apres l'ancre basse (PLANS / INDICES / LIBELLES)
2. Normalise N" et N' -> N° (numero)
3. Remplace @ -> Ø (symbole diametre OCRise)
4. Normalise les espaces et lignes vides
"""
from __future__ import annotations

import re
import io
import sys
import shutil
from pathlib import Path

import openpyxl

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

import argparse as _argparse
_ap = _argparse.ArgumentParser(description="Nettoie les libellés dans un fichier Excel P1B.")
_ap.add_argument("xlsx", help="Chemin vers cas_P1b.xlsx")
_ap.add_argument("--backup", help="Chemin de sauvegarde (défaut : <xlsx>_avant_nettoyage.xlsx)")
_args, _ = _ap.parse_known_args()

XLSX        = Path(_args.xlsx)
XLSX_BACKUP = Path(_args.backup) if _args.backup else XLSX.with_stem(XLSX.stem + "_avant_nettoyage")

FLAGS = re.IGNORECASE | re.DOTALL

# ── OCR helpers (meme logique que completer_p1b.py) ────────────────────────
_S = r"[ \t\.\-_,;]{0,3}"
_OCR = {
    "A": r"[Aa4Tt]", "B": r"[Bb8]",   "C": r"[Cc6Gg]", "D": r"[Dd]",
    "E": r"[Ee3]",   "F": r"[Ff]",    "G": r"[Gg6Cc]", "H": r"[Hh]",
    "I": r"[Ii1lLrTt]", "J": r"[Jj]", "K": r"[Kk]",   "L": r"[Ll1iIT]",
    "M": r"[Mm]",    "N": r"[Nn]",    "O": r"[Oo0Qq]", "P": r"[Pp]",
    "Q": r"[Qq]",    "R": r"[Rr]",    "S": r"[Ss5]",   "T": r"[Tt7Il1]",
    "U": r"[Uu]",    "V": r"[Vv]",    "W": r"[Ww]",    "X": r"[Xx]",
    "Y": r"[Yy]",    "Z": r"[Zz2]",
}

def _w(word: str) -> str:
    return _S.join(_OCR.get(c.upper(), re.escape(c.upper())) for c in word)

# ── Ancre basse standard (meme que l'extracteur) ───────────────────────────
RE_END_STD = re.compile(
    _w("PLAN") + r"[Ss]?" + r"[\s\S]{0,60}?" + _w("LIBEL") + r"[Ll]?" + r"[Ee3]" + r"[Ss]?",
    FLAGS
)

# ── Ancre basse elargie : tolere PITANS, PLAT{S, PL°J°S, etc. ─────────────
# P + 1 a 5 chars quelconques + N  suivi de  L + 1 a 5 chars + B
RE_END_LARGE = re.compile(
    r'P.{1,5}N[Ss]?'
    r'[\s\S]{0,80}?'
    r'L.{0,4}B',
    FLAGS
)

# ── Ancres alternatives ─────────────────────────────────────────────────────
RE_END_ALTS = [
    re.compile(r'PROPOSITION\s+DE\s+MODIFICATION', re.IGNORECASE),
    re.compile(r'AVIS\s+ET\s+D[Ee3]CISION',        re.IGNORECASE),
    re.compile(r'NOM\s*:',                          re.IGNORECASE),
    re.compile(r'SOLDE\s+DE\s+LA\s+FC',            re.IGNORECASE),
    re.compile(r'VISA\s*:',                         re.IGNORECASE),
    re.compile(r'Cadre\s+R[eé]serv',               re.IGNORECASE),
    re.compile(r'MARCH[EÉé]\s*:',                  re.IGNORECASE),
    re.compile(r'\bSITE\s*:',                       re.IGNORECASE),
    re.compile(r'\bTRANCHE\s*:',                    re.IGNORECASE),
]

# ── N° normalisations ───────────────────────────────────────────────────────
# N" -> N° dans tous les cas (jamais valide en francais)
RE_N_QUOTE  = re.compile(r'[Nn]"')          # N"
# N' -> N° seulement quand suivi de chiffres (pas de contraction francaise n'est, n'a, etc.)
RE_N_APOS   = re.compile(r"[Nn]'(?=\s*\d)")      # N'024 ou N' 024


def strip_leaked_anchor(text: str) -> str:
    """Coupe la garniture a la premiere occurrence de l'ancre basse."""
    candidates: list[int] = []

    m = RE_END_STD.search(text)
    if m:
        candidates.append(m.start())

    m = RE_END_LARGE.search(text)
    if m:
        candidates.append(m.start())

    for rx in RE_END_ALTS:
        m = rx.search(text)
        if m:
            candidates.append(m.start())

    if candidates:
        cut = min(candidates)
        return text[:cut].strip()

    return text


def clean_libelle(raw) -> str:
    if not raw:
        return raw

    text = str(raw)

    # 1. Supprimer le texte apres l'ancre basse
    text = strip_leaked_anchor(text)

    # 2. N" et N' -> N°
    text = RE_N_QUOTE.sub('N°', text)   # N° = U+00B0
    text = RE_N_APOS.sub('N°', text)

    # 3. @ -> Ø (symbole diametre)
    text = text.replace('@', 'Ø')        # Ø = U+00D8

    # 4. Normalisation des espaces
    # Nettoyer chaque ligne
    lines = [ln.strip() for ln in text.splitlines()]
    # Supprimer les lignes vides consecutives (garder au plus une)
    cleaned: list[str] = []
    prev_empty = False
    for ln in lines:
        if not ln:
            if not prev_empty:
                cleaned.append('')
            prev_empty = True
        else:
            cleaned.append(ln)
            prev_empty = False

    text = '\n'.join(cleaned).strip()

    # Supprimer les espaces multiples sur une meme ligne
    text = re.sub(r'[ \t]{2,}', ' ', text)

    return text


def main() -> None:
    # Sauvegarde avant modification
    shutil.copy2(str(XLSX), str(XLSX_BACKUP))
    print(f'Backup : {XLSX_BACKUP}')

    wb = openpyxl.load_workbook(str(XLSX))
    ws = wb.active

    C_POK     = 4   # E : p_ok
    C_LIBELLE = 5   # F : libelle

    total     = 0
    modifies  = 0
    ancre_coupee = 0
    n_degre   = 0
    diam      = 0

    for row in ws.iter_rows(min_row=2):
        if row[C_POK].value is not True:
            continue
        orig = row[C_LIBELLE].value
        if not orig:
            continue

        total += 1
        orig_str = str(orig)
        cleaned  = clean_libelle(orig_str)

        if cleaned == orig_str:
            continue

        modifies += 1
        row[C_LIBELLE].value = cleaned

        # Stats detaillees
        if len(cleaned) < len(orig_str) - 5:
            ancre_coupee += 1
        if 'N°' in cleaned and ('N"' in orig_str or "N'" in orig_str):
            n_degre += 1
        if 'Ø' in cleaned and '@' in orig_str:
            diam += 1

    print(f'\nLibelles OK analyses    : {total}')
    print(f'Libelles modifies       : {modifies}')
    print(f'  dont ancre supprimee  : {ancre_coupee}')
    print(f'  dont N°/N° corriges   : {n_degre}')
    print(f'  dont @ -> Ø           : {diam}')

    print(f'\nSauvegarde : {XLSX}')
    wb.save(str(XLSX))
    print('Termine.')


if __name__ == '__main__':
    main()
