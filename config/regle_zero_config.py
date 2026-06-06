# regle_zero_config.py
# -*- coding: utf-8 -*-
"""
regle_zero_config.py
====================

But :
-----
Configurer la "RÈGLE ZÉRO" (documents sans libellé exploitable).

Rappel (cas d'école) :
----------------------
Un document est "règle zéro" si :
- aucune priorité (P1..P6) ne produit un libellé valide
OU
- le document est hors périmètre (ex : fiche navette)
OU
- OCR illisible / vide / CRS global trop faible

Consigne terrain :
------------------
Ces documents doivent aller en quarantaine (copie par défaut) + log détaillé.

Ce fichier ne contient QUE :
- seuils globaux règle zéro
- raisons standardisées
- patterns de détection de type (ex : FICHE NAVETTE)
"""

from __future__ import annotations

import re

from config.regex_shared import (
    OCR_SEP_STD,
    compile_re,
    ocr_word,
)

# ============================================================
# STATUT / RAISONS STANDARDISÉES
# ============================================================

REGLE_ZERO_STATUS = "REGLE_ZERO"

# Raisons canon (pour logs + Excel + JSON audit)
RZ_REASON_NO_ANCHOR = "NO_ANCHOR"
RZ_REASON_EMPTY = "EMPTY"
RZ_REASON_OCR_EMPTY = "OCR_EMPTY"
RZ_REASON_CRS_KO = "CRS_KO"
RZ_REASON_DOC_TYPE_NAVETTE = "DOC_TYPE_NAVETTE"
RZ_REASON_DOC_TYPE_OUT_OF_SCOPE = "DOC_TYPE_OUT_OF_SCOPE"
RZ_REASON_PDF_ERROR = "PDF_ERROR"
RZ_REASON_UNKNOWN = "UNKNOWN"

# ============================================================
# SEUILS OCR GLOBAL (règle zéro)
# ============================================================
# Ces seuils sont utilisés quand on veut déterminer "illisible"
# même si du texte existe.

# Minimum de tokens OCR (après filtrage conf) pour considérer que la page est "lisible"
RZ_MIN_OK_TOKENS = 20

# Minimum de lignes non vides
RZ_MIN_OK_LINES = 2

# Ratio lettres / chars global minimal sur le texte OCR (si trop bas -> bruit)
RZ_MIN_GLOBAL_LETTER_RATIO = 0.30

# ============================================================
# DÉTECTION TYPE DOCUMENT : FICHE NAVETTE
# ============================================================
# Nous avons vu des PDF où il n'y a pas de libellé P1..P6,
# ce sont des documents administratifs "fiche navette".
# On veut pouvoir les taguer explicitement.

NAVETTE_HINT_RE = compile_re(
    rf"""
    (?isx)
    (
        {ocr_word("FICHE", OCR_SEP_STD)}\s*{ocr_word("NAVETTE", OCR_SEP_STD)}
      | {ocr_word("VOLET", OCR_SEP_STD)}\s*{ocr_word("1", OCR_SEP_STD)}
      | {ocr_word("VOLET", OCR_SEP_STD)}\s*{ocr_word("2", OCR_SEP_STD)}
      | {ocr_word("AVIS", OCR_SEP_STD)}\s*{ocr_word("TECHNIQUES", OCR_SEP_STD)}
      | {ocr_word("ORIENTATION", OCR_SEP_STD)}
    )
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.DOTALL,
)

# ============================================================
# DÉTECTION HORS PÉRIMÈTRE (optionnel)
# ============================================================
# On peut détecter certains documents manifestement hors scope.
# Ici on reste minimal : ce sera affiné plus tard si besoin.

OUT_OF_SCOPE_HINT_RE = compile_re(
    rf"""
    (?isx)
    (
        {ocr_word("COURRIER", OCR_SEP_STD)}
      | {ocr_word("EMAIL", OCR_SEP_STD)}
      | {ocr_word("NOTE", OCR_SEP_STD)}\s*{ocr_word("INTERNE", OCR_SEP_STD)}
    )
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.DOTALL,
)

# ============================================================
# QUARANTAINE : sous-dossiers typés
# ============================================================

# Mapping raison -> sous-dossier
RZ_QUARANTINE_SUBDIR = {
    RZ_REASON_DOC_TYPE_NAVETTE: "REGLE_ZERO/FICHE_NAVETTE",
    RZ_REASON_OCR_EMPTY: "REGLE_ZERO/OCR_EMPTY",
    RZ_REASON_CRS_KO: "REGLE_ZERO/CRS_KO",
    RZ_REASON_NO_ANCHOR: "REGLE_ZERO/NO_ANCHOR",
    RZ_REASON_EMPTY: "REGLE_ZERO/EMPTY",
    RZ_REASON_DOC_TYPE_OUT_OF_SCOPE: "REGLE_ZERO/OUT_OF_SCOPE",
    RZ_REASON_PDF_ERROR: "REGLE_ZERO/PDF_ERROR",
    RZ_REASON_UNKNOWN: "REGLE_ZERO/UNKNOWN",
}

