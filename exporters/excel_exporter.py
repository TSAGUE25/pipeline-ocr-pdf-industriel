# -*- coding: utf-8 -*-
"""
excel_exporter.py
=================
Export des résultats en Excel (.xlsx).
"""

from __future__ import annotations
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime

from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet


DEFAULT_COLUMNS = [
    "Fichier", "Chemin", "Référence fournisseur", "Année", "Indice",
    "Priorité", "Libellé", "OK", "Raison", "Ancre", "Stop",
    "Quarantaine", "Quarantaine_sous_dossier",
]


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _safe_str(x) -> str:
    return "" if x is None else str(x)


def _auto_width(ws: Worksheet, max_rows: int = 2000) -> None:
    col_widths = {}
    for row in ws.iter_rows(min_row=1, max_row=min(ws.max_row, max_rows)):
        for cell in row:
            v = "" if cell.value is None else str(cell.value)
            col_widths[cell.column] = max(col_widths.get(cell.column, 0), len(v))
    for col, w in col_widths.items():
        ws.column_dimensions[get_column_letter(col)].width = min(max(w + 2, 10), 80)


def _build_stats(rows: List[Dict]) -> Dict:
    stats = {"TOTAL": len(rows), "OK": 0, "KO": 0, "QUARANTAINE": 0}
    by_priority = {}
    for r in rows:
        ok = str(r.get("OK", "")).upper() == "OUI"
        if ok:
            stats["OK"] += 1
        else:
            stats["KO"] += 1
        if str(r.get("Quarantaine", "")).upper() == "OUI":
            stats["QUARANTAINE"] += 1
        p = r.get("Priorité", "") or ""
        by_priority[p] = by_priority.get(p, 0) + 1
    for p, n in sorted(by_priority.items()):
        stats[f"PRIORITE_{p}"] = n
    return stats


def export_to_excel(
    rows: List[Dict],
    excel_path: str,
    *,
    columns: Optional[List[str]] = None,
    add_stats_sheet: bool = True,
) -> str:
    columns = columns or DEFAULT_COLUMNS
    wb = Workbook()

    ws = wb.active
    ws.title = "Libelles"
    ws.append(columns)
    for r in rows:
        ws.append([_safe_str(r.get(c, "")) for c in columns])
    _auto_width(ws)

    if add_stats_sheet:
        ws2 = wb.create_sheet("Statistiques")
        ws2.append(["Clé", "Valeur"])
        ws2.append(["Créé le", _now_iso()])
        for k, v in _build_stats(rows).items():
            ws2.append([k, v])
        _auto_width(ws2)

    out = Path(excel_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(out))
    return str(out)


# Classe wrapper pour compatibilité imports
class ExcelExporter:
    def __init__(self, cfg: dict = None, output_dir: str = "."):
        self.cfg = cfg or {}
        self.output_dir = output_dir

    def export(self, rows, filename: str = "resultats.xlsx") -> str:
        out_path = str(Path(self.output_dir) / filename)
        return export_to_excel(rows, out_path)
