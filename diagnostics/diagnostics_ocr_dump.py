# -*- coding: utf-8 -*-
"""
diagnostics_ocr_dump.py
=======================

But :
-----
Outil de debug pour "voir ce que voit l'OCR".

Quand l'utiliser ?
------------------
- Un libellé n'est pas détecté
- Une regex semble correcte mais ne matche pas
- Un PDF flou / étrange
- Analyse terrain avant amélioration regex

Ce script produit :
-------------------
1) dump_words.csv  -> tous les tokens OCR (coordonnées + texte)
2) dump_lines.txt  -> lignes reconstruites (ordre lecture humain)

Usage :
-------
python diagnostics/diagnostics_ocr_dump.py "C:\\pdfs\\mon.pdf" --out C:\\debug

Sortie :
--------
C:\\debug\\
   dump_words.csv
   dump_lines.txt
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from config.global_config import OCR_DPI_DEFAULT
from ocr.ocr_engine import ocr_pdf_pages
from ocr.layout_rebuild import rebuild_document_text
from utils.text_cleaning import clean_lines_basic


def dump_words(pages, out_csv: Path) -> None:
    """
    Sauvegarde tous les tokens OCR avec coordonnées.
    Itère sur les OCRPageResult (pas une liste plate).
    """
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["page", "text", "x", "y", "w", "h", "conf"])
        for pr in pages:
            page_idx = getattr(pr, "page_index", "")
            for tok in getattr(pr, "tokens", []):
                x, y, w, h = tok.bbox
                writer.writerow([page_idx, tok.text, x, y, w, h, tok.conf])


def dump_lines(lines, out_txt: Path) -> None:
    """
    Sauvegarde lignes reconstruites (ordre lecture humain).
    """
    with out_txt.open("w", encoding="utf-8") as f:
        for ln in lines:
            f.write(ln + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Dump OCR (tokens + lignes)")
    parser.add_argument("pdf",  help="PDF à analyser")
    parser.add_argument("--out", default="ocr_dump_out", help="Dossier sortie")
    parser.add_argument("--dpi", type=int, default=OCR_DPI_DEFAULT, help="DPI OCR")
    args = parser.parse_args()

    pdf_path = Path(args.pdf)
    if not pdf_path.exists():
        print("❌ PDF introuvable :", pdf_path)
        return

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"🔎 OCR pages 1–2 : {pdf_path.name}")
    pages = ocr_pdf_pages(str(pdf_path), page_indices=[0, 1], dpi=args.dpi)

    total_tokens = sum(len(getattr(pr, "tokens", [])) for pr in pages)
    print(f"   Tokens OCR récupérés : {total_tokens}")

    # Dump CSV (tokens + coordonnées)
    csv_path = out_dir / "dump_words.csv"
    dump_words(pages, csv_path)
    print("✔ dump_words.csv écrit")

    # Reconstruction lignes ordre Y→X (lecture humain)
    lines, _full_text = rebuild_document_text(pages)
    lines = clean_lines_basic(lines)

    txt_path = out_dir / "dump_lines.txt"
    dump_lines(lines, txt_path)
    print("✔ dump_lines.txt écrit")

    print("\n📂 Dossier sortie :", out_dir.resolve())


if __name__ == "__main__":
    main()
