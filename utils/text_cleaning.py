# -*- coding: utf-8 -*-
"""
text_cleaning.py — V2
======================

But :
-----
Nettoyer le texte OCR de manière "safe" (sans casser le métier).

Nettoyages V2 ajoutés (sur demande audit regex) :
--------------------------------------------------
✅ Normalisation guillemets typographiques  (" " ' ' → " et ')
✅ Suppression symboles isolés non pertinents (©, $, #, ^, `, { }, [ ])
✅ Élimination suites incohérentes OCR ($$$, ###, ****, ~~~~, ====)

Principe conservé :
-------------------
✅ supprimer les caractères invisibles (pollution OCR)
✅ normaliser les espaces (multi-espaces -> 1)
✅ normaliser certaines ponctuations simples
✅ supprimer les "déchets" en début de ligne (---, |_ , etc.)
✅ conserver :
   - les décimaux (3.5mm)
   - les % (12%)
   - les / et \\  (TGE/TCE, A\\B)
   - les indices techniques, parenthèses, etc.
   - les retours ligne \n (important pour ^ début de ligne)

Ce module ne décide pas "c'est un libellé".
Il fournit des fonctions de nettoyage réutilisables dans toutes les priorités.
"""

from __future__ import annotations

import re
from typing import List

from config.regex_shared import (
    INVISIBLE_CHARS_RE,
    MULTISPACE_RE,
    MULTINEWLINE_RE,
    LEADING_JUNK_RE,
    SPACE_AROUND_PUNCT_RE,
    EMPTYISH_LINE_RE,
)

# =============================================================================
# REGEX V2 — Nettoyages OCR enrichis
# =============================================================================

# ── Guillemets typographiques → guillemets neutres ───────────────────────────
# Explication lycéen : les guillemets anglais et français ont des versions
# "jolies" (inclinées) que l'OCR capture parfois en caractères spéciaux.
# On les ramène tous à la version simple universelle.
_TYPO_QUOTES_RE = re.compile(
    r'[\u201c\u201d\u201e\u201f\u2033\u2036]'  # " " „ ‟ ″ ‶  → "
    r'|[\u2018\u2019\u201a\u201b\u2032\u2035]'  # ' ' ‚ ‛ ′ ‵  → '
    r'|[\u00ab\u00bb\u2039\u203a]'              # « » ‹ ›       → "
)

def _normalize_quotes(text: str) -> str:
    """Remplace tous les guillemets typographiques par " ou '."""
    # Guillemets doubles (U+201C U+201D U+201E U+201F U+2033 U+2036 U+00AB U+00BB U+2039 U+203A)
    _DOUBLE = re.compile(r'[\u201c\u201d\u201e\u201f\u2033\u2036\u00ab\u00bb\u2039\u203a]')
    # Guillemets simples (U+2018 U+2019 U+201A U+201B U+2032 U+2035)
    _SINGLE = re.compile(r'[\u2018\u2019\u201a\u201b\u2032\u2035]')
    text = _DOUBLE.sub('"', text)
    text = _SINGLE.sub("'", text)
    return text


# ── Symboles de droits (©®™) — supprimés partout ───────────────────────────
# Explication lycéen : © ® ™ apparaissent sur les cartouches EDF et tampons.
# L'OCR les capture n'importe où dans la ligne, collés ou séparés.
# Ils ne font jamais partie d'un libellé métier → supprimés sans condition.
_COPYRIGHT_SYMBOLS_RE = re.compile(r'[©®™©®™]+')

# ── Symboles isolés non pertinents ───────────────────────────────────────────
# Explication lycéen : l'OCR voit parfois des logos, tampons, icônes
# et les transcrit en caractères comme © $ # ^ ` { } [ ].
# On les supprime UNIQUEMENT s'ils sont isolés (entourés d'espaces ou en bord).
# Un $ dans "12$" ou un # dans "#3" peuvent être utiles → on garde.
_ISOLATED_SYMBOLS_RE = re.compile(
    r'(?<!\S)'            # précédé d'un espace ou début de chaîne
    r'[$#^`~\[\]{}|]'      # symboles cibles (© ® ™ gérés par _COPYRIGHT_SYMBOLS_RE)
    r'(?!\S)'             # suivi d'un espace ou fin de chaîne
)


