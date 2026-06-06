# -*- coding: utf-8 -*-
"""
layout_rebuild.py
=================

But :
-----
Reconstruire le texte OCR "comme l'œil humain le lit", à partir des tokens OCR.

Problème réel :
--------------
Tesseract renvoie des tokens (mots) avec :
- position (x, y)
- numéro de ligne OCR (line_num) parfois fiable, parfois non
- confiance

Mais pour appliquer nos regex (ancres/stops) et extraire un libellé,
on a besoin d'un "texte reconstruit" propre.

Règle canon (ce que tu as validé) :
-----------------------------------
✅ fusion technique = concaténer les tokens en ordre Y→X (haut→bas puis gauche→droite)
✅ conserver les retours ligne "\\n" (important pour détecter ancres en début de ligne)
❌ interdiction de "réécriture" (ne pas déplacer, ne pas reformuler)

Ce module est "neutre" :
------------------------
Il ne connaît pas P1..P6.
Il reconstruit juste le texte.

Sorties :
---------
- lignes (liste str)
- texte complet (str avec \\n)
- infos debug (positions, etc. optionnel)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple, Iterable, Optional

from ocr.ocr_engine import OCRPageResult, OCRToken


@dataclass
class RebuiltLine:
    """
    Une ligne reconstruite :
    - y_key : clé de regroupement vertical (approx y)
    - tokens : tokens triés gauche→droite
    - text : texte final de la ligne
    """
    y_key: int
    tokens: List[OCRToken]
    text: str


def _cluster_tokens_by_y(tokens: List[OCRToken], y_tolerance: int = 10) -> Dict[int, List[OCRToken]]:
    """
    Regroupe les tokens par "lignes" en utilisant la coordonnée y.

    Pourquoi ?
    ----------
    OCR peut donner line_num, mais ce n'est pas toujours fiable.
    On reconstruit une ligne en regroupant les tokens dont le y est proche.

    Args:
        tokens: liste OCRToken
        y_tolerance: tolérance verticale en pixels

    Returns:
        dict y_key -> tokens appartenant à cette ligne
    """
    clusters: Dict[int, List[OCRToken]] = {}

    # On parcourt les tokens, on les affecte au cluster y existant le plus proche
    for t in tokens:
        y = t.bbox[1]
        assigned_key: Optional[int] = None
        for key in clusters.keys():
            if abs(y - key) <= y_tolerance:
                assigned_key = key
                break
        if assigned_key is None:
            clusters[y] = [t]
        else:
            clusters[assigned_key].append(t)

    return clusters


def _split_two_column_line(
    y_key: int,
    toks_sorted: List[OCRToken],
    x_gap_space: int,
    col_split_threshold: int = 100,
    ) -> List[Tuple[int, List[OCRToken]]]:
    """
    CORRECTION 2 — tableau 2 colonnes.

    Quand une ligne OCR contient un grand gap X (> col_split_threshold pixels),
    c'est la signature d'un tableau 2 colonnes dont les tokens sont mélangés
    sur la même ligne Y par Tesseract.

    → On scinde en 2 segments distincts :
        segment gauche  = colonne étiquette (ex: "LIBELLE")
        segment droite  = colonne valeur    (ex: le libellé réel)

    Chaque segment devient une ligne indépendante dans la sortie.
    Le décalage Y synthétique (+1) garantit l'ordre haut→bas dans le tri final.

    Args:
        col_split_threshold: gap X minimum en pixels pour déclencher la scission.
                             100px ≈ 1/25 de la largeur d'une page A4 à 350 DPI.
                             Valeur abaissée de 200 à 100 pour mieux capturer
                             les tableaux compacts des fiches navette.
    """
    result: List[Tuple[int, List[OCRToken]]] = []
    current_group: List[OCRToken] = []
    prev_right: Optional[int] = None
    split_offset = 0  # compteur de segments (pour décalage Y synthétique)

    for tok in toks_sorted:
        x, y, w, h = tok.bbox
        if prev_right is None:
            current_group.append(tok)
            prev_right = x + w
            continue

        gap = x - prev_right
        if gap >= col_split_threshold and current_group:
            # Grand gap → scission : le groupe courant devient une ligne
            result.append((y_key + split_offset, current_group))
            split_offset += 1
            current_group = [tok]
            prev_right = x + w
        else:
            current_group.append(tok)
            prev_right = x + w

    if current_group:
        result.append((y_key + split_offset, current_group))

    # Si pas de scission → retourner tel quel (1 seul groupe)
    return result


def _build_line_text(toks_sorted: List[OCRToken], x_gap_space: int) -> str:
    """Construit le texte d'une ligne à partir de tokens triés par X."""
    parts: List[str] = []
    prev_right: Optional[int] = None
    for tok in toks_sorted:
        x, y, w, h = tok.bbox
        if prev_right is None:
            parts.append(tok.text)
            prev_right = x + w
            continue
        gap = x - prev_right
        if gap >= x_gap_space:
            parts.append(" ")
        parts.append(tok.text)
        prev_right = x + w
    return "".join(parts).strip()


