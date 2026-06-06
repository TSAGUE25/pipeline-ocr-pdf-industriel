# -*- coding: utf-8 -*-
"""
Package ocr.

On évite d'importer des sous-modules ici, pour ne pas casser la structure
quand une dépendance ou un nom public n'est pas encore stabilisé.
"""
# ocr/__init__.py
from .ocr_engine import run_ocr

__all__ = ["run_ocr"]
