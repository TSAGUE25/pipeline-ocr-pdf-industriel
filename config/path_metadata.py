# -*- coding: utf-8 -*-
"""
path_metadata.py
================

But :
-----
Extraire les métadonnées depuis le CHEMIN du fichier (sans lire le PDF) :
- référence fournisseur (ex: XX2001, YR2721OMH0321CH, etc.)
- année (ex: 2008, 2014, 2017...)
- indice (ex: -A, -B, -CH-D...) si présent dans le nom
- chemin complet + dossier parent

Pourquoi c'est important (cas d'école) :
----------------------------------------
- C'est rapide (0 OCR)
- C'est fiable si l'arborescence est standard
- Ça enrichit la sortie Excel/JSON et aide au tri/quarantaine

Règles générales (robustes) :
-----------------------------
1) Année :
   - on cherche un segment dossier "19xx" ou "20xx" dans le chemin
2) Référence fournisseur :
   - par défaut : dossier juste AVANT l'année
   - fallback : si pas d'année, prendre dossier parent direct (configurable)
3) Indice :
   - depuis le nom de fichier (suffixes -A, -B, -C, -D, -CH-A...)
   - on garde le plus "long" et plausible

Ce module est neutre :
----------------------
Il ne connaît pas P1..P6.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple
import re

YEAR_DIR_RE = re.compile(r"^(19\d{2}|20\d{2})$")

# Indices typiques : -A, -B, -CH, -CH-A, -CH-D, etc.
# On capture la fin (après le dernier "-") ou un bloc "-CH-<X>"
INDEX_RE = re.compile(
    r"""
    (?ix)
    (?:^|[-_])(
        CH(?:[-_][A-Z0-9]{1,3})?      # CH ou CH-A / CH-D / CH-12
      | [A-Z]{1,2}\d{0,2}             # A, B, C, D, I, II (OCR parfois), A1...
      | \d{1,3}                       # 001 (rare)
    )$
    """,
    re.VERBOSE | re.IGNORECASE,
)

# On tente aussi un motif plus direct dans le nom complet (ex: "...-A.pdf")
INDEX_IN_FILENAME_RE = re.compile(
    r"""
    (?ix)
    [-_](CH[-_][A-Z0-9]{1,3}|CH|[A-Z]{1,2}\d{0,2})\.(pdf)$
    """,
    re.VERBOSE | re.IGNORECASE,
)


@dataclass
class PathMeta:
    pdf_path: str
    file_name: str
    parent_dir: str
    year: Optional[str]
    supplier_ref: Optional[str]
    indice: Optional[str]


def extract_year_from_path(p: Path) -> Optional[str]:
    """
    Cherche une année (19xx / 20xx) dans les segments du chemin.
    On prend la première trouvée en remontant depuis la fin (souvent plus fiable).
    """
    parts = list(p.parts)
    for seg in reversed(parts):
        if YEAR_DIR_RE.match(seg):
            return seg
    return None


def extract_supplier_ref_from_path(p: Path, year: Optional[str]) -> Optional[str]:
    """
    Référence fournisseur = dossier juste avant l'année, si année trouvée.
    Fallback : parent direct du PDF.
    """
    parts = list(p.parts)
    if year:
        # trouver l'index du segment année (le plus proche de la fin)
        for i in range(len(parts) - 1, -1, -1):
            if parts[i] == year:
                # dossier juste avant l'année
                if i - 1 >= 0:
                    return parts[i - 1]
                break
    # fallback : parent direct
    try:
        return p.parent.name or None
    except Exception:
        return None


def extract_index_from_filename(file_name: str) -> Optional[str]:
    """
    Extrait un indice depuis le nom de fichier (sans extension).

    Ex:
    - FAC-08-00420-A.pdf -> A
    - FAC-OMH-11-00083-CH-D.pdf -> CH-D (retourné sous forme "CH-D")
    """
    stem = Path(file_name).stem  # sans .pdf
    # Cas CH-*
    m = re.search(r"(?i)(?:^|[-_])(CH(?:[-_][A-Z0-9]{1,3})?)$", stem)
    if m:
        return m.group(1).replace("_", "-").upper()

    # Cas simple -A, -B, -C...
    m2 = re.search(r"(?i)(?:^|[-_])([A-Z]{1,2}\d{0,2})$", stem)
    if m2:
        return m2.group(1).upper()

    return None


def parse_path_metadata(pdf_path: str) -> PathMeta:
    """
    Parse métadonnées depuis un chemin complet.
    """
    p = Path(pdf_path)
    file_name = p.name
    parent_dir = str(p.parent)

    year = extract_year_from_path(p)
    supplier_ref = extract_supplier_ref_from_path(p, year)
    index = extract_index_from_filename(file_name)

    return PathMeta(
        pdf_path=str(p),
        file_name=file_name,
        parent_dir=parent_dir,
        year=year,
        supplier_ref=supplier_ref,
        indice=index,
    )