def rebuild_page_lines(
    page: OCRPageResult,
    *,
    y_tolerance: int = 10,
    x_gap_space: int = 12,
    col_split_threshold: int = 100,
) -> List[RebuiltLine]:
    """
    Reconstruit les lignes d'une page OCR.

    Étapes :
    --------
    1) regrouper tokens par ligne (y proche)
    2) trier les lignes par y (haut->bas)
    3) pour chaque ligne : trier tokens par x (gauche->droite)
    4) CORRECTION 2 : si grand gap X → scinder en 2 lignes (tableau 2 colonnes)
    5) reconstruire la phrase en insérant des espaces quand l'écart x est grand

    Args:
        page: OCRPageResult
        y_tolerance: tolérance regroupement vertical (px)
        x_gap_space: gap X minimum pour insérer un espace (px)
        col_split_threshold: gap X pour détecter 2 colonnes et scinder (px)

    Returns:
        liste de RebuiltLine
    """
    clusters = _cluster_tokens_by_y(page.tokens, y_tolerance=y_tolerance)
    y_keys = sorted(clusters.keys())

    # Collecte de tous les segments (y_key_synth, tokens)
    all_segments: List[Tuple[int, List[OCRToken]]] = []

    for y_key in y_keys:
        toks = clusters[y_key]
        toks_sorted = sorted(toks, key=lambda t: t.bbox[0])
        segments = _split_two_column_line(
            y_key, toks_sorted, x_gap_space, col_split_threshold
        )
        all_segments.extend(segments)

    # Re-trier par y synthétique (haut→bas, ordre de scission préservé)
    all_segments.sort(key=lambda s: s[0])

    rebuilt: List[RebuiltLine] = []
    for y_key_synth, toks_seg in all_segments:
        line_text = _build_line_text(toks_seg, x_gap_space)
        if line_text:
            rebuilt.append(RebuiltLine(
                y_key=y_key_synth,
                tokens=toks_seg,
                text=line_text,
            ))

    return rebuilt


def rebuild_document_text(
    pages: List[OCRPageResult],
    *,
    y_tolerance: int = 10,
    x_gap_space: int = 12,
    keep_page_separators: bool = True,
) -> Tuple[List[str], str]:
    """
    Reconstruit le texte complet sur plusieurs pages (ex : page 1 + 2).

    Règle canon :
    -------------
    - on conserve les "\\n" entre lignes
    - on peut ajouter un séparateur entre pages (optionnel) pour debug

    Returns:
        (lines, full_text)
        - lines : toutes les lignes dans l'ordre
        - full_text : concat lignes avec \\n
    """
    all_lines: List[str] = []

    for idx, page in enumerate(pages):
        rebuilt_lines = rebuild_page_lines(page, y_tolerance=y_tolerance, x_gap_space=x_gap_space)
        for rl in rebuilt_lines:
            if rl.text:
                all_lines.append(rl.text)

        if keep_page_separators and idx < len(pages) - 1:
            # Séparateur de page utile pour debug (pas obligatoire)
            all_lines.append("----- PAGE_BREAK -----")

    full_text = "\n".join(all_lines)
    return all_lines, full_text
