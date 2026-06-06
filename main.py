# -*- coding: utf-8 -*-
"""
main.py
=======

Point d'entrée unique du projet.

Explication :
----------------------------
Quand tu lances :
    python main.py
Python exécute CE fichier.

Ce fichier fait 3 choses :
1) Vérifie que les dossiers de base existent
2) Configure le multiprocess (important sous Windows)
3) Lance la GUI (Tkinter)

Pourquoi mp.freeze_support() ?
------------------------------
Sous Windows, multiprocessing a besoin d'une protection pour éviter
que le script se relance en boucle dans chaque processus.
"""

from __future__ import annotations

import multiprocessing as mp
from pathlib import Path

from config.global_config import PROJECT_ROOT, LOG_DIR
from gui.app import run_gui


def ensure_dirs():
    """
    Crée les dossiers standards si absents.
    """
    Path(PROJECT_ROOT).mkdir(parents=True, exist_ok=True)
    Path(LOG_DIR).mkdir(parents=True, exist_ok=True)


def main():
    ensure_dirs()
    run_gui()


if __name__ == "__main__":
    # Support packaging EXE + multiprocess Windows
    mp.freeze_support()
    main()
