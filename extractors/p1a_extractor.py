# -*- coding: utf-8 -*-
"""
p1a_extractor.py  —  V10  (TKF + Radar1L + X23)
=================================================
Cible : Fiches Navette EDF contenant le champ LIBELLE.

Methode hybride :
  1. TKF geometrique avec FITZ_TKF_GAP=2px
     (fitz mots separes 3-5px → gap=8 les fusionnait — BUG corrige)
  2. Radar1L : score TOUS les candidats LIBELLE → prend le meilleur
  3. x_split dynamique : bord reel colonne valeur + 12px
  4. MAX 2 lignes (X23)
  5. STOP global ligne entiere (X23 Ecart 4)
  6. _strip_header_noise (filtre lndice:A — critique FEC0151)
  7. Validation CRS par candidat
  8. Fallback textuel (3 layouts)

REGLE_ZERO :
  Les PDFs sans ancre LIBELLE ET sans Fiche Navette → REGLE_ZERO.
  Les Fiches d'adaptation → REGLE_ZERO (detecte avant toute extraction).
"""
from __future__ import annotations

import os
import re
from typing import Dict, List, Optional, Tuple

import fitz

from extractors.base_extractor import BaseExtractor, ExtractResult
from config.regex_edf import (
    ANCHOR_P1A_RE, ANCHOR_P1A_LAX_RE, ANCHOR_P1A_FORMAT_EXCL,
    STOP_EDF_RE, STOP_SECTION_RE, STOP_LINE_RE,
    DOC_FICHE_NAVETTE_RE, DOC_FICHE_ADAPTATION_RE,
    DOC_FORMULAIRE_ADAPTATION_RE,
    clean_ocr, cut_at_stop, two_sentences, strip_anchor_prefix,
    crs_ok,
)

# =============================================================================
# CONSTANTES
# =============================================================================

_TKF_GAP       = 8   # px — OCR Tesseract (tokens proches)
_FITZ_TKF_GAP  = 2   # px — fitz (mots a 3-5px — BUG1 FIX)
_Y_TOL         = 7   # px — regroupement ligne Y (benchmark TKF)
_ANCHOR_Y_TOL  = 14  # px — ancre fragmentee (LI + BELLE)
_ZONE_ABOVE    = 40  # px — zone au-dessus de l'ancre
_ZONE_BELOW    = 90  # px — zone en-dessous (X23 : 2 lignes max)
_MAX_LINES     = 2   # X23 Ecart 3
_X_SPLIT_MARG  = 12  # px — marge apres colonne gauche

# Scores Radar1L
_S_ZONE_H = 10  # zone haute (y < 35% page)
_S_ZONE_M =  5  # zone milieu (y < 55% page)
_S_ZONE_B =  1  # zone basse
_S_COL_G  =  5  # ancre a gauche (colonne etiquette)
_S_VAL    =  8  # valeur utile non-STOP a droite
_S_NOFMT  =  2  # pas FORMAT
_S_MIN    =  8  # score minimum pour essayer un candidat

_USEFUL_RE = re.compile(r"[a-zA-Z\u00c0-\u00ff]{4,}")
_INDICE_SUFFIX_RE = re.compile(r"(?i)[lIi]?ndice\s*[:.;]?\s*[A-Z0-9]{0,3}\s*$")

# =============================================================================
# ANCRES FRAGMENTEES
# =============================================================================
_LI_RE    = re.compile(r"^L[Ii1l|]$", re.I)
_BELLE_RE = re.compile(r"^B[EeEe3]LL?[EeEe3]$|^BELL$", re.I)
_BE_RE    = re.compile(r"^B[EeEe3]$", re.I)
_LLE_RE   = re.compile(r"^LL?[EeEe3]$", re.I)

# =============================================================================
# UTILITAIRES
# =============================================================================

def _is_global_stop(line: str) -> bool:
    return bool(STOP_LINE_RE.match((line or "").strip()))


