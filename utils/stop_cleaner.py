# -*- coding: utf-8 -*-
"""
stop_cleaner.py
===============

But :
-----
Appliquer les règles STOP de manière standardisée.

Rappel (cas d'école) :
----------------------
On a 3 niveaux de STOP (tu l'as formalisé) :

1) STOP_GLOBAL :
   - si une ligne EST une rubrique/stop -> on la jette ET on arrête la capture.
   - exemple : "ACTIONS CORRECTIVES" en début de ligne => stop immédiat.

2) INLINE_STOP :
   - si un stop apparaît au milieu d'une ligne -> on coupe la ligne avant le stop.
   - exemple : "Tôle larmée ...   SIGNATURE :" -> garder seulement avant SIGNATURE.

3) POST_STRIP :
   - après avoir reconstruit le libellé, on purifie encore :
   - supprimer toute trace résiduelle (surtout STOP EDF absolu).

Pourquoi ce module ?
--------------------
Pour éviter de recoder 6 fois les mêmes règles,
et garantir "zéro fuite" dans toutes les priorités.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Pattern, Tuple


@dataclass
class StopDecision:
    """
    Résultat d'application STOP sur un bloc.

    - stopped: True si un STOP_GLOBAL a été rencontré (on doit arrêter la capture)
    - stop_line_index: index de la ligne stop (utile debug)
    - cleaned_lines: lignes conservées / coupées (prêtes à être concaténées)
    - stop_hit: nom/label optionnel (pour audit)
    """
    stopped: bool
    stop_line_index: Optional[int]
    cleaned_lines: List[str]
    stop_hit: Optional[str] = None


def apply_inline_stop(line: str, inline_stop_re: Optional[Pattern[str]]) -> str:
    """
    Coupe une ligne au premier match inline_stop_re.

    Args:
        line: ligne texte
        inline_stop_re: regex stop intra-ligne (ou None)

    Returns:
        ligne coupée (ou identique si pas de stop)
    """
    if not line or inline_stop_re is None:
        return line or ""
    m = inline_stop_re.search(line)
    if not m:
        return line
    # on coupe au début du match
    cut_pos = m.start()
    return line[:cut_pos].rstrip()


def apply_stop_rules(
    lines: List[str],
    *,
    stop_global_re: Optional[Pattern[str]] = None,
    inline_stop_re: Optional[Pattern[str]] = None,
    max_lines: Optional[int] = None,
    max_chars: Optional[int] = None,
    stop_label: str = "STOP",
) -> StopDecision:
    """
    Applique STOP_GLOBAL + INLINE_STOP à un bloc de lignes.

    Logique :
    ---------
    - On parcourt les lignes dans l'ordre
    - Si STOP_GLOBAL match une ligne :
        -> on stoppe, on n'inclut pas cette ligne
    - Sinon :
        -> on applique INLINE_STOP (coupe au besoin)
        -> on garde la ligne si non vide
    - On respecte max_lines et max_chars pour éviter dérives

    Args:
        lines: lignes candidates (dans l'ordre)
        stop_global_re: regex "ligne stop"
        inline_stop_re: regex "stop intra-ligne"
        max_lines: limite de lignes conservées
        max_chars: limite de caractères cumulés
        stop_label: label audit

    Returns:
        StopDecision
    """
    cleaned: List[str] = []
    total_chars = 0

    for idx, ln in enumerate(lines):
        if not ln:
            continue

        # 1) STOP_GLOBAL : si la ligne est une rubrique stop -> arrêt immédiat
        if stop_global_re is not None and stop_global_re.search(ln):
            return StopDecision(
                stopped=True,
                stop_line_index=idx,
                cleaned_lines=cleaned,
                stop_hit=stop_label,
            )

        # 2) INLINE_STOP : couper si stop intra-ligne
        ln2 = apply_inline_stop(ln, inline_stop_re)
        if not ln2:
            continue

        # 3) Respecter limites
        cleaned.append(ln2)
        total_chars += len(ln2)

        if max_lines is not None and len(cleaned) >= max_lines:
            break
        if max_chars is not None and total_chars >= max_chars:
            break

    return StopDecision(
        stopped=False,
        stop_line_index=None,
        cleaned_lines=cleaned,
        stop_hit=None,
    )


def post_strip(text: str, post_strip_re: Optional[Pattern[str]]) -> str:
    """
    Purge finale : supprime toute trace résiduelle d'un motif interdit.

    Exemple : STOP EDF absolu.
    Si le STOP apparaît encore dans le texte final,
    on le retire complètement (et tout ce qui suit si besoin).

    Args:
        text: texte extrait
        post_strip_re: regex de purge (ou None)

    Returns:
        texte purifié
    """
    if not text:
        return ""
    if post_strip_re is None:
        return text.strip()

    # On supprime toutes les occurrences du motif.
    # (On pourrait aussi couper au premier match si tu préfères.)
    cleaned = post_strip_re.sub("", text)
    return cleaned.strip()
