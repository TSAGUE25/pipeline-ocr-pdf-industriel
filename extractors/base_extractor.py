# -*- coding: utf-8 -*-
"""
base_extractor.py
=================
Classe de base et dataclass de résultat pour tous les extracteurs P1..P6.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class ExtractResult:
    pdf_path: str
    file_name: str
    priority: str
    label: str
    ok: bool
    reason: Optional[str]
    anchor_hit: Optional[str]
    stop_hit: Optional[str]
    debug: Optional[dict] = field(default=None)


class BaseExtractor:
    name: str = ""

    def extract(
        self,
        *,
        lines: List[str],
        full_text: str,
        pdf_path: str,
        logger=None,
    ) -> ExtractResult:
        raise NotImplementedError(
            f"L'extracteur '{self.name}' doit implémenter extract()"
        )