# ── Suites répétées incohérentes (artefacts OCR) ─────────────────────────────
# Explication lycéen : quand l'OCR voit un filet horizontal ou une zone
# noire, il génère des séquences comme "$$$$$$", "######", "****", "~~~~".
# Ce ne sont jamais des libellés utiles.
_OCR_GARBAGE_RE = re.compile(
    r'(?:'
    r'[\$#\*=~_]{3,}'     # 3+ répétitions de symboles parasites
    r'|\.{4,}'             # 4+ points consécutifs (.......)
    r'|_{3,}'              # 3+ underscores
    r'|-{5,}'               # 5+ tirets (filet horizontal OCR)
    r'|[©®™]{2,}'            # 2+ symboles droits répétés (©©©)
    r')'
)


# =============================================================================
# FONCTIONS DE NETTOYAGE
# =============================================================================

def clean_ocr_artifacts(text: str) -> str:
    """
    Supprime les artefacts OCR connus :
      1. Guillemets typographiques → neutres
      2. Symboles isolés non pertinents
      3. Suites répétées incohérentes

    S'applique sur une ligne ou un texte court.
    NE touche PAS aux espaces ni aux retours ligne (fait par clean_text_basic).
    """
    if not text:
        return ""
    # 1) Guillemets typographiques
    text = _normalize_quotes(text)
    # 2) Symboles droits © ® ™ (collés ou non) — remplacés par rien
    text = _COPYRIGHT_SYMBOLS_RE.sub("", text)
    # 3) Suites répétées (avant symboles isolés pour éviter les restes)
    text = _OCR_GARBAGE_RE.sub(" ", text)
    # 4) Symboles isolés
    text = _ISOLATED_SYMBOLS_RE.sub(" ", text)
    return text


def clean_text_basic(text: str) -> str:
    """
    Nettoyage de base d'un texte (multiligne).

    Étapes (V2) :
    1. Artefacts OCR (guillemets, symboles, suites)
    2. Caractères invisibles
    3. Retours ligne multiples
    4. Multi-espaces
    5. Espaces avant ponctuation
    6. Déchets en début de ligne

    Args:
        text: texte brut

    Returns:
        texte nettoyé
    """
    if not text:
        return ""

    # 1) Artefacts OCR V2
    text = clean_ocr_artifacts(text)

    # 2) Invisibles
    text = INVISIBLE_CHARS_RE.sub("", text)

    # 3) Normaliser retours lignes extrêmes
    text = MULTINEWLINE_RE.sub("\n\n", text)

    # 4) Normaliser espaces (sans toucher aux \n)
    text = MULTISPACE_RE.sub(" ", text)

    # 5) Nettoyer certains espaces avant ponctuation (: ; ,)
    text = SPACE_AROUND_PUNCT_RE.sub(r"\1", text)

    # 6) Retirer les déchets de début de ligne
    text = LEADING_JUNK_RE.sub("", text)

    return text.strip()


def clean_lines_basic(lines: List[str]) -> List[str]:
    """
    Nettoyage de base sur une liste de lignes.

    - applique clean_text_basic sur chaque ligne
    - supprime les lignes vides ou "empty-ish" (---____)
    - conserve l'ordre (œil humain)

    Args:
        lines: lignes brutes

    Returns:
        lignes nettoyées
    """
    out: List[str] = []
    for ln in lines:
        ln2 = clean_text_basic(ln)
        if not ln2:
            continue
        if EMPTYISH_LINE_RE.search(ln2):
            continue
        out.append(ln2)
    return out


def join_lines_preserve_newlines(lines: List[str]) -> str:
    """
    Reconstruit un texte multiligne en conservant \n.

    C'est important pour nos regex ancrées en début de ligne (^).

    Args:
        lines: lignes dans l'ordre

    Returns:
        str
    """
    return "\n".join(lines)
