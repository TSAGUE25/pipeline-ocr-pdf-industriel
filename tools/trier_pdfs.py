# -*- coding: utf-8 -*-
"""
trier_pdfs.py
=============
Copie les PDFs de PDF_complet/ vers PDF_tries/
Structure cible : PDF_tries/FOURNISSEUR/ANNEE/fichier.pdf

- Fournisseur normalisé en MAJUSCULE
- Plusieurs BLOCs/lots → fusionnés dans un seul dossier fournisseur
- Copie uniquement, rien n'est supprimé
- Collisions de noms : suffix __2, __3... (comme quarantine)
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "PDF_complet"
DST = Path(__file__).resolve().parent.parent / "PDF_tries"


def safe_dst(dst_dir: Path, filename: str) -> Path:
    """Retourne un chemin sans collision (ajoute __2, __3... si nécessaire)."""
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    candidate = dst_dir / filename
    i = 2
    while candidate.exists():
        candidate = dst_dir / f"{stem}__{i}{suffix}"
        i += 1
    return candidate


def main():
    if not SRC.exists():
        print(f"ERREUR : dossier source introuvable : {SRC}")
        sys.exit(1)

    DST.mkdir(parents=True, exist_ok=True)

    pdfs = list(SRC.rglob("*.pdf"))
    total = len(pdfs)
    print(f"PDFs trouvés : {total}")
    print(f"Source  : {SRC}")
    print(f"Cible   : {DST}")
    print("-" * 60)

    copied = 0
    skipped = 0
    collisions = 0
    errors = 0

    for i, pdf in enumerate(sorted(pdfs), 1):
        try:
            # Chemin relatif depuis PDF_complet/
            rel = pdf.relative_to(SRC)
            parts = rel.parts  # (BLOC X, lot, fournisseur, annee, fichier.pdf)

            if len(parts) < 3:
                skipped += 1
                continue

            # Fournisseur = niveau 3 (index 2), normalisé MAJUSCULE
            fournisseur = parts[2].upper()

            if len(parts) >= 5:
                # Structure standard : BLOC/lot/fournisseur/annee/fichier.pdf
                annee = parts[3]
                filename = parts[4]
            elif len(parts) == 4:
                # Structure courte : BLOC/lot/fournisseur/fichier.pdf (sans annee)
                annee = "_sans_annee"
                filename = parts[3]
            else:
                skipped += 1
                continue

            dst_dir = DST / fournisseur / annee
            dst_dir.mkdir(parents=True, exist_ok=True)

            dst_file = safe_dst(dst_dir, filename)
            if dst_file.name != filename:
                collisions += 1

            shutil.copy2(str(pdf), str(dst_file))
            copied += 1

            if i % 1000 == 0 or i == total:
                pct = i / total * 100
                print(f"  {i:>6}/{total}  ({pct:5.1f}%)  copié : {copied}  collisions : {collisions}  erreurs : {errors}")

        except Exception as e:
            errors += 1
            print(f"  ERREUR {pdf.name} : {e}")

    print("-" * 60)
    print(f"Terminé.")
    print(f"  Copiés    : {copied}")
    print(f"  Collisions: {collisions}")
    print(f"  Ignorés   : {skipped}")
    print(f"  Erreurs   : {errors}")
    print(f"  Dossier   : {DST}")


if __name__ == "__main__":
    main()
