# -*- coding: utf-8 -*-
"""
p4_config.py
============

But :
-----
Configurer la PRIORITÉ P4 — DESCRIPTION DE L'ÉCART (FAC).

Corrections appliquées :
-------------------------
1) {OCR_SEP_STD}* → {OCR_SEP_STD}  (double quantificateur)
2) Ancre pure : suppression (?P<valeur>.*) — capture SOUS l'ancre
3) POST_STRIP : ne pas embarquer .pattern (flags imbriqués interdits)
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
# PARAMÈTRES P4
# ============================================================

P4_NAME = "P4"
P4_DESCRIPTION = "P4 — DESCRIPTION DE L'ÉCART (schéma au dos si nécessaire)"

P4_FIRST_SENTENCE_ONLY = True
P4_MAX_LINES = 8
P4_MAX_CHARS = 900

# ============================================================
# ANCRE P4 — PURE (sans capture inline)
# ============================================================

P4_ANCHOR_RE_STD = compile_re(
    rf"""
    (?imx) ^
    \s*
    D{OCR_SEP_STD}E{OCR_SEP_STD}S{OCR_SEP_STD}C{OCR_SEP_STD}R{OCR_SEP_STD}I{OCR_SEP_STD}P{OCR_SEP_STD}T{OCR_SEP_STD}I{OCR_SEP_STD}O{OCR_SEP_STD}N
    {OCR_SEP_STD}+
    D{OCR_SEP_STD}[EÉ3]
    {OCR_SEP_STD}+
    L{OCR_SEP_STD}['\u2019\u2018]?{OCR_SEP_STD}
    [EÉ3]{OCR_SEP_STD}C{OCR_SEP_STD}A{OCR_SEP_STD}R{OCR_SEP_STD}T
    {OCR_SEP_STD}
    (\(?.*?{ocr_word("SCHEMA", OCR_SEP_STD)}.*?\)?)?
    {OCR_SEP_STD}
    :?\s*$
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)

P4_ANCHOR_RE_LAX = compile_re(
    rf"""
    (?imx) ^
    \s*
    {ocr_word("DESCRIPTION", OCR_SEP_LAX)}
    .{{0,15}}
    [EÉ3]?C[AÀ4]R[T7]
    \s*:?\s*$
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)

# ============================================================
# STOP P4 — heuristique titre (marqueur : ou - obligatoire)
# ============================================================

P4_STOP_SECTIONS_RE_STD = compile_re(
    rf"""
    (?imx)
    ^\s*(
        (?:
            {ocr_word("ANALYSE", OCR_SEP_STD)}
          | {ocr_word("CAUSES", OCR_SEP_STD)}
          | {ocr_word("ACTIONS", OCR_SEP_STD)}
          | {ocr_word("CORRECTIVES", OCR_SEP_STD)}
          | {ocr_word("PREVENTIVES", OCR_SEP_STD)}
          | {ocr_word("PROPOSITION", OCR_SEP_STD)}
          | {ocr_word("MODIFICATION", OCR_SEP_STD)}
          | {ocr_word("SIGNATURE", OCR_SEP_STD)}
          | {ocr_word("VISA", OCR_SEP_STD)}
          | {ocr_word("DATE", OCR_SEP_STD)}
          | {ocr_word("NOM", OCR_SEP_STD)}
          | {ocr_word("ANNEXE", OCR_SEP_STD)}
          | {ocr_word("CROQUIS", OCR_SEP_STD)}
          | {ocr_word("PHOTOS", OCR_SEP_STD)}
        )
        [\s]*[:\-\*•·]
    )
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)

P4_STOP_SECTIONS_RE_LAX = compile_re(
    rf"""
    (?imx)
    ^\s*(
        {ocr_word("ANALYSE", OCR_SEP_LAX)}
      | {ocr_word("CAUSES", OCR_SEP_LAX)}
      | {ocr_word("ACTIONS", OCR_SEP_LAX)}
      | {ocr_word("PROPOSITION", OCR_SEP_LAX)}
      | {ocr_word("MODIFICATION", OCR_SEP_LAX)}
      | {ocr_word("SIGNATURE", OCR_SEP_LAX)}
      | {ocr_word("VISA", OCR_SEP_LAX)}
      | {ocr_word("DATE", OCR_SEP_LAX)}
      | {ocr_word("NOM", OCR_SEP_LAX)}
      | {ocr_word("ANNEXE", OCR_SEP_LAX)}
    )\b.*$
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)

P4_INLINE_STOP_RE_STD = compile_re(
    rf"""
    \b(
        {ocr_word("ANALYSE", OCR_SEP_STD)}
      | {ocr_word("ACTIONS", OCR_SEP_STD)}
      | {ocr_word("PROPOSITION", OCR_SEP_STD)}
      | {ocr_word("MODIFICATION", OCR_SEP_STD)}
      | {ocr_word("SIGNATURE", OCR_SEP_STD)}
    )\b
    [\s]*[:\-\*•·]
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.DOTALL,
)

# POST_STRIP : contenu réécrit directement (pas de .pattern imbriqué)
P4_POST_STRIP_RE_STD = P4_STOP_SECTIONS_RE_STD

# ============================================================
# VALIDATION P4
# ============================================================

P4_MIN_LENGTH = 10
P4_MIN_LETTER_RATIO = 0.50
P4_MIN_WORD_LEN = 3
