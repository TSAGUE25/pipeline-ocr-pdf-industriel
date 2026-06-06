# -*- coding: utf-8 -*-
"""
config/p7_config.py
====================

But :
-----
Centraliser TOUS les paramètres de la PRIORITÉ P7 —
DESCRIPTION DE LA NON-CONFORMITÉ (fiches constat FNC courtes).

Principe P7 :
--------------
1. Chercher l'ancre "DESCRIPTION DE LA NON-CONFORMITÉ"
   → strict d'abord (regex OCR-tolerante complète)
   → tolérant ensuite (DESCR + NON + CONFORM)
2. Extraire :
   a) la valeur sur la même ligne (après le ":")
   b) sinon les 1 à 3 lignes suivantes
3. Couper à la première phrase utile
4. Valider CRS (longueur, ratio lettres, absence de stop admin)

Documents cibles :
------------------
  FNC-08-XXXXX, FNC-14-XXXXX  (Fiches de Non-Conformité courtes EDF)

Vérités terrain :
------------------
  FNC-08-00068-A → "Les Us repérés 411 dans le plan en référence
                     ont été coupés pour en faire des équerres"
  FNC-08-00058-B → "Nous avons réalisé 2 relevés du positionnement
                     des attentes extérieures du plot 1A"

Historique des corrections :
-----------------------------
V1  : extraction naïve ligne/ligne
V2  : RE_P7_STOP_ADMIN sans alternative vide (bug corrigé)
V3  : RE_P7_HEADER_TOL élargie pour couvrir DESCR…NON…CONFORM fragmenté
V4  : extraction dans p7_config.py (ce fichier)
"""

from __future__ import annotations

import re

from config.regex_shared import (
    OCR_SEP_STD,
    OCR_SEP_LAX,
    compile_re,
    ocr_word,
)


# ============================================================
# IDENTIFIANT
# ============================================================

P7_NAME        = "P7"
P7_DESCRIPTION = "P7 — DESCRIPTION DE LA NON-CONFORMITÉ (FNC courts)"
P7_METHOD      = "P7_CDC_LIGNES"


# ============================================================
# PARAMÈTRES D'EXTRACTION
# ============================================================

# Nombre maximum de lignes collectées après l'ancre
P7_MAX_LINES_AFTER = 3

# Fenêtre de scan maximale (lignes) après l'ancre
P7_SCAN_LIMIT_AFTER = 12

# Position minimale (en caractères) avant de couper sur un "."
# Évite de couper "M. Dupont" à la position 1
P7_MIN_SENTENCE_CUT_POS = 15

# Longueur maximale du libellé extrait (caractères)
P7_MAX_LABEL_LEN = 400


# ============================================================
# PARAMÈTRES DE VALIDATION CRS
# (Contrôle de Recevabilité Sémantique)
# ============================================================

# Longueur utile minimale (caractères alphanumériques)
P7_MIN_USEFUL_LEN = 10

# Nombre minimal de lettres alphabétiques
P7_MIN_LETTERS = 8

# Ratio minimal lettres / (lettres + symboles)
P7_MIN_LETTER_RATIO = 0.50


# ============================================================
# SÉPARATEUR OCR (utilisé dans les regex)
# ============================================================

_OCR_SEP = r"[\s\._,'':\-\|\/\(\)\[\]\{\}\*\+\~]{0,3}"


# ============================================================
# ANCRES P7
# ============================================================

# --- Ancre stricte ---
# Reconstruit "DESCRIPTION DE LA NON-CONFORMITÉ"
# lettre par lettre avec tolérance OCR maximale
P7_ANCHOR_RE_STRICT = compile_re(
    rf"""(?ix)
    ^\s*
    D{_OCR_SEP}[EÉ3]{_OCR_SEP}S{_OCR_SEP}C{_OCR_SEP}R{_OCR_SEP}[I1L!\|]{_OCR_SEP}
    P{_OCR_SEP}[T7]{_OCR_SEP}[I1L!\|]{_OCR_SEP}[O0Q]{_OCR_SEP}N
    {_OCR_SEP}
    D{_OCR_SEP}[EÉ3]
    {_OCR_SEP}
    L{_OCR_SEP}A
    {_OCR_SEP}
    N{_OCR_SEP}[O0Q]{_OCR_SEP}N
    {_OCR_SEP}
    C{_OCR_SEP}[O0Q]{_OCR_SEP}N{_OCR_SEP}F{_OCR_SEP}[O0Q]{_OCR_SEP}R{_OCR_SEP}
    M{_OCR_SEP}[I1L!\|]{_OCR_SEP}[T7]{_OCR_SEP}[EÉ3]
    \b
    """,
    flags=re.IGNORECASE | re.VERBOSE,
)

