# -*- coding: utf-8 -*-
"""
p5_config.py â€” PRIORITÃ‰ P5
Ancre : "DESCRIPTION DE LA NON-CONFORMITÃ‰"
Correction CDC : ancre dÃ©tecte SEULEMENT la ligne, capture SOUS la ligne.
"""

from __future__ import annotations
import re
from config.regex_shared import (
    OCR_SEP_STD, OCR_SEP_LAX, compile_re, ocr_word,
    STOP_VALIDATION_BANDEAU_RE_STD,
    STOP_REF_ENVOI_EDF_RE,
)



P5_NAME = "P5"
P5_DESCRIPTION = "P5 â€” DESCRIPTION DE LA NON-CONFORMITÃ‰"
P5_FIRST_SENTENCE_ONLY = True
P5_MAX_LINES = 10
P5_MAX_CHARS = 1200

# ============================================================
# ANCRE P5 â€” dÃ©tecte la ligne, NE capture PAS la valeur
# ============================================================

P5_ANCHOR_RE_STD = compile_re(
    rf"""
    (?imx) ^
    \s*
    D{OCR_SEP_STD}E{OCR_SEP_STD}S{OCR_SEP_STD}C{OCR_SEP_STD}R{OCR_SEP_STD}I{OCR_SEP_STD}P{OCR_SEP_STD}T{OCR_SEP_STD}I{OCR_SEP_STD}O{OCR_SEP_STD}N
    {OCR_SEP_STD}
    D{OCR_SEP_STD}[EÃ‰3]
    {OCR_SEP_STD}
    L{OCR_SEP_STD}A
    {OCR_SEP_STD}
    N{OCR_SEP_STD}O{OCR_SEP_STD}N
    {OCR_SEP_STD}-?{OCR_SEP_STD}
    C{OCR_SEP_STD}O{OCR_SEP_STD}N{OCR_SEP_STD}F{OCR_SEP_STD}O{OCR_SEP_STD}R{OCR_SEP_STD}M{OCR_SEP_STD}[I1]{OCR_SEP_STD}T{OCR_SEP_STD}[EÃ‰3]
    {OCR_SEP_STD}:?\s*$
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)

P5_ANCHOR_RE_LAX = compile_re(
    rf"""
    (?imx) ^
    \s*
    {ocr_word("DESCRIPTION", OCR_SEP_LAX)}
    .*?
    {ocr_word("NON", OCR_SEP_LAX)}
    .*?
    {ocr_word("CONFORMITE", OCR_SEP_LAX)}
    .*$
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)

# ============================================================
# HEAD_NOISE (en-tÃªtes tableau Ã  ignorer aprÃ¨s l'ancre)
# ============================================================

P5_HEAD_NOISE_RE_STD = compile_re(
    rf"""
    (?imx)
    ^\s*(
        {ocr_word("DOCUMENTS", OCR_SEP_STD)}\s*{ocr_word("CONCERNES", OCR_SEP_STD)}
      | {ocr_word("PLANS", OCR_SEP_STD)}\s*{ocr_word("CONCERNES", OCR_SEP_STD)}
      | {ocr_word("DOCUMENT", OCR_SEP_STD)}\s*{ocr_word("CONCERNE", OCR_SEP_STD)}
      | {ocr_word("PLAN", OCR_SEP_STD)}\s*{ocr_word("CONCERNE", OCR_SEP_STD)}
    )\b.*$
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)

# ============================================================
# STOP P5
# ============================================================

P5_STOP_VALIDATION_RE_STD = STOP_VALIDATION_BANDEAU_RE_STD

P5_STOP_SECTIONS_RE_STD = compile_re(
    rf"""
    (?imx)
    ^\s*(
        {ocr_word("CAUSES", OCR_SEP_STD)}
      | {ocr_word("ANALYSE", OCR_SEP_STD)}
      | {ocr_word("ACTIONS", OCR_SEP_STD)}
      | {ocr_word("CORRECTIVES", OCR_SEP_STD)}
      | {ocr_word("PREVENTIVES", OCR_SEP_STD)}
      | {ocr_word("DECISION", OCR_SEP_STD)}
      | {ocr_word("SIGNATURE", OCR_SEP_STD)}
      | {ocr_word("VISA", OCR_SEP_STD)}
      | {ocr_word("DATE", OCR_SEP_STD)}
      | {ocr_word("PAR", OCR_SEP_STD)}
      | {ocr_word("NOM", OCR_SEP_STD)}
      | {ocr_word("VALIDATION", OCR_SEP_STD)}
      | {ocr_word("EXECUTION", OCR_SEP_STD)}
      | {ocr_word("ENCADREMENT", OCR_SEP_STD)}
      | {ocr_word("DIRECTION", OCR_SEP_STD)}
      | {ocr_word("MAITRISE", OCR_SEP_STD)}
    )\b.*$
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)

