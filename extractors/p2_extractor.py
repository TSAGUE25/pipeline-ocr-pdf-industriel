# -*- coding: utf-8 -*-
"""
p2_extractor.py
===============
Extracteur P2 : détection de la phrase-signature Flamanville POE TCE.

Règle métier :
- P2 ne fait pas une extraction libre.
- P2 reconnaît une phrase-signature OCR-bruitée.
- Si détectée, il retourne TOUJOURS la phrase canonique.
"""

from __future__ import annotations

import os
import re
import unicodedata
from difflib import SequenceMatcher
from typing import Dict, List, Tuple

from extractors.base_extractor import BaseExtractor, ExtractResult


P2_CANONICAL = "Réalisation des superstructures du POE TCE de la tranche 3 du CNPE Flamanville"

P2_MIN_RATIO = 0.60
P2_MIN_BLOCKS = 4
P2_REQUIRE_FLAMANVILLE = True
P2_CORE_MIN = 2
P2_TOP_MAX_LINES = 40
P2_SANDWICH_MAX_WINDOW = 30
P2_MIN_CAND_LEN = 20

_TRANS_OCR = str.maketrans({
    "0": "o",
    "1": "l",
    "|": "l",
    "!": "l",
    "5": "s",
    "3": "e",
    "4": "a",
    "7": "t",
    "$": "s",
    "§": "s",
})

OCR_SEP = r"[\s\._,'’:\-\|\/\(\)\[\]\{\}\*\+\~]{0,3}"


def strip_accents(text: str) -> str:
    text = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in text if unicodedata.category(ch) != "Mn")


