# -*- coding: utf-8 -*-
"""
ocr_quality.py
==============

But :
-----
Mesurer la "qualité" d'un texte OCR de façon simple et reproductible,
pour aider :
- la règle zéro (OCR illisible / vide)
- les garde-fous (validation CRS)
- le logging (audit)

Rappel (cas d'école) :
----------------------
Un texte OCR peut contenir :
- beaucoup de symboles, dates, tirets, tableaux
- très peu de lettres
=> il ne faut pas le prendre comme libellé.

On calcule donc des indicateurs :
- nb tokens OCR
- nb lignes
- longueur totale
- ratio lettres / caractères
- densité "alpha" (lettres)

Ce module est neutre :
----------------------
Il ne connaît pas P1..P6.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List

from ocr.ocr_engine import OCRPageResult, OCRToken


@dataclass
class OCRQuality:
    """
    Indicateurs OCR simples pour audit et décisions.

    - token_count : nb tokens (après filtre conf)
    - line_count : nb lignes reconstruites non vides
    - char_count : nb caractères
    - letter_count : nb lettres (A-Z + accents éventuels)
    - letter_ratio : letter_count / max(char_count,1)
    - has_enough_text : bool heuristique (utile pour règle zéro)
    """
    token_count: int
    line_count: int
    char_count: int
    letter_count: int
    letter_ratio: float
    has_enough_text: bool


def count_letters(s: str) -> int:
    """
    Compte les lettres (alpha) dans une chaîne.

    On utilise str.isalpha() qui couvre aussi les lettres accentuées.
    """
    return sum(1 for c in (s or "") if c.isalpha())


def compute_quality_from_text(lines: List[str]) -> OCRQuality:
    """
    Calcule des indicateurs à partir de lignes reconstruites.

    Args:
        lines: lignes dans l'ordre (déjà nettoyées des vides)

    Returns:
        OCRQuality
    """
    text = "\n".join([ln for ln in lines if ln and ln.strip()])
    char_count = len(text)
    letter_count = count_letters(text)
    letter_ratio = (letter_count / char_count) if char_count > 0 else 0.0

    # heuristique simple : du texte existe si on a au moins 2 lignes + 30 caractères
    line_count = sum(1 for ln in lines if ln and ln.strip())
    has_enough_text = (line_count >= 2) and (char_count >= 30) and (letter_ratio >= 0.15)

    return OCRQuality(
        token_count=0,  # rempli plus bas si besoin
        line_count=line_count,
        char_count=char_count,
        letter_count=letter_count,
        letter_ratio=letter_ratio,
        has_enough_text=has_enough_text,
    )


def compute_quality_from_pages(pages: List[OCRPageResult], rebuilt_lines: List[str]) -> OCRQuality:
    """
    Calcule la qualité OCR à partir des pages + lignes reconstruites.

    On combine :
    - token_count = total tokens sur pages
    - line_count/ratio = sur texte reconstruit

    Args:
        pages: pages OCR
        rebuilt_lines: lignes reconstruites (avec \\n conservés)

    Returns:
        OCRQuality
    """
    token_count = sum(len(p.tokens) for p in pages)

    q = compute_quality_from_text(rebuilt_lines)
    q.token_count = token_count

    # heuristique un peu plus stricte si token_count trop faible
    if token_count < 10:
        q.has_enough_text = False

    return q