P5_INLINE_STOP_RE_STD = compile_re(
    rf"""
    (?isx)
    \b(
        {ocr_word("ENCADREMENT", OCR_SEP_STD)}
      | {ocr_word("DIRECTION", OCR_SEP_STD)}
      | {ocr_word("MAITRISE", OCR_SEP_STD)}
      | {ocr_word("SIGNATURE", OCR_SEP_STD)}
      | {ocr_word("VALIDATION", OCR_SEP_STD)}
      | {ocr_word("ACTIONS", OCR_SEP_STD)}
    )\b
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.DOTALL,
)

P5_POST_STRIP_RE_STD = compile_re(
    rf"""
    (
        {STOP_REF_ENVOI_EDF_RE.pattern}

      | ^\s*(
            {ocr_word("DOCUMENTS", OCR_SEP_STD)}\s*{ocr_word("CONCERNES", OCR_SEP_STD)}
          | {ocr_word("PLANS", OCR_SEP_STD)}\s*{ocr_word("CONCERNES", OCR_SEP_STD)}
          | {ocr_word("DOCUMENT", OCR_SEP_STD)}\s*{ocr_word("CONCERNE", OCR_SEP_STD)}
          | {ocr_word("PLAN", OCR_SEP_STD)}\s*{ocr_word("CONCERNE", OCR_SEP_STD)}
        )\b.*$

      | ^\s*(
            {ocr_word("CAUSES", OCR_SEP_STD)}
          | {ocr_word("ANALYSE", OCR_SEP_STD)}
          | {ocr_word("ACTIONS", OCR_SEP_STD)}
          | {ocr_word("CORRECTIVES", OCR_SEP_STD)}
          | {ocr_word("PREVENTIVES", OCR_SEP_STD)}
          | {ocr_word("DECISION", OCR_SEP_STD)}
          | {ocr_word("SIGNATURE", OCR_SEP_STD)}
          | {ocr_word("VISA", OCR_SEP_STD)}
          | {ocr_word("DATE", OCR_SEP_STD)}
          | {ocr_word("PAR", OCR_SEP_STD)}
          | {ocr_word("NOM", OCR_SEP_STD)}
          | {ocr_word("VALIDATION", OCR_SEP_STD)}
          | {ocr_word("EXECUTION", OCR_SEP_STD)}
          | {ocr_word("ENCADREMENT", OCR_SEP_STD)}
          | {ocr_word("DIRECTION", OCR_SEP_STD)}
          | {ocr_word("MAITRISE", OCR_SEP_STD)}
        )\b.*$

      | ^\s*(
            {ocr_word("VALIDATION", OCR_SEP_STD)}
          | {ocr_word("ENCADREMENT", OCR_SEP_STD)}
          | {ocr_word("DIRECTION", OCR_SEP_STD)}
          | {ocr_word("MAITRISE", OCR_SEP_STD)}
        )\b.*$
    )
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)



# ============================================================
# VALIDATION P5
# ============================================================

P5_MIN_LENGTH = 10
P5_MIN_LETTER_RATIO = 0.50
P5_MIN_WORD_LEN = 3

