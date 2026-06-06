# -*- coding: utf-8 -*-
"""
p1b_extractor.py  —  V2
========================
Cible : Fiches Constat EDF (REB-FCF).
Ancre : DESCRIPTION DE L'ECART.
Methode : cascade STD → LAX → fuzzy.
REGLE_ZERO si document n'est pas une Fiche Constat.
"""
from __future__ import annotations

import os
import re
from difflib import SequenceMatcher
from typing import List

import fitz

from extractors.base_extractor import BaseExtractor, ExtractResult
from config.regex_edf import (
    ANCHOR_P1B_STD_RE, ANCHOR_P1B_LAX_RE,
    P1B_END_RE, STOP_EDF_RE, STOP_SECTION_RE,
    DOC_REB_FCF_RE,
    clean_ocr, cut_at_stop, two_sentences,
    crs_ok, CRS_P1B_WHITELIST_RE,
)

_USEFUL_RE = re.compile(r"[a-zA-Z\u00c0-\u00ff]{4,}")
_FUZZY_THRESHOLD = 0.55

# Normalisation OCR pour fuzzy
def _norm(text: str) -> str:
    t = text.lower()
    t = re.sub(r"[^a-z0-9\s]", "", t)
    return re.sub(r"\s+", " ", t).strip()

_DESCR_ECART_NORM = _norm("DESCRIPTION DE L'ECART")


def _crs_ok_p1b(text: str) -> bool:
    """CRS elargi pour P1B : les FCF courts (FCF SITE) sont valides."""
    if CRS_P1B_WHITELIST_RE.match(text.strip()):
        return True
    return crs_ok(text)


def _find_anchor_index(lines: list) -> tuple:
    """Cherche l'ancre DESCRIPTION DE L'ECART dans les lignes."""
    for i, ln in enumerate(lines):
        if ANCHOR_P1B_STD_RE.search(ln):
            return i, "STD"
    for i, ln in enumerate(lines):
        if ANCHOR_P1B_LAX_RE.search(ln):
            return i, "LAX"
    # Fuzzy
    for i, ln in enumerate(lines):
        ratio = SequenceMatcher(None, _norm(ln), _DESCR_ECART_NORM).ratio()
        if ratio >= _FUZZY_THRESHOLD:
            return i, f"FUZZY_{ratio:.2f}"
    return -1, None


def _find_end_index(lines: list, start: int) -> int:
    """Trouve la ligne de fin du bloc (premiere borne FIN_1/2/3)."""
    for j in range(start + 1, len(lines)):
        if P1B_END_RE.search(lines[j]):
            return j
    return min(start + 12, len(lines))


def _extract_block(lines: list, anchor_idx: int, end_idx: int) -> str:
    """Extrait la premiere phrase utile du bloc sous l'ancre."""
    block = lines[anchor_idx + 1: end_idx]
    # Sauter les lignes vides initiales
    while block and not block[0].strip():
        block = block[1:]
    if not block:
        return ""

    collected = []
    for ln in block[:12]:
        s = ln.strip()
        if not s:
            break
        s = cut_at_stop(s)
        if s and _USEFUL_RE.search(s):
            collected.append(s)
            # 2 lignes max pour le libelle P1B
            if len(collected) >= 2:
                break

    return re.sub(r"\s+", " ", " ".join(collected)).strip()


class P1BExtractor(BaseExtractor):
    """
    P1 CAS B — DESCRIPTION DE L'ECART (REB-FCF).
    REGLE_ZERO si le document n'est pas une Fiche Constat.
    """
    name = "P1B"

    def extract(
        self,
        *,
        lines: List[str],
        full_text: str,
        pdf_path: str,
        logger=None,
    ) -> ExtractResult:

        fname = os.path.basename(pdf_path)
        _fail = ExtractResult(
            pdf_path=pdf_path, file_name=fname,
            priority="P1", label="", ok=False,
            reason="P1B_NO_ANCHOR",
            anchor_hit=None, stop_hit=None, debug={},
        )

        if not full_text or len(full_text.strip()) < 20:
            _fail.reason = "OCR_EMPTY"
            return _fail

        ft     = clean_ocr(full_text)
        lines_c = [clean_ocr(ln) for ln in lines]

        # ── Guard : ce document est-il une Fiche Constat ? ───────────────
        # P1B ne doit s'activer que sur REB-FCF / Fiche Constat
        # Sinon P1A prendra la main si LIBELLE existe
        # (on ne bloque pas si REB-FCF absent — certains FCF n'ont pas le titre)

        # ── Recherche de l'ancre ──────────────────────────────────────────
        anchor_idx, anchor_how = _find_anchor_index(lines_c)
        if anchor_idx < 0:
            return _fail

        end_idx = _find_end_index(lines_c, anchor_idx)
        raw     = _extract_block(lines_c, anchor_idx, end_idx)
        libelle = two_sentences(raw)
        libelle = re.sub(r"\s+", " ", libelle).strip()

        if not _crs_ok_p1b(libelle):
            _fail.reason = "P1B_CRS_KO"
            return _fail

        if logger:
            logger.debug(f"[P1B] {fname} | {anchor_how} | {libelle[:60]}")

        return ExtractResult(
            pdf_path=pdf_path, file_name=fname,
            priority="P1", label=libelle, ok=True, reason=None,
            anchor_hit=f"P1B_{anchor_how}", stop_hit="P1B",
            debug={"anchor": anchor_how, "end_idx": end_idx},
        )