# --- Ancre tolérante ---
# Accepte toute ligne qui commence par DESCR et contient NON + CONFORM
# Garde-fou : ligne <= 140 chars ET au moins une ligne après
P7_ANCHOR_RE_TOL = compile_re(
    r"(?ix)^\s*DESCR.*?NON.*?CONFORM",
    flags=re.IGNORECASE | re.VERBOSE,
)

# Longueur maximale d'une ligne acceptée par l'ancre tolérante
P7_ANCHOR_TOL_MAX_LINE_LEN = 140


# ============================================================
# STOPS P7
# ============================================================

# --- Stop structurel (début de ligne = nouvelle rubrique) ---
# Ces rubriques signalent la fin du champ DESCRIPTION
P7_STOP_SECTION_RE = compile_re(
    rf"""(?ix)
    ^\s*
    (
        {ocr_word("EXECUTION",    OCR_SEP_STD)}
        | S{_OCR_SEP}/?{_OCR_SEP}TRAITANTS?
        | {ocr_word("ENCADREMENT", OCR_SEP_STD)}
        | MAITRISE{_OCR_SEP}D[''` ]?{_OCR_SEP}OEUVRE
        | {ocr_word("DATE",        OCR_SEP_STD)}
        | SIGNATURES?
        | {ocr_word("DOCUMENTS",   OCR_SEP_STD)}.*{ocr_word("CONCERN", OCR_SEP_STD)}
        | {ocr_word("PLAN",        OCR_SEP_STD)}\s+N
        | VOIR{_OCR_SEP}ANNEXE
        | PAQ\b
        | PROCEDURE\b
        | PAGE\b
    )
    \b
    """,
    flags=re.IGNORECASE | re.VERBOSE,
)

# --- Stop administratif (présence dans le texte = signal d'arrêt) ---
# Mots qui indiquent qu'on est sorti de la zone DESCRIPTION
# ATTENTION : pas d'alternative vide (bug historique corrigé)
P7_STOP_ADMIN_RE = compile_re(
    r"""(?ix)
    \b
    (
        REF
        | ENVOI
        | VERS
        | EDF
        | CANAUX
        | CANAL
    )
    \b
    """,
    flags=re.IGNORECASE | re.VERBOSE,
)

# --- Stop inline (contacts, dates isolées) ---
P7_STOP_EMAIL_RE  = compile_re(
    r"(?i)\b[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}\b"
)
P7_STOP_URL_RE    = compile_re(
    r"(?i)\b(?:https?:\/\/|www\.)\S+\b"
)
P7_STOP_PHONE_RE  = compile_re(
    r"""(?x)\b(?:t[eé]l|fax|portable|mobile)?
    [\s:.\-]*(?:\+?\d[\d\s.\-]{6,})\b"""
)
P7_STOP_DATE_ADMIN_RE = compile_re(
    r"""(?ix)\bDATE\b[\s:.\-]*
    (?:\d{1,2}[\/\-.]\d{1,2}[\/\-.]\d{2,4}
    |\d{4}[\/\-.]\d{1,2}[\/\-.]\d{1,2})"""
)
P7_STOP_DATE_ALONE_RE = compile_re(
    r"""(?ix)^\s*
    (?:\d{1,2}[\/\-.]\d{1,2}[\/\-.]\d{2,4}
    |\d{4}[\/\-.]\d{1,2}[\/\-.]\d{1,2})
    \s*$"""
)

# Regroupement des stops inline (ordre de priorité)
P7_INLINE_STOPS = [
    P7_STOP_EMAIL_RE,
    P7_STOP_URL_RE,
    P7_STOP_PHONE_RE,
    P7_STOP_DATE_ADMIN_RE,
]


# ============================================================
# FILTRES DE BRUIT
# ============================================================

# Lignes de bruit pur (séparateurs, tirets, mires OCR)
P7_PURE_NOISE_RE = compile_re(
    r"(?i)^(?:l{3,}|0{3,}|#+|[-–—_ ]{3,}|[/\\|]+)$"
)

# Rubriques à ignorer lors de la collecte (pas des stops, juste du bruit)
P7_NOISE_LINE_RE = compile_re(
    rf"""(?ix)
    ^\s*
    (
        DOCUMENTS?.*CONCERN
        | PLAN{_OCR_SEP}N
        | VOIR{_OCR_SEP}ANNEXE
        | PAQ\b
        | PROCEDURE\b
        | PAGE\b
    )
    """,
    flags=re.IGNORECASE | re.VERBOSE,
)


# ============================================================
# NETTOYAGE OCR
# ============================================================

# Table de translittération pour normalisation OCR agressive
P7_OCR_TRANS = str.maketrans({
    "0": "o", "1": "l", "|": "l", "!": "l",
    "5": "s", "3": "e", "4": "a", "7": "t",
    "$": "s", "§": "s",
})
