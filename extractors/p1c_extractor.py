# -*- coding: utf-8 -*-
"""
p1c_extractor.py  —  V2
========================
Cible : Cartouche technique (champ LIBELLE absent).
Ancre : DATE + DEMANDEUR dans une FICHE NAVETTE.

REGLES STRICTES :
  - P1C ne s'active QUE si le document est une Fiche Navette.
  - Si le document est une Fiche d'adaptation → REGLE_ZERO.
  - Si le libelle extrait = en-tete tableau (DATE/DEMANDEUR/...) → rejet.
  - Les FAC (format Volet 1/2) sans champ LIBELLE → REGLE_ZERO.
"""
from __future__ import annotations

import os
import re
from typing import List, Optional, Tuple

import fitz

from extractors.base_extractor import BaseExtractor, ExtractResult
from config.regex_edf import (
    ANCHOR_P1C_RE,
    DOC_FICHE_NAVETTE_RE, DOC_FICHE_ADAPTATION_RE,
    DOC_FORMULAIRE_ADAPTATION_RE,
    STOP_EDF_RE, STOP_SECTION_RE,
    clean_ocr, cut_at_stop, two_sentences,
    crs_ok,
)

_USEFUL_RE = re.compile(r"[a-zA-Z\u00c0-\u00ff]{4,}")

# En-tetes tableau → JAMAIS un libelle P1C valide
_TABLE_HEADER_RE = re.compile(
    r"(?i)^(?:DATE|DEMANDEUR|PARTIE\s+OUVRAGE|TRON[cC][oO0]N|DOMAINE|SP[EeEe3]CIFICIT)",
)

# Rejection des champs de formulaire d'adaptation
_ADAPT_FIELDS_RE = re.compile(
    r"(?i)(?:DATE\s*[-–]\s*DEMANDEUR|PARTIE\s+OUVRAGE\s*[-–]\s*TRON)",
)


def _extract_from_cartouche(lines: list) -> Tuple[str, str]:
    """
    Extrait le libelle depuis le cartouche technique.
    Cherche la valeur apres DATE/DEMANDEUR selon le layout.
    """
    for i, ln in enumerate(lines):
        if not ANCHOR_P1C_RE.search(ln):
            continue

        # Verifier que cette ligne n'est pas un en-tete tableau
        if _TABLE_HEADER_RE.match(ln.strip()):
            # La valeur devrait etre sur la meme ligne a droite
            # ou sur la ligne suivante dans certains layouts
            pass

        # Extraire la valeur a droite de l'ancre
        m = ANCHOR_P1C_RE.search(ln)
        if m:
            right = ln[m.end():].strip()
            right = re.sub(r"^[\s\-\|:\;\,\._/!]+", "", right).strip()
            right = cut_at_stop(right)

            # Verifier que ce n'est pas du bruit de formulaire
            if (right
                    and not _TABLE_HEADER_RE.match(right)
                    and not _ADAPT_FIELDS_RE.search(right)
                    and crs_ok(right)):
                return right, f"P1C_INLINE_{i}"

        # Layout 2 : valeur sur la ligne suivante
        if i + 1 < len(lines):
            nxt = cut_at_stop(lines[i + 1].strip())
            nxt = re.sub(r"^[\s\-\|:\;\,\._/!]+", "", nxt).strip()
            if (nxt
                    and not ANCHOR_P1C_RE.search(nxt)
                    and not _TABLE_HEADER_RE.match(nxt)
                    and not _ADAPT_FIELDS_RE.search(nxt)
                    and crs_ok(nxt)):
                return nxt, f"P1C_NEXT_{i}"

    return "", "P1C_NOT_FOUND"


class P1CExtractor(BaseExtractor):
    """
    P1 CAS C — Cartouche technique (DATE/DEMANDEUR).
    S'active UNIQUEMENT dans les Fiches Navette EDF.
    REGLE_ZERO pour Fiches d'adaptation et formulaires.
    """
    name = "P1C"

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
            reason="P1C_NO_ANCHOR",
            anchor_hit=None, stop_hit=None, debug={},
        )

        if not full_text or len(full_text.strip()) < 20:
            _fail.reason = "OCR_EMPTY"
            return _fail

        ft = clean_ocr(full_text)

        # ── Guard strict : Fiche d'adaptation → REGLE_ZERO ───────────────
        if DOC_FICHE_ADAPTATION_RE.search(ft[:600]):
            _fail.reason = "DOC_TYPE_FICHE_ADAPTATION"
            return _fail
        if DOC_FORMULAIRE_ADAPTATION_RE.search(ft[:1200]):
            _fail.reason = "DOC_TYPE_FICHE_ADAPTATION"
            return _fail

        # ── Guard : P1C ne s'active que dans les Fiches Navette ──────────
        if not DOC_FICHE_NAVETTE_RE.search(ft[:800]):
            _fail.reason = "P1C_NOT_FICHE_NAVETTE"
            return _fail

        lines_c = [clean_ocr(ln) for ln in lines]
        libelle, how = _extract_from_cartouche(lines_c)

        if not libelle:
            _fail.reason = "P1C_NO_VALUE"
            return _fail

        # Post-traitement
        libelle = two_sentences(libelle)
        libelle = re.sub(r"\s+", " ", libelle).strip()

        # Validation finale : rejeter si encore un en-tete
        if _TABLE_HEADER_RE.match(libelle) or _ADAPT_FIELDS_RE.search(libelle):
            _fail.reason = "P1C_TABLE_HEADER"
            return _fail

        if not crs_ok(libelle):
            _fail.reason = "P1C_CRS_KO"
            return _fail

        if logger:
            logger.debug(f"[P1C] {fname} | {how} | {libelle[:60]}")

        return ExtractResult(
            pdf_path=pdf_path, file_name=fname,
            priority="P1", label=libelle, ok=True, reason=None,
            anchor_hit=how, stop_hit="P1C",
            debug={"how": how},
        )
