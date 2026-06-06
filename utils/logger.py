# -*- coding: utf-8 -*-
"""
logger.py
=========

But :
-----
Fournir un logger simple et standardisé pour tout le projet.

Pourquoi c'est important (cas d'école) :
----------------------------------------
- Quand tu traites 100 000 PDF, tu dois savoir :
  * quel fichier a échoué
  * pourquoi (CRS KO, NO_ANCHOR, OCR_EMPTY, etc.)
  * si un fallback a été utilisé (neuraltolerance)
- En multiprocess (workers), le logging peut devenir chaotique.
  On garde donc un logger "simple" :
  - console
  - fichier log global

Ce module ne connaît pas P1..P6 :
--------------------------------
Il fournit des fonctions de log.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from config.global_config import LOG_DIR


def setup_logger(
    name: str = "ocr_engine",
    log_file: Optional[Path] = None,
    level: int = logging.INFO,
) -> logging.Logger:
    """
    Configure et retourne un logger.

    Règles :
    - ajoute un handler console
    - ajoute un handler fichier (si fourni)
    - évite de dupliquer les handlers si appelé plusieurs fois

    Args:
        name: nom du logger
        log_file: chemin du fichier log (optionnel). Si None => LOG_DIR/<name>.log
        level: niveau logging

    Returns:
        logging.Logger
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)

    # Empêche propagation double (sinon messages répétés)
    logger.propagate = False

    # Si déjà configuré, on ne rajoute pas de handlers
    if logger.handlers:
        return logger

    fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(processName)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler
    ch = logging.StreamHandler()
    ch.setLevel(level)
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    # File handler
    if log_file is None:
        log_file = LOG_DIR / f"{name}.log"
    try:
        fh = logging.FileHandler(str(log_file), encoding="utf-8")
        fh.setLevel(level)
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    except Exception:
        # Si on ne peut pas écrire, on continue avec console uniquement
        logger.warning("Impossible d'initialiser le fichier log : %s", log_file)

    return logger


def log_fallback(logger: logging.Logger, pdf_path: str, priority: str, detail: str) -> None:
    """
    Trace explicitement l'usage d'un fallback (neuraltolerance).
    C'est une exigence audit (tu l'as demandée).

    Args:
        logger: logger
        pdf_path: fichier concerné
        priority: ex "P1"
        detail: message
    """
    logger.info("[FALLBACK] %s | %s | %s", priority, Path(pdf_path).name, detail)
