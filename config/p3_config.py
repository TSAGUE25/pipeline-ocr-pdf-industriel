# -*- coding: utf-8 -*-
"""
p3_config.py
============

But :
-----
Configurer la PRIORITÉ P3.

Contexte (terrain) :
--------------------
P3 correspond à un cas où le libellé métier est situé sous une ancre longue,
qui doit être reconnue dans son intégralité (ancre entière obligatoire) :

"Description (avec indication du critère non respecté et rappel de la tolérance)"

Règles CDC :
- l'ancre doit être complète (sinon faux positifs)
- la valeur à extraire est SOUS cette ancre
- ancre pure : pas de capture inline

Corrections appliquées :
-------------------------
{OCR_SEP_STD}* → {OCR_SEP_STD}
(OCR_SEP_STD contient déjà {0,3} — le * cause "multiple repeat")

Ce fichier ne contient QUE :
- paramètres
- regex OCR-friendly
- seuils P3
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
# PARAMÈTRES P3
# ============================================================

P3_NAME = "P3"
P3_DESCRIPTION = "P3 — Description (critère non respecté + tolérance) — ancre entière obligatoire"

P3_FIRST_SENTENCE_ONLY = True
P3_MAX_LINES = 8
P3_MAX_CHARS = 900

# ============================================================
# ANCRE P3 — STRICTE (ancre entière, sans capture inline)
# ============================================================
# On exige la présence de tous les segments sémantiques.
# CORRECTION : {OCR_SEP_STD}* → {OCR_SEP_STD} partout
# (le * après OCR_SEP_STD cause re.error: multiple repeat)

P3_ANCHOR_FULL_RE_STD = compile_re(
    rf"""
    (?imx) ^
    \s*
    D{OCR_SEP_STD}E{OCR_SEP_STD}S{OCR_SEP_STD}C{OCR_SEP_STD}R{OCR_SEP_STD}I{OCR_SEP_STD}P{OCR_SEP_STD}T{OCR_SEP_STD}I{OCR_SEP_STD}O{OCR_SEP_STD}N
    {OCR_SEP_STD}
    \(?{OCR_SEP_STD}
    A{OCR_SEP_STD}V{OCR_SEP_STD}E{OCR_SEP_STD}C
    {OCR_SEP_STD}+
    I{OCR_SEP_STD}N{OCR_SEP_STD}D{OCR_SEP_STD}I{OCR_SEP_STD}C{OCR_SEP_STD}A{OCR_SEP_STD}T{OCR_SEP_STD}I{OCR_SEP_STD}O{OCR_SEP_STD}N
    {OCR_SEP_STD}+
    D{OCR_SEP_STD}U
    {OCR_SEP_STD}+
    C{OCR_SEP_STD}R{OCR_SEP_STD}[I1]{OCR_SEP_STD}T{OCR_SEP_STD}[EÉ3]{OCR_SEP_STD}R{OCR_SEP_STD}[EÉ3]
    {OCR_SEP_STD}+
    N{OCR_SEP_STD}O{OCR_SEP_STD}N
    {OCR_SEP_STD}+
    R{OCR_SEP_STD}E{OCR_SEP_STD}S{OCR_SEP_STD}P{OCR_SEP_STD}E{OCR_SEP_STD}C{OCR_SEP_STD}T{OCR_SEP_STD}[EÉ3]
    {OCR_SEP_STD}+
    E{OCR_SEP_STD}T
    {OCR_SEP_STD}+
    R{OCR_SEP_STD}A{OCR_SEP_STD}P{OCR_SEP_STD}P{OCR_SEP_STD}E{OCR_SEP_STD}L
    {OCR_SEP_STD}+
    D{OCR_SEP_STD}[EÉ3]
    {OCR_SEP_STD}+
    L{OCR_SEP_STD}A
    {OCR_SEP_STD}+
    T{OCR_SEP_STD}O{OCR_SEP_STD}L{OCR_SEP_STD}[EÉ3]{OCR_SEP_STD}R{OCR_SEP_STD}A{OCR_SEP_STD}N{OCR_SEP_STD}C{OCR_SEP_STD}[EÉ3]
    {OCR_SEP_STD}
    \)?{OCR_SEP_STD}
    :?\s*$
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)

# Fallback LAX (uniquement si STD échoue + log + CRS)
P3_ANCHOR_FULL_RE_LAX = compile_re(
    rf"""
    (?imx) ^
    \s*
    {ocr_word("DESCRIPTION", OCR_SEP_LAX)}
    .*?
    {ocr_word("CRITERE", OCR_SEP_LAX)}
    .*?
    {ocr_word("TOLERANCE", OCR_SEP_LAX)}
    .*$
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)

# Alias pour compatibilité avec p3_extractor.py
P3_ANCHOR_RE_STD = P3_ANCHOR_FULL_RE_STD
P3_ANCHOR_RE_LAX = P3_ANCHOR_FULL_RE_LAX

# ============================================================
# STOP P3 (structurels)
# ============================================================

P3_STOP_SECTIONS_RE_STD = compile_re(
    rf"""
    (?imx)
    ^\s*(
        {ocr_word("ANALYSE", OCR_SEP_STD)}
      | {ocr_word("CAUSES", OCR_SEP_STD)}
      | {ocr_word("ACTIONS", OCR_SEP_STD)}
      | {ocr_word("PROPOSITION", OCR_SEP_STD)}
      | {ocr_word("SIGNATURE", OCR_SEP_STD)}
      | {ocr_word("VISA", OCR_SEP_STD)}
      | {ocr_word("DATE", OCR_SEP_STD)}
      | {ocr_word("PAR", OCR_SEP_STD)}
      | {ocr_word("NOM", OCR_SEP_STD)}
      | {ocr_word("ANNEXE", OCR_SEP_STD)}
    )\b.*$
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)

P3_STOP_SECTIONS_RE_LAX = compile_re(
    rf"""
    (?imx)
    ^\s*(
        {ocr_word("ANALYSE", OCR_SEP_LAX)}
      | {ocr_word("CAUSES", OCR_SEP_LAX)}
      | {ocr_word("ACTIONS", OCR_SEP_LAX)}
      | {ocr_word("PROPOSITION", OCR_SEP_LAX)}
      | {ocr_word("SIGNATURE", OCR_SEP_LAX)}
      | {ocr_word("VISA", OCR_SEP_LAX)}
      | {ocr_word("DATE", OCR_SEP_LAX)}
      | {ocr_word("PAR", OCR_SEP_LAX)}
      | {ocr_word("NOM", OCR_SEP_LAX)}
      | {ocr_word("ANNEXE", OCR_SEP_LAX)}
    )\b.*$
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)

# Post-cleaner P3
P3_POST_STRIP_RE_STD = P3_STOP_SECTIONS_RE_STD

# ============================================================
# VALIDATION P3
# ============================================================

P3_MIN_LENGTH = 10
P3_MIN_LETTER_RATIO = 0.50
P3_MIN_WORD_LEN = 3
