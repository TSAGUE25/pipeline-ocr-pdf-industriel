# -*- coding: utf-8 -*-
"""
run_folder.py
=============

Mode batch sans GUI.

Usage :
-------
python run_folder.py --input pdfs/ --output-dir out/

Options :
---------
--output-dir   dossier de sortie (Excel + JSONL + état)
--quarantine   dossier quarantaine (défaut : output-dir/quarantine)
--qmode        COPY ou MOVE (défaut : COPY)
--dpi          DPI OCR (défaut : 350)
"""

from __future__ import annotations

import argparse
from pathlib import Path

from pipeline.batch_processor import BatchConfig, BatchProcessor
from pipeline.quarantine import QuarantineConfig


def main():
    parser = argparse.ArgumentParser(description="Extracteur libellés batch (sans GUI)")

    parser.add_argument("--input", required=True, help="Dossier PDF ou fichier PDF")
    parser.add_argument("--output-dir", default="output", help="Dossier de sortie")
    parser.add_argument("--quarantine", default=None, help="Dossier quarantaine")
    parser.add_argument("--qmode", default="COPY", choices=["COPY", "MOVE"], help="Mode quarantaine")
    parser.add_argument("--dpi", type=int, default=350, help="DPI OCR")

    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print("Dossier/fichier introuvable :", input_path)
        return

    output_dir = Path(args.output_dir)
    quarantine_dir = Path(args.quarantine) if args.quarantine else output_dir / "quarantine"

    print("Scan :", input_path)

    cfg = BatchConfig(
        input_paths=[str(input_path)],
        output_dir=str(output_dir),
        ocr_dpi=args.dpi,
        quarantine=QuarantineConfig(root_dir=quarantine_dir, mode=args.qmode),
    )

    processor = BatchProcessor(cfg)
    results = processor.run()

    ok = sum(1 for r in results if str(r.get("OK", "")).upper() == "OUI")
    print(f"\nTermine : {len(results)} PDFs traites, {ok} OK, {len(results) - ok} KO")
    print("Sortie :", output_dir)


if __name__ == "__main__":
    main()
