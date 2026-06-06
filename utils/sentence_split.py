# -*- coding: utf-8 -*-
"""
sentence_split.py
=================

But :
-----
Couper un texte à la "première phrase" de façon robuste.

Pourquoi c'est difficile ?
--------------------------
En OCR, une "phrase" peut contenir :
- des décimaux : 3.5mm (le point n'est PAS fin de phrase)
- des sigles : "HK." "TGE/TCE" (le point peut être une abréviation)
- des listes : "A) ... ; B) ..." (pas forcément phrase classique)
- des % et / et \\

Notre règle canon :
-------------------
✅ on coupe à la première phrase UNIQUEMENT quand la fin de phrase est crédible
✅ on ne coupe PAS sur un point qui ressemble à un décimal ou une abréviation technique
✅ on conserve l'ordre et la ponctuation telle que l'œil humain voit

Ce module ne contient pas de règles P1..P6 :
-------------------------------------------
Il fournit juste une fonction utilitaire.
"""

from __future__ import annotations

import re
from typing import Optional

# Fin de phrase candidate : . ! ?
# mais on veut éviter les faux EoS : décimaux, "mm.", "kg.", etc.
EOS_CANDIDATE_RE = re.compile(r"[.!?]")

# Décimal : chiffre . chiffre
DECIMAL_DOT_RE = re.compile(r"\d\.\d")

# Abréviations "courtes" (ex: "HK.", "mm.", "N°.")
# Heuristique : 1 à 3 lettres avant le point + espace après
SHORT_ABBR_RE = re.compile(r"\b[A-Za-zÀ-ÖØ-öø-ÿ]{1,3}\.\s")

# Point dans une référence : "FAC-08-00420-A." ou "FNC43A," -> souvent pas EoS
# Ici on évite surtout les points collés à des codes (heuristique)
CODELIKE_DOT_RE = re.compile(r"\b[A-Z]{1,5}[-_0-9A-Z]{2,}\.\b")


def first_sentence(text: str, *, max_len: int = 300) -> str:
    """
    Retourne la première phrase "robuste".

    Stratégie simple :
    ------------------
    - on cherche le premier caractère candidat (. ! ?)
    - on vérifie qu'il ne s'agit pas :
        * d'un décimal 3.5
        * d'une abréviation courte "mm."
        * d'un code-like avec point
    - si OK : on coupe là (incluant la ponctuation)
    - sinon : on continue
    - garde une limite max_len (sécurité)

    Args:
        text: texte d'entrée
        max_len: limite pour éviter de parcourir des pavés énormes

    Returns:
        première phrase ou texte tronqué si aucune fin de phrase crédible
    """
    if not text:
        return ""

    s = text.strip()

    # Sécurité : limiter la zone analysée
    scan = s[: max_len]

    for m in EOS_CANDIDATE_RE.finditer(scan):
        pos = m.start()
        # fenêtre locale pour vérifier contextes
        left = scan[max(0, pos - 10) : pos + 10]

        # 1) décimal
        if DECIMAL_DOT_RE.search(left):
            continue

        # 2) abréviation courte
        # on regarde un peu après le point pour voir "X. "
        right_window = scan[max(0, pos - 5) : min(len(scan), pos + 5)]
        if SHORT_ABBR_RE.search(right_window):
            continue

        # 3) code-like avec point
        if CODELIKE_DOT_RE.search(scan[max(0, pos - 20) : min(len(scan), pos + 20)]):
            continue

        # Si on arrive ici : fin de phrase crédible
        return scan[: pos + 1].strip()

    # Si aucune fin de phrase crédible : retourner le texte (ou sa version limitée)
    return scan.strip()
