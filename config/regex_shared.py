# -*- coding: utf-8 -*-
from __future__ import annotations
import re

# =====================================================
# 1) Classe OCR (briques OCR-friendly)
# =====================================================
OCR_SEP_CLASS = r"[\s\._,'':\-\|\/\(\)\[\]\{\}\*\+\~]"
OCR_SEP_STD   = rf"{OCR_SEP_CLASS}{{0,3}}"
OCR_SEP_LOOSE = rf"{OCR_SEP_CLASS}{{0,12}}"
OCR_SEP       = rf"{OCR_SEP_CLASS}*"
OCR_SEP_LAX   = OCR_SEP_LOOSE  # alias utilisé partout


def compile_re(pattern: str, flags: int = 0) -> re.Pattern:
    return re.compile(pattern, flags)


def ocr_word(word: str, sep: str = None) -> str:
    if sep is None:
        sep = OCR_SEP_STD
    if not word:
        return ""
    return sep.join(map(re.escape, word))


# =====================================================
# 2) Regex de nettoyage
# =====================================================
INVISIBLE_CHARS_RE    = re.compile(r"[\u200B-\u200F\u202A-\u202E\u2060\uFEFF]")
MULTISPACE_RE         = re.compile(r"[ \t]+")
MULTINEWLINE_RE       = re.compile(r"\n{2,}")
LEADING_JUNK_RE       = re.compile(r"^[\s\-\_\|]+")
SPACE_AROUND_PUNCT_RE = re.compile(r"\s*([,;:.])\s*")
EMPTYISH_LINE_RE      = re.compile(r"^[\s\|\-\_]*$")

# =====================================================
# 3) STOP EDF absolu (haut du document)
# =====================================================
STOP_REF_ENVOI_EDF_PATTERN = (
    rf"R{OCR_SEP}E{OCR_SEP}F{OCR_SEP}"
    rf"(?:\.|,)?{OCR_SEP}"
    rf"E{OCR_SEP}N{OCR_SEP}V{OCR_SEP}O{OCR_SEP}I{OCR_SEP}"
    rf"V{OCR_SEP}E{OCR_SEP}R{OCR_SEP}S{OCR_SEP}"
    rf"E{OCR_SEP}D{OCR_SEP}F{OCR_SEP}.*?"
    rf"N{OCR_SEP}°?{OCR_SEP}"
    rf"D{OCR_SEP}E{OCR_SEP}"
    rf"C{OCR_SEP}A{OCR_SEP}N{OCR_SEP}A{OCR_SEP}U{OCR_SEP}X"
)
STOP_REF_ENVOI_EDF_RE = re.compile(STOP_REF_ENVOI_EDF_PATTERN, re.IGNORECASE)

# =====================================================
# 4) STOP bandeaux validation (P5)
# =====================================================
STOP_VALIDATION_BANDEAU_RE_STD = compile_re(
    rf"""
    (?imx)
    ^\s*(
        {ocr_word("VALIDATION", OCR_SEP_STD)}
      | {ocr_word("ENCADREMENT", OCR_SEP_STD)}
      | {ocr_word("DIRECTION", OCR_SEP_STD)}
      | {ocr_word("MAITRISE", OCR_SEP_STD)}
    )\b.*$
    """,
    flags=re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)

__all__ = [
    "OCR_SEP_CLASS", "OCR_SEP_STD", "OCR_SEP_LOOSE", "OCR_SEP", "OCR_SEP_LAX",
    "compile_re", "ocr_word",
    "INVISIBLE_CHARS_RE", "MULTISPACE_RE", "MULTINEWLINE_RE",
    "LEADING_JUNK_RE", "SPACE_AROUND_PUNCT_RE", "EMPTYISH_LINE_RE",
    "STOP_REF_ENVOI_EDF_PATTERN", "STOP_REF_ENVOI_EDF_RE",
    "STOP_VALIDATION_BANDEAU_RE_STD",
]
