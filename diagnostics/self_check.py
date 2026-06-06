# -*- coding: utf-8 -*-
"""
self_check.py
=============

But :
-----
Fournir un diagnostic automatique "avant run" pour vérifier que la machine est prête.

Pourquoi c'est utile (cas d'école) :
------------------------------------
Quand on déploie sur un poste Windows, les erreurs fréquentes sont :
- Tesseract non installé / non trouvé
- Langue fra/eng manquante
- OCR trop lent (DPI trop élevé)
- PDF impossible à lire / pages vides

Ce script :
----------
1) Vérifie la présence de pytesseract + binaire tesseract
2) Vérifie que les langues fra/eng sont disponibles
3) Si un PDF est fourni : fait un mini OCR page 1 et affiche un extrait

Usage :
-------
python diagnostics/self_check.py
python diagnostics/self_check.py "C:\\data\\pdfs\\test.pdf"
"""

from __future__ import annotations

import sys
from pathlib import Path

from config.global_config import OCR_LANG, OCR_DPI_DEFAULT
from ocr.ocr_engine import ocr_pdf_pages


def check_tesseract() -> bool:
    """
    Vérifie que pytesseract peut appeler le binaire tesseract.
    """
    try:
        import pytesseract
        version = pytesseract.get_tesseract_version()
        print(f"✅ Tesseract OK : {version}")
        return True
    except Exception as e:
        print("❌ Tesseract KO :")
        print("   ->", e)
        print("   Conseils :")
        print("   - installer Tesseract (Windows)")
        print("   - vérifier le PATH")
        print("   - ou configurer pytesseract.pytesseract.tesseract_cmd")
        return False


def check_languages() -> bool:
    """
    Vérifie les langues disponibles.
    """
    try:
        import pytesseract
        langs = pytesseract.get_languages(config="")
        needed = OCR_LANG.split("+")
        missing = [l for l in needed if l not in langs]
        if missing:
            print("⚠️ Langues manquantes :", missing)
            print("   Langues disponibles :", langs)
            return False
        print("✅ Langues OCR OK :", needed)
        return True
    except Exception as e:
        print("❌ Impossible de vérifier les langues :", e)
        return False


def quick_ocr_test(pdf_path: str) -> bool:
    """
    OCR rapide sur page 1 pour valider que le pipeline fonctionne.
    """
    p = Path(pdf_path)
    if not p.exists():
        print("❌ PDF introuvable :", pdf_path)
        return False

    try:
        print(f"🧪 OCR test sur : {p.name}")
        pages = ocr_pdf_pages(str(p), page_indices=[0], dpi=OCR_DPI_DEFAULT)

        total_tokens = sum(len(getattr(pr, "tokens", [])) for pr in pages)
        print(f"   Tokens OCR récupérés : {total_tokens}")

        # Afficher un extrait
        sample = " ".join(
            tok.text for pr in pages
            for tok in getattr(pr, "tokens", [])[:40]
            if tok.text
        ).strip()
        print("   Extrait :", sample[:300])
        return True

    except Exception as e:
        print("❌ OCR test échoué :", e)
        return False


def main() -> None:
    ok1 = check_tesseract()
    ok2 = check_languages()

    if len(sys.argv) >= 2:
        quick_ocr_test(sys.argv[1])

    if ok1 and ok2:
        print("\n✅ Machine prête pour lancer main.py")
    else:
        print("\n⚠️ Machine PAS totalement prête : corriger les points ci-dessus")


if __name__ == "__main__":
    main()