def normalize_ocr(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\u00A0", " ").replace("\r", "\n")
    text = strip_accents(text)
    text = text.lower().translate(_TRANS_OCR)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


P2_CANON_NORM = normalize_ocr(P2_CANONICAL)



def ocr_word_pattern(word: str) -> str:
    """
    Construit un motif OCR-tolérant lettre par lettre.
    Utilise OCR_SEP.join() pour éviter le bug de .rstrip(OCR_SEP)
    qui mutile les groupes d'alternance finaux.
    """
    mapping = {
        "e": r"(?:e|é|è|ê|3)",
        "a": r"(?:a|4)",
        "i": r"(?:i|l|1|\|)",
        "o": r"(?:o|0|q)",
        "s": r"(?:s|5|\$)",
        "t": r"(?:t|7)",
        "l": r"(?:l|i|1|\|)",
        "b": r"(?:b|8)",
    }
    parts: List[str] = []
    for ch in word.lower():
        parts.append(mapping.get(ch, re.escape(ch)))
    return OCR_SEP.join(parts)


RE_P2_REALISATION = re.compile(rf"(?ix)\b{ocr_word_pattern('realisation')}\b")
RE_P2_SUPERSTRUCTURES = re.compile(rf"(?ix)\b{ocr_word_pattern('superstructures')}\b")
RE_P2_POE = re.compile(rf"(?ix)\b{ocr_word_pattern('poe')}\b")
RE_P2_TCE = re.compile(rf"(?ix)\b{ocr_word_pattern('tce')}\b")
RE_P2_TRANCHE = re.compile(rf"(?ix)\b{ocr_word_pattern('tranche')}\b")
RE_P2_CNPE = re.compile(rf"(?ix)\b{ocr_word_pattern('cnpe')}\b")
RE_P2_FLAMANVILLE = re.compile(rf"(?ix)\b{ocr_word_pattern('flamanville')}\b")

P2_BLOCKS = {
    "REALISATION": RE_P2_REALISATION,
    "SUPERSTRUCTURES": RE_P2_SUPERSTRUCTURES,
    "POE": RE_P2_POE,
    "TCE": RE_P2_TCE,
    "TRANCHE": RE_P2_TRANCHE,
    "CNPE": RE_P2_CNPE,
    "FLAMANVILLE": RE_P2_FLAMANVILLE,
}

RE_P2_STRICT = re.compile(
    rf"""(?ix)
    {ocr_word_pattern('realisation')}
    .{{0,20}}
    {ocr_word_pattern('superstructures')}
    .{{0,40}}
    {ocr_word_pattern('poe')}
    .{{0,12}}
    {ocr_word_pattern('tce')}
    .{{0,40}}
    {ocr_word_pattern('tranche')}
    .{{0,12}}
    3
    .{{0,40}}
    {ocr_word_pattern('cnpe')}
    .{{0,40}}
    {ocr_word_pattern('flamanville')}
    """
)

RE_P2_TOP = re.compile(
    rf"(?ix)\b(?:"
    rf"{ocr_word_pattern('marche')}"
    rf"|{ocr_word_pattern('ouvrage')}"
    rf"|{ocr_word_pattern('eiffage')}"
    rf"|{ocr_word_pattern('cnpe')}"
    rf"|{ocr_word_pattern('flamanville')}"
    rf")\b"
)

RE_P2_BOTTOM = re.compile(
    rf"(?ix)\b(?:"
    rf"{ocr_word_pattern('fiche')}"
    rf"|{ocr_word_pattern('indice')}"
    rf"|{ocr_word_pattern('description')}"
    rf"|{ocr_word_pattern('nature')}"
    rf")\b"
)

RE_P2_PURE_NOISE = re.compile(r"(?i)^(?:l{3,}|0{3,}|#+|[-–—_ ]{3,})$")


def split_clean_lines(text: str) -> List[str]:
    if not text:
        return []
    lines = [ln.strip() for ln in text.splitlines()]
    return [ln for ln in lines if ln]


def is_noise_line(line: str) -> bool:
    norm = normalize_ocr(line)
    if not norm:
        return True
    return bool(RE_P2_PURE_NOISE.search(norm))


def p2_hits_map(text_norm: str) -> Dict[str, bool]:
    return {name: bool(rx.search(text_norm)) for name, rx in P2_BLOCKS.items()}


def p2_blocks_count(hits: Dict[str, bool]) -> int:
    return sum(1 for v in hits.values() if v)


def p2_ratio(text_norm: str) -> float:
    return SequenceMatcher(None, text_norm, P2_CANON_NORM).ratio()


def p2_guard_ok(hits: Dict[str, bool], text_norm: str) -> bool:
    if P2_REQUIRE_FLAMANVILLE and not hits.get("FLAMANVILLE", False):
        return False
    if p2_blocks_count(hits) < P2_MIN_BLOCKS:
        return False
    core = sum(1 for k in ("POE", "TCE", "CNPE") if hits.get(k, False))
    if core < P2_CORE_MIN:
        return False
    if "3" not in text_norm:
        return False
    return True


def score_candidate(candidate: str) -> Tuple[bool, float, Dict[str, bool], str]:
    cand_norm = normalize_ocr(candidate)
    if len(cand_norm) < P2_MIN_CAND_LEN:
        return False, 0.0, {}, cand_norm
    hits = p2_hits_map(cand_norm)
    ratio = p2_ratio(cand_norm)
    ok = p2_guard_ok(hits, cand_norm) and ratio >= P2_MIN_RATIO
    return ok, ratio, hits, cand_norm


def scan_candidates(lines: List[str]) -> Tuple[bool, Dict[str, object]]:
    best_ratio = 0.0
    best_candidate = ""
    best_hits: Dict[str, bool] = {}
    best_mode = ""

    for i, line in enumerate(lines):
        if is_noise_line(line):
            continue

        candidates = [("LINE", line)]
        if i + 1 < len(lines):
            candidates.append(("LINE_PLUS_1", f"{line} {lines[i + 1]}".strip()))

        for mode, cand in candidates:
            if RE_P2_STRICT.search(cand):
                return True, {
                    "method": "STRICT_REGEX",
                    "best_ratio": 1.0,
                    "best_candidate": cand,
                    "hits": p2_hits_map(normalize_ocr(cand)),
                    "mode": mode,
                }

            ok, ratio, hits, _ = score_candidate(cand)
            if ratio > best_ratio:
                best_ratio = ratio
                best_candidate = cand
                best_hits = hits
                best_mode = mode

            if ok:
                return True, {
                    "method": "BLOCKS_PLUS_FUZZY",
                    "best_ratio": ratio,
                    "best_candidate": cand,
                    "hits": hits,
                    "mode": mode,
                }

    return False, {
        "method": "NO_MATCH",
        "best_ratio": best_ratio,
        "best_candidate": best_candidate,
        "hits": best_hits,
        "mode": best_mode,
    }


def find_sandwich_bounds(lines: List[str]) -> Tuple[int, int]:
    norm_lines = [normalize_ocr(ln) for ln in lines]
    top_idx = None
    bottom_idx = None

    for i, nln in enumerate(norm_lines[:200]):
        if top_idx is None and RE_P2_TOP.search(nln):
            top_idx = i
            continue
        if top_idx is not None and RE_P2_BOTTOM.search(nln):
            bottom_idx = i
            break

    if top_idx is None:
        top_idx = 0

    if bottom_idx is None or bottom_idx <= top_idx:
        bottom_idx = min(len(lines) - 1, top_idx + P2_SANDWICH_MAX_WINDOW)

    return top_idx, bottom_idx


class P2Extractor(BaseExtractor):
    name = "P2"

    def extract(self, *, lines: List[str], full_text: str, pdf_path: str, logger=None) -> ExtractResult:
        file_name = os.path.basename(pdf_path)

        fail = ExtractResult(
            pdf_path=pdf_path,
            file_name=file_name,
            priority="P2",
            label="",
            ok=False,
            reason="P2_NOT_FOUND",
            anchor_hit=None,
            stop_hit=None,
            debug=None,
        )

        source_lines = lines if lines else split_clean_lines(full_text)
        if not source_lines:
            fail.reason = "P2_EMPTY_TEXT"
            return fail

        # 1) zone haute
        top_lines = source_lines[: min(len(source_lines), P2_TOP_MAX_LINES)]
        found, dbg = scan_candidates(top_lines)
        if found:
            if logger:
                logger.debug(f"[P2] {file_name}: match TOP_ZONE via {dbg.get('method')}")
            return ExtractResult(
                pdf_path=pdf_path,
                file_name=file_name,
                priority="P2",
                label=P2_CANONICAL,
                ok=True,
                reason=None,
                anchor_hit="P2_SIGNATURE",
                stop_hit="TOP_ZONE",
                debug=dbg,
            )

        # 2) sandwich
        top_idx, bottom_idx = find_sandwich_bounds(source_lines)
        sandwich_lines = source_lines[top_idx:bottom_idx + 1]
        found, dbg = scan_candidates(sandwich_lines)
        if found:
            if logger:
                logger.debug(f"[P2] {file_name}: match SANDWICH via {dbg.get('method')}")
            return ExtractResult(
                pdf_path=pdf_path,
                file_name=file_name,
                priority="P2",
                label=P2_CANONICAL,
                ok=True,
                reason=None,
                anchor_hit="P2_SIGNATURE",
                stop_hit="SANDWICH",
                debug=dbg,
            )

        fail.reason = "P2_NOT_FOUND"
        fail.debug = {
            "top_lines_count": len(top_lines),
            "sandwich_bounds": [top_idx, bottom_idx],
            "last_debug": dbg,
        }
        return fail
