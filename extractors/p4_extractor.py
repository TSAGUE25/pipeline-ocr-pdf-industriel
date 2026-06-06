# -*- coding: utf-8 -*-
"""
p4_extractor.py
===============
Extracteur P4 : OBJET / DESCRIPTION DE LA DEMANDE D’ADAPTATION

Logique :
- ancre de rubrique
- même ligne si valeur présente
- sinon 1 à 3 lignes suivantes
- première phrase utile
- stops documentaires stricts
"""

from __future__ import annotations

import os
import re
import unicodedata
from typing import List, Optional, Tuple

from extractors.base_extractor import BaseExtractor, ExtractResult


P4_PRIORITY = "P4"
P4_MAX_LINES_AFTER = 3
P4_SCAN_LIMIT_AFTER = 12
P4_MIN_USEFUL_LEN = 10
P4_MIN_LETTERS = 8
P4_MIN_LETTER_RATIO = 0.50
P4_MIN_SENTENCE_CUT_POS = 15

OCR_SEP = r"[\s\._,'’:\-\|\/\\\(\)\[\]\{\}\*\+\~]{0,3}"


def normalize_basic(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\u00A0", " ")
    text = "".join(ch for ch in text if ch.isprintable() or ch == "\n")
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s*\n\s*", "\n", text)
    return text.strip()


RE_P4_HEADER_STRICT = re.compile(
    rf"""(?ix)
    ^\s*
    O{OCR_SEP}B?J{OCR_SEP}E{OCR_SEP}T
    {OCR_SEP}(?:/|\\|\-|:)?{OCR_SEP}
    D{OCR_SEP}[EÉ3]{OCR_SEP}S{OCR_SEP}C{OCR_SEP}R{OCR_SEP}[I1L!\|]{OCR_SEP}P{OCR_SEP}[T7]{OCR_SEP}[I1L!\|]{OCR_SEP}[O0Q]{OCR_SEP}N
    {OCR_SEP}
    D{OCR_SEP}[EÉ3]
    {OCR_SEP}
    L{OCR_SEP}A
    {OCR_SEP}
    D{OCR_SEP}[EÉ3]{OCR_SEP}M{OCR_SEP}A{OCR_SEP}N{OCR_SEP}D{OCR_SEP}[EÉ3]
    {OCR_SEP}
    D['’` ]?
    {OCR_SEP}
    A{OCR_SEP}D{OCR_SEP}A{OCR_SEP}P{OCR_SEP}[T7]{OCR_SEP}A{OCR_SEP}[T7]{OCR_SEP}[I1L!\|]{OCR_SEP}[O0Q]{OCR_SEP}N
    """,
    re.IGNORECASE | re.VERBOSE,
)

RE_P4_HEADER_TOL = re.compile(
    r"""(?ix)
    ^\s*
    OBJ.*?
    DESCR.*?
    DEMANDE.*?
    ADAPT
    """,
    re.IGNORECASE | re.VERBOSE,
)

RE_P4_NOISE = re.compile(
    rf"""(?ix)
    ^\s*
    (
        CROQUIS
        |PHOTOS?
        |VOIR{OCR_SEP}ANNEXE
        |RE[CÇ]U[EÉ]?{OCR_SEP}LE
        |TAMPON
        |DELAI
        |DOCUMENT{OCR_SEP}DE{OCR_SEP}REF
        |PAGE\b
    )
    """,
    re.IGNORECASE | re.VERBOSE,
)

RE_P4_STOP = re.compile(
    rf"""(?ix)
    ^\s*
    (
        DEMANDEUR
        |ANALYSE
        |CAUSES?
        |PROPOSITION
        |SOLUTIONS?
        |PLANS?.*DOCUMENTS?.*APPLICABLES?
        |DATE
        |SIGNATURES?
    )
    \b
    """,
    re.IGNORECASE | re.VERBOSE,
)

RE_P4_STOP_ADMIN = re.compile(
    rf"""(?ix)
    \b
    (
        ENVOI
        |CANAUX
        |CANAL
    )
    \b
    """,
    re.IGNORECASE | re.VERBOSE,
)

RE_EMAIL = re.compile(r"(?i)\b[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}\b")
RE_URL = re.compile(r"(?i)\b(?:https?:\/\/|www\.)\S+\b")
RE_PHONE = re.compile(r"""(?x)\b(?:t[eé]l|fax|portable|mobile)?[\s:.\-]*(?:\+?\d[\d\s.\-]{6,})\b""")
RE_DATE_ADMIN = re.compile(
    r"""(?ix)
    \bDATE\b[\s:.\-]*
    (?:
        \d{1,2}[\/\-.]\d{1,2}[\/\-.]\d{2,4}
        |
        \d{4}[\/\-.]\d{1,2}[\/\-.]\d{1,2}
    )
    """
)
RE_DATE_ALONE = re.compile(
    r"""(?ix)
    ^\s*
    (?:
        \d{1,2}[\/\-.]\d{1,2}[\/\-.]\d{2,4}
        |
        \d{4}[\/\-.]\d{1,2}[\/\-.]\d{1,2}
    )
    \s*$
    """
)
RE_PURE_NOISE = re.compile(r"(?i)^(?:l{3,}|0{3,}|#+|[-–—_ ]{3,}|[/\\|]+)$")


def split_clean_lines(page_text: str) -> List[str]:
    text = normalize_basic(page_text)
    if not text:
        return []
    lines = [ln.rstrip() for ln in text.splitlines()]
    return [ln for ln in lines if ln.strip()]


def useful_len(text: str) -> int:
    return len(re.sub(r"[^A-Za-z0-9À-ÖØ-öø-ÿ]+", "", text or ""))


def is_noise_line(line: str) -> bool:
    if not line:
        return True
    if RE_PURE_NOISE.search(line.strip()):
        return True
    stripped = re.sub(r"[\W_]+", "", line, flags=re.UNICODE)
    return len(stripped) < 1


def clean_final(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\u00ad", "")
    text = re.sub(r"[\x00-\x1f]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" -;:|/\\")
    return text


def strip_header_same_line(line: str) -> str:
    parts = re.split(r"[:;]", line, maxsplit=1)
    if len(parts) == 2:
        return parts[1].strip()

    m = RE_P4_HEADER_STRICT.search(line)
    if m:
        rest = line[m.end():].strip()
        rest = re.sub(r"^[\s\-\|\/\)\]\}]+", "", rest).strip()
        return rest
    return ""


def find_p4_header(lines: List[str]) -> Tuple[Optional[int], str]:
    for i, line in enumerate(lines):
        if RE_P4_HEADER_STRICT.search(line):
            return i, "STRICT_HEADER"
    for i, line in enumerate(lines):
        if RE_P4_HEADER_TOL.search(line):
            return i, "TOL_HEADER"
    return None, "NO_HEADER"


def is_stop_line(line: str) -> bool:
    return bool(RE_P4_STOP.search(line) or RE_P4_STOP_ADMIN.search(line))


def has_inline_stop(text: str) -> bool:
    return any([
        bool(RE_EMAIL.search(text or "")),
        bool(RE_URL.search(text or "")),
        bool(RE_PHONE.search(text or "")),
        bool(RE_DATE_ADMIN.search(text or "")),
    ])


def cut_before_inline_stop(text: str) -> str:
    matches = []
    for rx in (RE_EMAIL, RE_URL, RE_PHONE, RE_DATE_ADMIN):
        m = rx.search(text or "")
        if m:
            matches.append(m.start())
    if not matches:
        return text
    return text[:min(matches)].rstrip()


def first_sentence(text: str, max_len: int = 400) -> str:
    text = normalize_basic(text)
    if not text:
        return ""

    flat = " ".join([ln.strip() for ln in text.splitlines() if ln.strip()]).strip()

    for m in re.finditer(r"[.!?]", flat):
        pos = m.start()
        if pos < P4_MIN_SENTENCE_CUT_POS:
            continue
        prev_char = flat[pos - 1] if pos > 0 else ""
        next_char = flat[pos + 1] if pos + 1 < len(flat) else ""
        if prev_char.isdigit() and next_char.isdigit():
            continue
        return flat[:pos + 1].strip()[:max_len]

    return flat[:max_len].strip()


def collect_after_header(lines: List[str], start_idx: int) -> Tuple[str, str, List[str]]:
    collected = []
    mode = "NO_CONTENT"
    end = min(len(lines), start_idx + 1 + P4_SCAN_LIMIT_AFTER)

    for j in range(start_idx + 1, end):
        line = (lines[j] or "").strip()
        if not line:
            continue
        if is_stop_line(line):
            mode = "STOP_LINE"
            break
        if RE_P4_NOISE.search(line):
            continue
        if is_noise_line(line):
            continue

        collected.append(line)
        if len(collected) >= P4_MAX_LINES_AFTER:
            mode = "MAX_LINES"
            break

    if collected and mode == "NO_CONTENT":
        mode = "LINES_COLLECTED"

    return "\n".join(collected), mode, collected


def validate_crs(text: str) -> Tuple[bool, str]:
    cleaned = clean_final(text)
    if not cleaned:
        return False, "EMPTY"
    if useful_len(cleaned) < P4_MIN_USEFUL_LEN:
        return False, "TOO_SHORT"
    letters = len(re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ]", cleaned))
    if letters < P4_MIN_LETTERS:
        return False, "NOT_ENOUGH_LETTERS"
    symbols = len(re.findall(r"[^A-Za-zÀ-ÖØ-öø-ÿ0-9\s]", cleaned))
    ratio = letters / max(1, letters + symbols)
    if ratio < P4_MIN_LETTER_RATIO:
        return False, "LETTER_RATIO_LOW"
    if RE_DATE_ALONE.match(cleaned):
        return False, "DATE_ONLY"
    if has_inline_stop(cleaned):
        return False, "INLINE_STOP_RESIDUAL"
    if RE_P4_STOP_ADMIN.search(cleaned):
        return False, "ADMIN_STOP_RESIDUAL"
    return True, "CRS_OK"


class P4Extractor(BaseExtractor):
    name = "P4"

    def extract(self, *, lines: List[str], full_text: str, pdf_path: str, logger=None) -> ExtractResult:
        file_name = os.path.basename(pdf_path)
        source_lines = lines if lines else split_clean_lines(full_text)

        fail = ExtractResult(
            pdf_path=pdf_path,
            file_name=file_name,
            priority="P4",
            label="",
            ok=False,
            reason="NO_HEADER",
            anchor_hit=None,
            stop_hit=None,
            debug=None,
        )

        if not source_lines:
            fail.reason = "P4_EMPTY_TEXT"
            return fail

        header_idx, header_mode = find_p4_header(source_lines)
        if header_idx is None:
            fail.reason = "NO_HEADER"
            fail.debug = {"header_mode": header_mode}
            return fail

        header_line = source_lines[header_idx]

        same_line_rest = strip_header_same_line(header_line)
        if same_line_rest:
            same_line_rest = cut_before_inline_stop(same_line_rest)
            same_line_sentence = clean_final(first_sentence(same_line_rest))
            valid, crs_reason = validate_crs(same_line_sentence)
            if valid:
                return ExtractResult(
                    pdf_path=pdf_path,
                    file_name=file_name,
                    priority="P4",
                    label=same_line_sentence,
                    ok=True,
                    reason=None,
                    anchor_hit=header_mode,
                    stop_hit="HEADER_SAME_LINE",
                    debug={"crs": crs_reason},
                )

        block_text, collect_mode, kept_lines = collect_after_header(source_lines, header_idx)
        if not block_text.strip():
            fail.reason = "EMPTY_BLOCK"
            fail.anchor_hit = header_mode
            fail.debug = {"collect_mode": collect_mode, "kept_lines": kept_lines}
            return fail

        block_text = cut_before_inline_stop(block_text)
        candidate = clean_final(first_sentence(block_text))
        valid, crs_reason = validate_crs(candidate)
        if valid:
            return ExtractResult(
                pdf_path=pdf_path,
                file_name=file_name,
                priority="P4",
                label=candidate,
                ok=True,
                reason=None,
                anchor_hit=header_mode,
                stop_hit=collect_mode,
                debug={"kept_lines": kept_lines, "crs": crs_reason},
            )

        fail.reason = "CRS_INVALID"
        fail.anchor_hit = header_mode
        fail.stop_hit = collect_mode
        fail.debug = {"candidate": candidate, "kept_lines": kept_lines, "crs": crs_reason}
        return fail
