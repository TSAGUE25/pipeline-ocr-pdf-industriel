# -*- coding: utf-8 -*-
"""
global_config.py
================
Constantes globales du projet.
"""

from pathlib import Path

# ============================================================
# CHEMINS PROJET
# ============================================================

# Racine du projet (remonte 2 niveaux depuis config/)
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Dossier logs
LOG_DIR = PROJECT_ROOT / "logs"

# ============================================================
# OCR — TESSERACT
# ============================================================

OCR_DPI_DEFAULT = 350
OCR_LANG = "fra+eng"

# Chemin Tesseract — installé dans le profil utilisateur (sans droits admin)
# À adapter si Tesseract est installé ailleurs sur votre machine.
TESSERACT_CMD = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# ============================================================
# LIMITES SÉCURITÉ EXTRACTION
# ============================================================

MAX_CAPTURE_LINES = 6
MAX_CAPTURE_CHARS = 500

# ============================================================
# VALIDATION TEXTE (CRS)
# ============================================================

MIN_LIBELLE_LENGTH = 10
MIN_LETTER_RATIO = 0.5

# ============================================================
# RUNTIME / PARALLÉLISME
# ============================================================

DEFAULT_WORKERS = 6
MAX_WORKERS = 10

# ============================================================
# MODES QUARANTAINE
# ============================================================

QUARANTINE_COPY = "COPY"
QUARANTINE_MOVE = "MOVE"
DEFAULT_QUARANTINE_MODE = QUARANTINE_COPY

# ============================================================
# FLAGS DEBUG
# ============================================================

DEBUG_SAVE_OCR_DUMP = False
DEBUG_SAVE_INTERMEDIATE = False

# ============================================================
# SORTIES STANDARDISÉES
# ============================================================

EXCEL_SHEET_NAME = "Extraction"
JSON_ENCODING = "utf-8"
