# -*- coding: utf-8 -*-
"""
p6_config.py
============

But :
-----
Configurer la PRIORITÉ P6 — NATURE DE L'ÉCART.

Règle canon :
- "DE L'ÉCART" est OBLIGATOIRE
- Mode A : 1ère phrase uniquement

Corrections appliquées :
-------------------------
1) {OCR_SEP_STD}* → {OCR_SEP_STD}  (double quantificateur)
2) Ancre pure : suppression (?P<valeur>.*)
3) POST_STRIP : réécriture directe sans .pattern imbriqué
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
# PARAMÈTRES P6
# ============================================================

P6_NAME = "P6"
P6_DESCRIPTION = "P6 — NATURE DE L'ÉCART (strict) — Mode A (1ère phrase)"

P6_FIRST_SENTENCE_ONLY = True
P6_MAX_LINES = 8
P6_MAX_CHARS = 800

# ============================================================
# ANCRE P6 — PURE (sans capture inline)
# ============================================================

P6_ANCHOR_RE_STD = compile_re(
    rf"""
    (?imx) ^
    \s*
    N{OCR_SEP_STD}A{OCR_SEP_STD}T{OCR_SEP_STD}U{OCR_SEP_STD}R{OCR_SEP_STD}E
    {OCR_SEP_STD}+
    D{OCR_SEP_STD}[EÉ3]
    {OCR_SEP_STD}+
    L{OCR_SEP_STD}['\u2019\u2018]?{OCR_SEP_STD}
    [EÉ3]{OCR_SEP_STD}C{OCR_SEP_STD}A{OCR_SEP_STD}R{OCR_SEP_STD}T
    :?\s*$
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)

P6_ANCHOR_RE_LAX = compile_re(
    rf"""
    (?imx) ^
    \s*
    {ocr_word("NATURE", OCR_SEP_LAX)}
    .*?
    {ocr_word("ECART", OCR_SEP_LAX)}
    .*$
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)

# ============================================================
# STOP P6
# ============================================================

P6_STOP_SECTIONS_RE_STD = compile_re(
    rf"""
    (?imx)
    ^\s*(
        {ocr_word("PLANS", OCR_SEP_STD)}
      | {ocr_word("DOCUMENTS", OCR_SEP_STD)}
      | {ocr_word("SOLUTIONS", OCR_SEP_STD)}
      | {ocr_word("PROPOSEES", OCR_SEP_STD)}
      | {ocr_word("INCIDENCE", OCR_SEP_STD)}
      | {ocr_word("FINANCIERE", OCR_SEP_STD)}
      | {ocr_word("DELAI", OCR_SEP_STD)}
      | {ocr_word("AIP", OCR_SEP_STD)}
      | {ocr_word("VERIFICATION", OCR_SEP_STD)}
      | {ocr_word("APPROBATION", OCR_SEP_STD)}
      | {ocr_word("FICHE", OCR_SEP_STD)}
      | {ocr_word("ACCEPTEE", OCR_SEP_STD)}
      | {ocr_word("REFUSEE", OCR_SEP_STD)}
      | {ocr_word("SIGNATURE", OCR_SEP_STD)}
      | {ocr_word("VISA", OCR_SEP_STD)}
      | {ocr_word("DATE", OCR_SEP_STD)}
      | {ocr_word("NOM", OCR_SEP_STD)}
      | {ocr_word("PAR", OCR_SEP_STD)}
    )\b.*$
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)

P6_INLINE_STOP_RE_STD = compile_re(
    rf"""
    \b(
        {ocr_word("PLANS", OCR_SEP_STD)}
      | {ocr_word("DOCUMENTS", OCR_SEP_STD)}
      | {ocr_word("SOLUTIONS", OCR_SEP_STD)}
      | {ocr_word("INCIDENCE", OCR_SEP_STD)}
      | {ocr_word("VERIFICATION", OCR_SEP_STD)}
      | {ocr_word("APPROBATION", OCR_SEP_STD)}
    )\b
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.DOTALL,
)

# POST_STRIP P6 — réécriture directe (pas de .pattern imbriqué)
P6_POST_STRIP_RE_STD = compile_re(
    rf"""
    (
        {ocr_word("PLANS", OCR_SEP_STD)}
      | {ocr_word("DOCUMENTS", OCR_SEP_STD)}
      | {ocr_word("SOLUTIONS", OCR_SEP_STD)}
      | {ocr_word("INCIDENCE", OCR_SEP_STD)}
      | {ocr_word("VERIFICATION", OCR_SEP_STD)}
      | {ocr_word("APPROBATION", OCR_SEP_STD)}
      | {ocr_word("SIGNATURE", OCR_SEP_STD)}
      | {ocr_word("VISA", OCR_SEP_STD)}
    )
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.DOTALL,
)

# ============================================================
# VALIDATION P6
# ============================================================

P6_MIN_LENGTH = 10
P6_MIN_LETTER_RATIO = 0.50
P6_MIN_WORD_LEN = 3