def _strip_header_noise(text: str) -> str:
    """
    Filtre lndice:A et refs doc avant le vrai libelle.
    CRITIQUE pour FEC0151 (lndice:A sur la ligne avant le libelle).
    """
    if not text:
        return text
    if _INDICE_SUFFIX_RE.search(text):
        m = re.search(r"(?i)[lIi]?ndice\s*[:.;]?\s*[A-Z0-9]{0,3}", text)
        if m:
            after = text[m.end():].strip()
            if sum(1 for c in after if c.isalpha()) >= 6:
                return after
            return ""
    # Ancre LIBELLE residuelle
    text = re.sub(
        r"(?i)^L\s*[Ii1l|]\s*[Bb8]\s*[EeEe3]\s*[Ll1i|]\s*[Ll1i|]?\s*[EeEe3]?\s*[:\-\.]?\s*",
        "", text,
    ).strip()
    # Ref doc type FA3FEC0151
    alpha_count  = sum(1 for c in text if c.isalpha())
    upper_count  = sum(1 for c in text if c.isupper())
    is_ref_noise = (
        bool(re.match(r"^[A-Z0-9]{2,15}[-_][A-Z0-9]", text))
        or (alpha_count > 0 and upper_count / max(1, alpha_count) > 0.8 and len(text) < 40)
    )
    if is_ref_noise:
        return ""
    return re.sub(r"^[\s\-\|:\;\,\._/!]+", "", text).strip()


# =============================================================================
# RECONSTRUCTION LIGNES Y→X
# =============================================================================

def _group_lines(words: list, y_tol: int = _Y_TOL) -> list:
    if not words:
        return []
    ws = sorted(words, key=lambda w: (w[1], w[0]))
    groups, cur, cy = [], [], -9999.0
    for w in ws:
        if abs(w[1] - cy) <= y_tol:
            cur.append(w)
        else:
            if cur:
                groups.append(cur)
            cur, cy = [w], w[1]
    if cur:
        groups.append(cur)
    return groups


def _fuse(group: list, gap: int) -> str:
    """
    Fusionne les tokens d'une ligne.
    gap=2 pour fitz (mots a 3-5px).
    gap=8 pour Tesseract.
    """
    if not group:
        return ""
    gs = sorted(group, key=lambda w: w[0])
    parts = [gs[0][4]]
    for i in range(1, len(gs)):
        g = gs[i][0] - gs[i - 1][2]
        parts[-1] = parts[-1] + gs[i][4] if g < gap else parts[-1]
        if g >= gap:
            parts.append(gs[i][4])
    return " ".join(parts)


# =============================================================================
# RADAR1L — score TOUS les candidats, best-first
# =============================================================================

def _score(anchor_word, words: list) -> Dict:
    ax0, ay0, ax1, ay1 = anchor_word[:4]
    ph = max((w[3] for w in words), default=800)
    pw = max((w[2] for w in words), default=600)
    score, reasons = 0, []

    if ay0 < ph * 0.35:
        score += _S_ZONE_H; reasons.append("H")
    elif ay0 < ph * 0.55:
        score += _S_ZONE_M; reasons.append("M")
    else:
        score += _S_ZONE_B; reasons.append("B")

    if ax0 < pw * 0.40:
        score += _S_COL_G; reasons.append("CG")

    right = [w for w in words if w[0] > ax1 + 5 and abs(w[1] - ay0) < 15]
    if right:
        rt = " ".join(w[4] for w in right[:6])
        if _USEFUL_RE.search(rt) and not STOP_EDF_RE.search(rt):
            score += _S_VAL; reasons.append("VD")

    if not ANCHOR_P1A_FORMAT_EXCL.search(anchor_word[4] if len(anchor_word) > 4 else ""):
        score += _S_NOFMT; reasons.append("NF")

    return {"anchor": (ax0, ay0, ax1, ay1), "score": score}


