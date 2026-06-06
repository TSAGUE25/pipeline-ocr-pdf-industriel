# -*- coding: utf-8 -*-
"""
utils/validation.py — Validation CRS du libellé extrait
Version: V7.1 — 2026-04-09
Correction : STOP_INLINE_TEL_RE supprimé (confondait n°28-29-30 avec téléphone)
"""

import re
from typing import Tuple

from config.p1_config import (
    CRS_MIN_LENGTH,
    CRS_MIN_LETTERS,
    CRS_MIN_LETTER_RATIO,
    STOP_INLINE_EMAIL_RE,
    STOP_INLINE_URL_RE,
    STOP_INLINE_DATE_RE,
)

# Regex date isolée (ligne entière = date)
_DATE_ALONE_RE = re.compile(
    r"""(?ix)
    ^\s*
    (?:\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}
    |\d{4}[/\-.]\d{1,2}[/\-.]\d{1,2})
    \s*$
    """,
)

# Stops résiduels administratifs EDF
_ADMIN_STOP_RE = re.compile(
    r"""\b(?:CANAUX|CANAL|ENVOI)\b""",
    re.IGNORECASE,
)


def validate_label(text: str) -> Tuple[bool, str]:
    """
    Valide un libellé selon les critères CRS (Cohérence / Ratio / Substance).

    Retourne (is_valid: bool, reason: str).

    Critères :
      1. Longueur utile (alphanumérique) >= CRS_MIN_LENGTH
      2. Nombre de lettres >= CRS_MIN_LETTERS
      3. Ratio lettres / (lettres + symboles) >= CRS_MIN_LETTER_RATIO
      4. Pas une date seule
      5. Pas d'email / URL résiduel  (TEL supprimé — faux positifs sur n°XX-XX-XX)
      6. Pas de stop administratif résiduel
    """
    if not text:
        return False, "EMPTY"

    cleaned = text.strip(" -;:|/\\")
    if not cleaned:
        return False, "EMPTY_AFTER_STRIP"

    # 1. Longueur utile
    useful = len(re.sub(r"[^A-Za-z0-9\u00C0-\u024F]+", "", cleaned))
    if useful < CRS_MIN_LENGTH:
        return False, "TOO_SHORT"

    # 2. Nombre de lettres
    letters = len(re.findall(r"[A-Za-z\u00C0-\u024F]", cleaned))
    if letters < CRS_MIN_LETTERS:
        return False, "NOT_ENOUGH_LETTERS"

    # 3. Ratio lettres / symboles
    symbols = len(re.findall(r"[^A-Za-z\u00C0-\u024F0-9\s]", cleaned))
    ratio = letters / max(1, letters + symbols)
    if ratio < CRS_MIN_LETTER_RATIO:
        return False, "LETTER_RATIO_LOW"

    # 4. Pas une date seule
    if _DATE_ALONE_RE.match(cleaned):
        return False, "DATE_ONLY"

    # 5. Stops inline résiduels (TEL supprimé volontairement)
    for rx in (STOP_INLINE_EMAIL_RE, STOP_INLINE_URL_RE, STOP_INLINE_DATE_RE):
        if rx.search(cleaned):
            return False, "INLINE_STOP_RESIDUAL"

    # 6. Stop administratif résiduel
    if _ADMIN_STOP_RE.search(cleaned):
        return False, "ADMIN_STOP_RESIDUAL"

    return True, "CRS_OK"
