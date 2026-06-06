from __future__ import annotations

import os
import re
import unicodedata
from typing import Dict, List, Optional, Tuple

from extractors.base_extractor import BaseExtractor, ExtractResult


P3_PRIORITY = "P3"
P3_MAX_LINES_AFTER = 3
P3_SCAN_LIMIT_AFTER = 12
P3_MIN_USEFUL_LEN = 10
P3_MIN_LETTERS = 8
P3_MIN_LETTER_RATIO = 0.50
P3_MIN_SENTENCE_CUT_POS = 15

_TRANS_OCR = str.maketrans({
    "0": "o", "1": "l", "|": "l", "!": "l",
    "5": "s", "3": "e", "4": "a", "7": "t",
    "$": "s", "§": "s",
})

OCR_SEP = r"[\s\._,'':\-\|\/\(\)\[\]\{\}\*\+\~]{0,3}"


def strip_accents(text: str) -> str:
    text = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in text if unicodedata.category(ch) != "Mn")


def normalize_basic(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\u00A0", " ")
    text = "".join(ch for ch in text if ch.isprintable() or ch == "\n")
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s*\n\s*", "\n", text)
    return text.strip()


RE_P3_HEADER_STRICT = re.compile(
    rf"""(?ix)
    ^\s*
    D[EÉ3]S{OCR_SEP}C{OCR_SEP}R{OCR_SEP}[I1L!\|]{OCR_SEP}P{OCR_SEP}[T7]{OCR_SEP}[I1L!\|]{OCR_SEP}[O0Q]{OCR_SEP}N
    {OCR_SEP}
    D[EÉ3]
    {OCR_SEP}
    L[''` ]?
    {OCR_SEP}
    [EÉ3]?C{OCR_SEP}A{OCR_SEP}R{OCR_SEP}[T7]
    """,
    re.IGNORECASE | re.VERBOSE,
)

RE_P3_HEADER_TOL = re.compile(
    rf"""(?ix)
    ^\s*
    D[EÉ3][S5\$].*?C.*?R.*?[I1L!\|].*?P.*?[T7].*?[I1L!\|].*?[O0Q].*?N
    .*?
    D[EÉ3]
    .*?
    L[''` ]?
    .*?
    [EÉ3]?C.*?A.*?R.*?[T7]
    """,
    re.IGNORECASE | re.VERBOSE,
)

RE_P3_HEADER_ENRICHED = re.compile(
    rf"""(?ix)
    ^\s*
    .*?(?:DESCRIPT|DESCRIPTI0N|DESCRIPTON|DESCRlPTION)
    .*?
    (?:\(|:|avec)
    .*?
    (?:indic|crit|toler|tol[eé]r)
    """,
    re.IGNORECASE | re.VERBOSE,
)

RE_P3_STOP = re.compile(
    rf"""(?ix)
    ^\s*
    (
        EXECUTION
        |S{OCR_SEP}/?{OCR_SEP}TRAITANTS?
        |ANALYSE
        |ANALYSE{OCR_SEP}DES{OCR_SEP}CAUSES
        |CAUSES?
        |PROPOSITION
        |ACTIONS?
        |DATE
        |SIGNATURES?
        |RESPONSABLE
    )
    \b
    """,
    re.IGNORECASE | re.VERBOSE,
)

RE_P3_NOISE = re.compile(
    rf"""(?ix)
    ^\s*
    (
        VOIR{OCR_SEP}ANNEXE
        |PLAN{OCR_SEP}N
        |CROQUIS
        |PHOTOS?
        |DOCUMENT{OCR_SEP}DE{OCR_SEP}REF
        |PAGE\b
    )
    """,
    re.IGNORECASE | re.VERBOSE,
)

# NOTE: "EDF" retiré de STOP_ADMIN — présent dans quasi tous les docs EDF
RE_P3_STOP_ADMIN = re.compile(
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
RE_DATE_ADMIN = re.compile(r"""(?ix)\bDATE\b[\s:.\-]*(?:\d{1,2}[\/\-.]\d{1,2}[\/\-.]\d{2,4}|\d{4}[\/\-.]\d{1,2}[\/\-.]\d{1,2})""")
RE_DATE_ALONE = re.compile(r"""(?ix)^\s*(?:\d{1,2}[\/\-.]\d{1,2}[\/\-.]\d{2,4}|\d{4}[\/\-.]\d{1,2}[\/\-.]\d{1,2})\s*$""")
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
    return ""


def find_p3_header(lines: List[str]) -> Tuple[Optional[int], str]:
    for i, line in enumerate(lines):
        if RE_P3_HEADER_STRICT.search(line):
            return i, "STRICT_HEADER"
    for i, line in enumerate(lines):
        if RE_P3_HEADER_TOL.search(line):
            return i, "TOL_HEADER"
    for i, line in enumerate(lines):
        if RE_P3_HEADER_ENRICHED.search(line):
            return i, "ENRICHED_HEADER"
    return None, "NO_HEADER"


def is_stop_line(line: str) -> bool:
    return bool(RE_P3_STOP.search(line) or RE_P3_STOP_ADMIN.search(line))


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
        if pos < P3_MIN_SENTENCE_CUT_POS:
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
    end = min(len(lines), start_idx + 1 + P3_SCAN_LIMIT_AFTER)
    for j in range(start_idx + 1, end):
        line = (lines[j] or "").strip()
        if not line:
            continue
        if is_stop_line(line):
            mode = "STOP_LINE"
            break
        if RE_P3_NOISE.search(line):
            continue
        if is_noise_line(line):
            continue
        collected.append(line)
        if len(collected) >= P3_MAX_LINES_AFTER:
            mode = "MAX_LINES"
            break
    if collected and mode == "NO_CONTENT":
        mode = "LINES_COLLECTED"
    return "\n".join(collected), mode, collected


def validate_crs(text: str) -> Tuple[bool, str]:
    cleaned = clean_final(text)
    if not cleaned:
        return False, "EMPTY"
    if useful_len(cleaned) < P3_MIN_USEFUL_LEN:
        return False, "TOO_SHORT"
    letters = len(re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ]", cleaned))
    if letters < P3_MIN_LETTERS:
        return False, "NOT_ENOUGH_LETTERS"
    symbols = len(re.findall(r"[^A-Za-zÀ-ÖØ-öø-ÿ0-9\s]", cleaned))
    ratio = letters / max(1, letters + symbols)
    if ratio < P3_MIN_LETTER_RATIO:
        return False, "LETTER_RATIO_LOW"
    if RE_DATE_ALONE.match(cleaned):
        return False, "DATE_ONLY"
    if has_inline_stop(cleaned):
        return False, "INLINE_STOP_RESIDUAL"
    if RE_P3_STOP_ADMIN.search(cleaned):
        return False, "ADMIN_STOP_RESIDUAL"
    return True, "CRS_OK"


class P3Extractor(BaseExtractor):
    name = "P3"

    def extract(self, *, lines: List[str], full_text: str, pdf_path: str, logger=None) -> ExtractResult:
        file_name = os.path.basename(pdf_path)
        source_lines = lines if lines else split_clean_lines(full_text)

        fail = ExtractResult(
            pdf_path=pdf_path, file_name=file_name, priority="P3",
            label="", ok=False, reason="NO_HEADER",
            anchor_hit=None, stop_hit=None, debug=None,
        )

        if not source_lines:
            fail.reason = "P3_EMPTY_TEXT"
            return fail

        header_idx, header_mode = find_p3_header(source_lines)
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
                    pdf_path=pdf_path, file_name=file_name, priority="P3",
                    label=same_line_sentence, ok=True, reason=None,
                    anchor_hit=header_mode, stop_hit="HEADER_SAME_LINE",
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
                pdf_path=pdf_path, file_name=file_name, priority="P3",
                label=candidate, ok=True, reason=None,
                anchor_hit=header_mode, stop_hit=collect_mode,
                debug={"kept_lines": kept_lines, "crs": crs_reason},
            )

        fail.reason = "CRS_INVALID"
        fail.anchor_hit = header_mode
        fail.stop_hit = collect_mode
        fail.debug = {"candidate": candidate, "kept_lines": kept_lines, "crs": crs_reason}
        return fail