def _find_anchors(words: list) -> list:
    cands = []
    # Mots entiers LIBELLE
    for w in words:
        if ANCHOR_P1A_RE.search(w[4]) and not ANCHOR_P1A_FORMAT_EXCL.search(w[4]):
            cands.append(_score(w, words))
    # LI + BELLE fragmentes
    li_ws = [w for w in words if _LI_RE.match(w[4])]
    be_ws = [w for w in words if _BELLE_RE.match(w[4])]
    for li in li_ws:
        for be in be_ws:
            if abs(li[1] - be[1]) < _ANCHOR_Y_TOL and li[2] < be[0] < li[2] + 60:
                cands.append(_score((li[0], li[1], be[2], be[3], "LIBELLE"), words))
    # LI + BE + LLE
    b_ws = [w for w in words if _BE_RE.match(w[4])]
    l_ws = [w for w in words if _LLE_RE.match(w[4])]
    for li in li_ws:
        for b in b_ws:
            if abs(li[1] - b[1]) < _ANCHOR_Y_TOL and li[2] < b[0] < li[2] + 20:
                for ll in l_ws:
                    if abs(b[1] - ll[1]) < _ANCHOR_Y_TOL and b[2] < ll[0] < b[2] + 20:
                        cands.append(_score((li[0], li[1], ll[2], ll[3], "LIBELLE"), words))
    return sorted(cands, key=lambda c: -c["score"])


def _xsplit(anchor: tuple, words: list) -> int:
    ax0, ay0, ax1, ay1 = anchor
    toks = [w for w in words if abs(w[1] - ay0) < _ANCHOR_Y_TOL and w[0] <= ax1]
    return int(max((w[2] for w in toks), default=ax1)) + _X_SPLIT_MARG


def _extract_cand(cand: Dict, words: list, gap: int) -> str:
    ax0, ay0, ax1, ay1 = cand["anchor"]
    xs = _xsplit(cand["anchor"], words)
    zone = [
        w for w in words
        if w[0] >= xs - 5 and w[1] > ay0 - _ZONE_ABOVE and w[1] < ay0 + _ZONE_BELOW
        and not ANCHOR_P1A_RE.search(w[4])
        and not _LI_RE.match(w[4]) and not _BELLE_RE.match(w[4])
    ]
    groups = _group_lines(zone)

    first = None
    for i, g in enumerate(groups):
        ln = _fuse(g, gap).strip()
        if _is_global_stop(ln):
            continue
        lc = _strip_header_noise(ln)
        if _USEFUL_RE.search(lc) and not STOP_EDF_RE.search(lc):
            first = i; break

    if first is None:
        return ""

    parts = []
    for g in groups[first: first + _MAX_LINES]:
        ln = _fuse(g, gap).strip()
        if _is_global_stop(ln):
            break
        if STOP_EDF_RE.search(ln) and parts:
            break
        ln = _strip_header_noise(
            re.sub(r"(?i)^L\s*[Ii1l|]\s*[Bb8].*?\s*[:\-\.]?\s*", "", ln).strip()
        )
        ln = re.sub(r"^[\s\-\|:\;\,\._/!]+", "", ln).strip()
        if ln and _USEFUL_RE.search(ln):
            parts.append(ln)

    r = " ".join(parts)
    r = cut_at_stop(r)
    r = _strip_header_noise(re.sub(r"\s+", " ", r).strip())
    return r[:280]


def _tkf_radar1l(words: list, gap: int) -> str:
    for cand in _find_anchors(words):
        if cand["score"] < _S_MIN:
            continue
        r = _extract_cand(cand, words, gap)
        if r and crs_ok(r):
            return r
    return ""


# =============================================================================
# FALLBACK TEXTUEL — 3 layouts
# =============================================================================

