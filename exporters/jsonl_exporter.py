# -*- coding: utf-8 -*-
"""
jsonl_exporter.py
=================

But :
-----
Exporter un audit JSON ligne à ligne (JSONL).

Pourquoi JSONL (cas d'école) :
------------------------------
- 1 ligne = 1 PDF
- facile à parser (streaming)
- adapté aux gros volumes (100k PDF)
- permet de garder les champs debug sans polluer Excel

Format :
--------
Chaque ligne est un objet JSON (dict) :
{"Fichier": "...", "Priorité": "P4", "Libellé": "...", ...}

Ce module est neutre :
----------------------
Il ne connaît pas OCR/GUI.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Dict, Optional
import json
from datetime import datetime


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def export_to_jsonl(
    rows: List[Dict],
    jsonl_path: str,
    *,
    add_header_line: bool = True,
) -> str:
    """
    Exporte une liste de résultats en JSONL.

    Args:
        rows: liste de dict (résultats)
        jsonl_path: chemin du fichier .jsonl
        add_header_line: ajouter une première ligne "_meta" (utile audit)

    Returns:
        chemin du fichier écrit
    """
    out = Path(jsonl_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    with out.open("w", encoding="utf-8") as f:
        if add_header_line:
            meta = {
                "_meta": True,
                "created_at": _now_iso(),
                "rows": len(rows),
            }
            f.write(json.dumps(meta, ensure_ascii=False) + "\n")

        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    return str(out)
