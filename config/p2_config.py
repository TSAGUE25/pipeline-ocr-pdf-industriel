# -*- coding: utf-8 -*-
"""
p2_config.py
============

But :
-----
Configurer la PRIORITÉ P2.

Contexte (cas d'école) :
------------------------
P2 correspond à un cas où le "libellé" est une phrase très stable
dans un type de documents donné.
On utilise :
- un matching "fuzzy" (similarité) sur le libellé attendu
- avec des garde-fous (CRS + seuil similarité + STOP)

Conformité CDC P2 :
-------------------
- Phrase canonique officielle complète
- Seuil fuzzy >= 60% (conforme CDC)
- Variantes OCR acceptées (TGE ↔ TCE, accents, etc.)
- Ancre "Ouvrage :" comme pré-filtre universel

Ce fichier ne contient QUE :
- motifs regex OCR-friendly
- paramètres fuzzy
- seuils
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
# PARAMÈTRES P2
# ============================================================

P2_NAME = "P2"
P2_DESCRIPTION = "Cas P2 — libellé quasi fixe POE TGE/TCE (matching contrôlé)"

# P2 retourne 1 phrase (mode court, conforme CDC)
P2_FIRST_SENTENCE_ONLY = True

# Limites capture
P2_MAX_LINES = 6
P2_MAX_CHARS = 500

# ============================================================
# STRATÉGIE MATCHING (fuzzy)
# ============================================================
# Seuils conformes CDC P2 :
# - seuil minimal : 60% (en dessous = STOP, aucune extraction)
# - seuil revue   : 50% (zone grise pour audit)

# Score fuzzy minimal (0..100) pour accepter un match — CDC : >= 60%
P2_MIN_FUZZY_SCORE = 60

# Score entre REVIEW et MIN -> "à revoir" (option audit)
P2_REVIEW_FUZZY_SCORE = 50

# ============================================================
# MOTIF LIBELLÉ ATTENDU (conforme CDC P2)
# ============================================================
# Phrase officielle normalisée (CDC P2) :
# "Réalisation des superstructures du POE TGE de la tranche 3 du CNPE FLAMANVILLE"
#
# Règle CDC : toujours retourner cette forme officielle si fuzzy >= 60%,
# même si l'OCR est très dégradé.

P2_EXPECTED_CANONICAL_TEXT = (
    "Réalisation des superstructures du POE TGE de la tranche 3 du CNPE FLAMANVILLE"
)

# Variantes acceptables (CDC §4.1) :
# TGE ↔ TCE (erreur OCR courante), accents, orthographe dégradée
P2_EXPECTED_VARIANTS = [
    P2_EXPECTED_CANONICAL_TEXT,
    "Réalisation des superstructures du POE TCE de la tranche 3 du CNPE FLAMANVILLE",
    "Realisation des superstructures du POE TGE de la tranche 3 du CNPE FLAMANVILLE",
    "Realisation des superstructures du POE TCE de la tranche 3 du CNPE FLAMANVILLE",
]

# ============================================================
# PRÉ-FILTRE (ancre universelle CDC P2)
# ============================================================
# Le champ "Ouvrage :" est la seule ancre systématiquement présente
# dans tous les documents P2 (CDC §2.1).
# Variantes OCR tolérées : Ouvragc, Ourrage, Ouvrage:HB ...

P2_PREFILTER_HINT_RE_STD = compile_re(
    rf"""
    (?isx)
    ou[vu]ra[gq][ec]\s*[:;]
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.DOTALL,
)

# Fallback pré-filtre : présence de POE ou FLAMANVILLE
P2_PREFILTER_HINT_RE_LAX = compile_re(
    rf"""
    (?isx)
    (
        {ocr_word("POE", OCR_SEP_LAX)}
      | {ocr_word("FLAMANVILLE", OCR_SEP_LAX)}
      | {ocr_word("CNPE", OCR_SEP_LAX)}
    )
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.DOTALL,
)

# ============================================================
# STOP P2 (structurels)
# ============================================================
# P2 s'arrête dès qu'on sort de la zone libellé.

P2_STOP_SECTIONS_RE_STD = compile_re(
    rf"""
    (?imx)
    ^\s*(
        {ocr_word("ACTIONS", OCR_SEP_STD)}
      | {ocr_word("ANALYSE", OCR_SEP_STD)}
      | {ocr_word("PROPOSITION", OCR_SEP_STD)}
      | {ocr_word("SIGNATURE", OCR_SEP_STD)}
      | {ocr_word("EXECUTION", OCR_SEP_STD)}
      | {ocr_word("ANNEXE", OCR_SEP_STD)}
      | {ocr_word("DATE", OCR_SEP_STD)}
      | {ocr_word("VISA", OCR_SEP_STD)}
    )\b.*$
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)

# Fallback LAX (secours)
P2_STOP_SECTIONS_RE_LAX = compile_re(
    rf"""
    (?imx)
    ^\s*(
        {ocr_word("ACTIONS", OCR_SEP_LAX)}
      | {ocr_word("ANALYSE", OCR_SEP_LAX)}
      | {ocr_word("PROPOSITION", OCR_SEP_LAX)}
      | {ocr_word("SIGNATURE", OCR_SEP_LAX)}
      | {ocr_word("EXECUTION", OCR_SEP_LAX)}
      | {ocr_word("ANNEXE", OCR_SEP_LAX)}
      | {ocr_word("DATE", OCR_SEP_LAX)}
      | {ocr_word("VISA", OCR_SEP_LAX)}
    )\b.*$
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)

# ============================================================
# VALIDATION P2
# ============================================================

P2_MIN_LENGTH = 10
P2_MIN_LETTER_RATIO = 0.50
P2_MIN_WORD_LEN = 3