def _textual_fallback(lines: list) -> str:
    """
    Layout 1 : LIBELLE : valeur  (meme ligne)
    Layout 2 : LIBELLE seul puis valeur a la ligne suivante
    Layout 3 : valeur a la ligne precedente (fitz layout inverse — FEC0493)
    """
    for i, ln in enumerate(lines):
        if not ANCHOR_P1A_RE.search(ln):
            continue
        if ANCHOR_P1A_FORMAT_EXCL.search(ln):
            continue

        # Layout 1
        m = ANCHOR_P1A_RE.search(ln)
        inline = re.sub(r"^[\s\-\|:\;\,\._/!]+", "", ln[m.end():].strip()).strip()
        inline = cut_at_stop(inline)
        if crs_ok(inline):
            return inline

        # Layout 3 : ligne precedente (si pas une reference)
        if i > 0:
            prev = cut_at_stop(lines[i - 1].strip())
            _a = [c for c in prev if c.isalpha()]
            _u = [c for c in _a if c.isupper()]
            _is_ref = (
                bool(re.match(r"^[A-Z0-9]{1,4}[0-9]{1,2}[\s\-_]", prev))
                or (len(_a) > 0 and len(_u) / max(1, len(_a)) > 0.75 and len(prev) < 40)
            )
            if crs_ok(prev) and not STOP_EDF_RE.search(prev) and not _is_ref:
                return prev

        # Layout 2 : lignes suivantes
        parts = []
        for ln2 in lines[i + 1: i + 4]:
            s = ln2.strip()
            if not s or _is_global_stop(s) or STOP_EDF_RE.search(s):
                break
            s = cut_at_stop(s)
            if _USEFUL_RE.search(s):
                parts.append(s)
        if parts:
            return re.sub(r"\s+", " ", " ".join(parts[:2])).strip()

    return ""


# =============================================================================
# EXTRACTEUR
# =============================================================================

class P1AExtractor(BaseExtractor):
    """
    P1 CAS A — champ LIBELLE des Fiches Navette EDF.

    REGLE_ZERO si :
      - Fiche d'adaptation detectee (pas d'ancre LIBELLE)
      - Aucun candidat LIBELLE trouve
      - CRS echec sur tous les candidats
    """
    name = "P1A"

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
            reason="P1A_NO_ANCHOR",
            anchor_hit=None, stop_hit=None, debug={},
        )

        if not full_text or len(full_text.strip()) < 20:
            _fail.reason = "OCR_EMPTY"
            return _fail

        ft = clean_ocr(full_text)

        # ── Guard precoce : Fiche d'adaptation → pas d'ancre de nos priorites
        if DOC_FICHE_ADAPTATION_RE.search(ft[:600]):
            _fail.reason = "DOC_TYPE_FICHE_ADAPTATION"
            return _fail
        if DOC_FORMULAIRE_ADAPTATION_RE.search(ft[:1200]):
            _fail.reason = "DOC_TYPE_FICHE_ADAPTATION"
            return _fail

        lines_c = [clean_ocr(ln) for ln in lines]
        libelle = method = ""

        # ── Strategie TKF + Radar1L (fitz, FITZ_TKF_GAP=2) ───────────────
        try:
            doc   = fitz.open(pdf_path)
            words = doc[0].get_text("words")
            doc.close()
            if words:
                r = _tkf_radar1l(words, gap=_FITZ_TKF_GAP)
                if r and crs_ok(r):
                    libelle = r; method = "TKF_RADAR1L"
        except Exception as e:
            if logger:
                logger.debug(f"[P1A] TKF+Radar1L echec {fname}: {e}")

        # ── Fallback textuel ──────────────────────────────────────────────
        if not libelle:
            r = _textual_fallback(lines_c)
            if r and crs_ok(r):
                libelle = r; method = "TEXTUAL"

        # ── Post-traitement ───────────────────────────────────────────────
        if libelle:
            libelle = clean_ocr(libelle)
            libelle = cut_at_stop(libelle)
            libelle = strip_anchor_prefix(libelle)
            libelle = two_sentences(libelle)
            libelle = re.sub(r"\s+", " ", libelle).strip()

        if not libelle or not crs_ok(libelle):
            _fail.reason = "P1A_CRS_KO" if libelle else "P1A_NO_ANCHOR"
            return _fail

        if logger:
            logger.debug(f"[P1A] {fname} | {method} | {libelle[:60]}")

        return ExtractResult(
            pdf_path=pdf_path, file_name=fname,
            priority="P1", label=libelle, ok=True, reason=None,
            anchor_hit=f"P1A_{method}", stop_hit=method,
            debug={"method": method},
        )
