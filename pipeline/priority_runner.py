# -*- coding: utf-8 -*-
"""
priority_runner.py  —  V4
==========================
Chef d'orchestre : cascade P1A → P1B → P1C → P2 → ... → REGLE_ZERO.

Logique REGLE_ZERO precoce :
  Avant toute extraction, on detecte les types de documents
  qui n'ont AUCUNE ancre de nos priorites → REGLE_ZERO directe.

  Documents → REGLE_ZERO :
    - Fiche d'adaptation (DATE/DEMANDEUR/PARTIE OUVRAGE sans LIBELLE)
    - Documents OUT_OF_SCOPE (CO-OQ, QAGEN...)
    - Documents NAVETTE sans aucune ancre trouvee
    - FAC format Volet 1/2 sans LIBELLE

  Documents → cascade normale :
    - Fiche Navette (FAC, FNC, FNCQ, REB-FCF) avec LIBELLE
"""
from __future__ import annotations

import re
import os
from dataclasses import asdict
from pathlib import Path
from typing import Dict, List, Optional

from extractors.base_extractor import BaseExtractor, ExtractResult
from extractors.p1a_extractor import P1AExtractor
from extractors.p1b_extractor import P1BExtractor
from extractors.p1c_extractor import P1CExtractor
from extractors.p2_extractor  import P2Extractor
from extractors.p3_extractor  import P3Extractor
from extractors.p4_extractor  import P4Extractor
from extractors.p5_extractor  import P5Extractor
from extractors.p6_extractor  import P6Extractor
from extractors.p7_extractor  import P7Extractor

from config.regex_edf import (
    DOC_FICHE_NAVETTE_RE, DOC_FICHE_ADAPTATION_RE,
    DOC_FORMULAIRE_ADAPTATION_RE, DOC_REB_FCF_RE,
    DOC_OUT_OF_SCOPE_RE,
    clean_ocr,
)
from config.path_metadata import parse_path_metadata
from config.contract_routing import CONTRACT_ROUTING

# =============================================================================
# STATUTS
# =============================================================================
REGLE_ZERO_STATUS = "REGLE_ZERO"

# Raisons REGLE_ZERO
RZ_DOC_FICHE_ADAPTATION  = "DOC_TYPE_FICHE_ADAPTATION"
RZ_DOC_NAVETTE           = "DOC_TYPE_NAVETTE"
RZ_DOC_OUT_OF_SCOPE      = "DOC_TYPE_OUT_OF_SCOPE"
RZ_NO_ANCHOR             = "NO_ANCHOR"
RZ_CRS_KO                = "CRS_KO"
RZ_UNKNOWN               = "UNKNOWN"

# Quarantaine
RZ_QUAR_SUBDIR = "REGLE_ZERO"

# =============================================================================
# DETECTION PRECOCE DU TYPE DE DOCUMENT
# =============================================================================

# Fiches d'adaptation : formulaire DATE/DEMANDEUR sans LIBELLE
_DETECT_FA_RE = re.compile(
    r"""(?imx)
    ^DATE\b
    [\s\S]{0,120}
    ^DEMANDEUR\b
    [\s\S]{0,120}
    ^PARTIE\s+OUVRAGE\b
    """,
    re.VERBOSE | re.IGNORECASE | re.MULTILINE,
)

# Volet 1 / Volet 2 : format FAC sans LIBELLE
_DETECT_VOLET_RE = re.compile(
    r"(?i)(?:Volet\s+[12I]\s*:|IDENTIFICATION\s+DE\s+LA\s+DEMANDE)",
)

# FAC format standard sans LIBELLE (contient YR+code mais pas LIBELLE)
_FAC_NO_LIBELLE_RE = re.compile(
    r"(?i)(?:YR\d{4}|FAC\d{3,4}|FA3[-\s]FAC)",
)

def _detect_doc_type(full_text: str) -> str:
    """
    Retourne le type de document :
      'FICHE_NAVETTE', 'FICHE_ADAPTATION', 'REB_FCF',
      'VOLET_FAC', 'OUT_OF_SCOPE', 'UNKNOWN'
    """
    ft = full_text[:1500] if full_text else ""

    if DOC_FICHE_ADAPTATION_RE.search(ft):
        return "FICHE_ADAPTATION"
    if _DETECT_FA_RE.search(ft):
        return "FICHE_ADAPTATION"
    if DOC_OUT_OF_SCOPE_RE.search(ft):
        return "OUT_OF_SCOPE"
    if DOC_REB_FCF_RE.search(ft):
        return "REB_FCF"
    if DOC_FICHE_NAVETTE_RE.search(ft):
        # Fiche Navette avec ou sans LIBELLE
        if _DETECT_VOLET_RE.search(ft):
            return "VOLET_FAC"
        return "FICHE_NAVETTE"

    return "UNKNOWN"


def _build_rz_result(
    pdf_path: str,
    meta,
    reason: str,
    last_fail: Optional[ExtractResult] = None,
) -> Dict:
    fname = os.path.basename(pdf_path)
    return {
        "Fichier"                  : fname,
        "Chemin"                   : pdf_path,
        "Référence fournisseur"    : meta.supplier_ref if meta else "",
        "Année"                    : meta.year if meta else "",
        "Indice"                   : meta.indice if meta else "",
        "Priorité"                 : REGLE_ZERO_STATUS,
        "Libellé"                  : "",
        "OK"                       : "NON",
        "Raison"                   : reason,
        "Ancre"                    : None,
        "Stop"                     : None,
        "Quarantaine"              : "OUI",
        "Quarantaine_sous_dossier" : f"{RZ_QUAR_SUBDIR}/{reason}",
        "Source_OCR"               : "N/A",
        "fitz_useful"              : 0,
        "debug_last_fail"          : (
            asdict(last_fail) if last_fail else None
        ),
    }


