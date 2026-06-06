# -*- coding: utf-8 -*-
"""
state_store.py
==============

But :
-----
Gérer l'état "ARRÊT + REPRISE" (resume) pour le batch.

Exigence (cas d'école) :
------------------------
- GUI avec bouton "Arrêt"
- on doit sauvegarder ce qui a déjà été fait
- au redémarrage, on doit pouvoir reprendre sans retraiter

Approche simple et robuste :
----------------------------
- un fichier JSON d'état dans le dossier de sortie :
    output_dir / run_state.json

Contenu minimal :
-----------------
{
  "processed": ["C:/.../A.pdf", "C:/.../B.pdf"],
  "errors": {"C:/.../X.pdf": "PDF_ERROR"},
  "created_at": "...",
  "last_update": "..."
}

Ce module ne connaît pas P1..P6 :
--------------------------------
Il stocke juste des chemins.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Set
import json
from datetime import datetime


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


@dataclass
class RunState:
    processed: Set[str]
    errors: Dict[str, str]
    created_at: str
    last_update: str

    def to_jsonable(self) -> dict:
        return {
            "processed": sorted(self.processed),
            "errors": dict(self.errors),
            "created_at": self.created_at,
            "last_update": self.last_update,
        }


def load_state(state_path: Path) -> RunState:
    """
    Charge l'état depuis state_path.
    Si inexistant, crée un état vide.
    """
    if not state_path.exists():
        now = _now_iso()
        return RunState(processed=set(), errors={}, created_at=now, last_update=now)

    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
        processed  = set(data.get("processed", []))
        errors     = dict(data.get("errors", {}))
        created_at = data.get("created_at", _now_iso())
        last_update = data.get("last_update", _now_iso())
        return RunState(
            processed=processed,
            errors=errors,
            created_at=created_at,
            last_update=last_update,
        )
    except Exception:
        # si le JSON est corrompu, on repart sur un état neuf (sans bloquer)
        now = _now_iso()
        return RunState(processed=set(), errors={}, created_at=now, last_update=now)


def save_state(state_path: Path, state: RunState) -> None:
    """
    Sauvegarde l'état (atomique simple).
    """
    state.last_update = _now_iso()
    tmp = state_path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(state.to_jsonable(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    tmp.replace(state_path)


def mark_processed(state: RunState, pdf_path: str) -> None:
    state.processed.add(pdf_path)


def mark_error(state: RunState, pdf_path: str, reason: str) -> None:
    state.errors[pdf_path] = reason


# ============================================================
# API "StateStore" (wrapper) — pour stabiliser les imports
# ============================================================

class StateStore:
    """
    Wrapper orienté "objet" autour de RunState + load/save.
    Fournit une API stable à BatchProcessor (et à la GUI).
    """

    def __init__(self, state_path: Path):
        self.state_path = Path(state_path)
        self.state: RunState = load_state(self.state_path)

    def save(self) -> None:
        save_state(self.state_path, self.state)

    def is_processed(self, pdf_path: str) -> bool:
        return pdf_path in self.state.processed

    def mark_processed(self, pdf_path: str) -> None:
        mark_processed(self.state, pdf_path)

    def mark_error(self, pdf_path: str, reason: str) -> None:
        mark_error(self.state, pdf_path, reason)