# =============================================================================
# PRIORITY RUNNER
# =============================================================================

class PriorityRunner:
    """
    Cascade d'extraction.

    Ordre : P1A → P1B → P1C → P2 → P3 → P4 → P5 → P6 → P7 → REGLE_ZERO.
    """

    def __init__(self):
        self._extractors = {
            "P1A" : P1AExtractor(),
            "P1B" : P1BExtractor(),
            "P1C" : P1CExtractor(),
            "P2"  : P2Extractor(),
            "P3"  : P3Extractor(),
            "P4"  : P4Extractor(),
            "P5"  : P5Extractor(),
            "P6"  : P6Extractor(),
            "P7"  : P7Extractor(),
        }
        self._default_cascade = [
            "P1A", "P1B", "P1C",
            "P2", "P3", "P4", "P5", "P6", "P7",
        ]

    def run(
        self,
        *,
        lines: List[str],
        full_text: str,
        pdf_path: str,
        source_ocr: str = "fitz",
        fitz_useful: int = 0,
        logger=None,
    ) -> Dict:

        meta  = parse_path_metadata(pdf_path)
        fname = os.path.basename(pdf_path)
        ft    = clean_ocr(full_text or "")

        # ── ETAPE 0 : Detection precoce du type de document ───────────────
        doc_type = _detect_doc_type(ft)

        if doc_type == "FICHE_ADAPTATION":
            return {
                **_build_rz_result(pdf_path, meta, RZ_DOC_FICHE_ADAPTATION),
                "Source_OCR"  : source_ocr,
                "fitz_useful" : fitz_useful,
            }

        if doc_type == "OUT_OF_SCOPE":
            return {
                **_build_rz_result(pdf_path, meta, RZ_DOC_OUT_OF_SCOPE),
                "Source_OCR"  : source_ocr,
                "fitz_useful" : fitz_useful,
            }

        # ── ETAPE 0b : Routage contrat ────────────────────────────────────
        contrat = (meta.supplier_ref or "").strip().upper()
        if contrat in CONTRACT_ROUTING:
            cascade_names = CONTRACT_ROUTING[contrat]
        else:
            cascade_names = self._default_cascade

        # Pour les FAC format Volet (pas de LIBELLE) → sauter P1A/P1C
        if doc_type == "VOLET_FAC":
            cascade_names = [n for n in cascade_names
                             if n not in ("P1A", "P1C")]

        cascade = [
            self._extractors[n] for n in cascade_names
            if n in self._extractors
        ]

        # ── ETAPE 1 : Cascade ─────────────────────────────────────────────
        winner:    Optional[ExtractResult] = None
        last_fail: Optional[ExtractResult] = None

        for ext in cascade:
            try:
                res = ext.extract(
                    lines=lines,
                    full_text=full_text,
                    pdf_path=pdf_path,
                    logger=logger,
                )
            except Exception as exc:
                if logger:
                    logger.error(
                        f"[RUNNER] {ext.name} exception | {fname} | {exc}"
                    )
                continue

            if res.ok:
                winner = res
                if logger:
                    logger.info(
                        f"[RUNNER] {ext.name} ✅ | {fname} | "
                        f"{res.label[:50]}"
                    )
                break
            else:
                last_fail = res

        # ── ETAPE 2 : Resultat ────────────────────────────────────────────
        if winner:
            return self._build_ok(winner, meta, source_ocr, fitz_useful)

        # ── ETAPE 3 : REGLE_ZERO ──────────────────────────────────────────
        reason = RZ_UNKNOWN
        if last_fail:
            r = last_fail.reason or ""
            if "FICHE_ADAPTATION" in r:
                reason = RZ_DOC_FICHE_ADAPTATION
            elif "OUT_OF_SCOPE" in r:
                reason = RZ_DOC_OUT_OF_SCOPE
            elif "CRS_KO" in r:
                reason = RZ_CRS_KO
            elif "NO_ANCHOR" in r or "NOT_FOUND" in r:
                reason = RZ_NO_ANCHOR
            else:
                reason = r or RZ_NO_ANCHOR

        if doc_type in ("FICHE_NAVETTE", "VOLET_FAC", "REB_FCF", "UNKNOWN"):
            if reason not in (RZ_DOC_FICHE_ADAPTATION, RZ_DOC_OUT_OF_SCOPE):
                reason = RZ_NO_ANCHOR

        if logger:
            logger.warning(
                f"[RUNNER] REGLE_ZERO | {fname} | {reason}"
            )

        return {
            **_build_rz_result(pdf_path, meta, reason, last_fail),
            "Source_OCR"  : source_ocr,
            "fitz_useful" : fitz_useful,
        }

    @staticmethod
    def _build_ok(
        res: ExtractResult,
        meta,
        source_ocr: str,
        fitz_useful: int,
    ) -> Dict:
        return {
            "Fichier"                  : res.file_name,
            "Chemin"                   : res.pdf_path,
            "Référence fournisseur"    : meta.supplier_ref if meta else "",
            "Année"                    : meta.year if meta else "",
            "Indice"                   : meta.indice if meta else "",
            "Priorité"                 : res.priority,
            "Libellé"                  : res.label,
            "OK"                       : "OUI",
            "Raison"                   : None,
            "Ancre"                    : res.anchor_hit,
            "Stop"                     : res.stop_hit,
            "Quarantaine"              : "NON",
            "Quarantaine_sous_dossier" : "",
            "Source_OCR"               : source_ocr,
            "fitz_useful"              : fitz_useful,
        }
