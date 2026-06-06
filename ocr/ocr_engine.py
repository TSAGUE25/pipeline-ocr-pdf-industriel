# -*- coding: utf-8 -*-
"""
ocr_engine.py
=============
But :
-----
Fournir un "moteur OCR" réutilisable par toutes les priorités.
Ce module fait UNIQUEMENT de l'OCR :
- ouvrir PDF
- rasteriser une page en image
- lancer Tesseract (pytesseract)
- récupérer les tokens + positions + confiance

Ce module NE doit PAS :
- contenir des règles métier (P1..P6)
- contenir des regex d'ancres/stops
- décider si le texte est un libellé ou non

Dépendances :
-------------
- fitz (PyMuPDF) pour rendre une page PDF en image
- PIL (Pillow) pour manipuler l'image
- pytesseract pour OCR

Installation :
--------------
pip install pymupdf pillow pytesseract

Note Windows :
--------------
Tesseract doit être installé et accessible.
Si Tesseract n'est pas dans le PATH, configurer TESSERACT_CMD
dans config/global_config.py.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import List, Optional, Tuple, Iterable, Union

import fitz  # PyMuPDF
from PIL import Image
import pytesseract

# ============================================================
# Configuration Tesseract automatique
# ============================================================
# Si TESSERACT_CMD est défini dans global_config.py ET que
# le fichier existe → on configure pytesseract automatiquement.
# Sinon on suppose que Tesseract est dans le PATH système.

try:
    from config.global_config import TESSERACT_CMD
    if TESSERACT_CMD and os.path.isfile(TESSERACT_CMD):
        pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD
except (ImportError, AttributeError):
    pass  # TESSERACT_CMD non défini → Tesseract doit être dans le PATH


@dataclass
class OCRToken:
    """
    Un token OCR = un mot (ou fragment) reconnu par Tesseract.
    - text : le texte reconnu
    - conf : confiance (0..100) donnée par Tesseract
    - bbox : (x, y, w, h) en pixels, dans l'image de la page
    - line_num : identifiant de ligne OCR (utile pour reconstruire)
    """
    text: str
    conf: int
    bbox: Tuple[int, int, int, int]
    line_num: int


@dataclass
class OCRPageResult:
    """
    Résultat OCR d'une page :
    - page_index : index 0-based (0=page1)
    - width/height : dimensions image
    - tokens : liste des OCRToken
    """
    page_index: int
    width: int
    height: int
    tokens: List[OCRToken]


def render_pdf_page_to_image(pdf_path: str, page_index: int, dpi: int = 350) -> Image.Image:
    """
    Convertit une page PDF en image (PIL RGB).
    """
    doc = fitz.open(pdf_path)
    try:
        page = doc.load_page(page_index)
        zoom = dpi / 72.0  # PDF = 72 dpi logique
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat, alpha=False)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        return img
    finally:
        doc.close()


def _safe_page_indices(pdf_path: str, page_indices: Iterable[int]) -> List[int]:
    """
    Filtre les pages hors limites (évite crash si PDF n'a qu'une page).
    """
    doc = fitz.open(pdf_path)
    try:
        n_pages = doc.page_count
    finally:
        doc.close()

    out: List[int] = []
    for p in page_indices:
        if isinstance(p, int) and 0 <= p < n_pages:
            out.append(p)
    return out


def ocr_page_tokens(
    pdf_path: str,
    page_index: int,
    dpi: int,
    lang: str = "fra+eng",
    min_conf: int = 0,
    tesseract_cmd: Optional[str] = None,
    tesseract_config: Optional[str] = None,
) -> OCRPageResult:
    """
    Lance Tesseract sur une page et renvoie les tokens OCR + positions.
    """
    if tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    img = render_pdf_page_to_image(pdf_path, page_index, dpi=dpi)
    data = pytesseract.image_to_data(
        img,
        lang=lang,
        config=tesseract_config or "",
        output_type=pytesseract.Output.DICT,
    )

    tokens: List[OCRToken] = []
    n = len(data.get("text", []))
    for i in range(n):
        txt = (data["text"][i] or "").strip()
        try:
            conf = int(float(data["conf"][i]))
        except Exception:
            conf = -1

        if not txt:
            continue
        if conf < min_conf:
            continue

        x = int(data["left"][i])
        y = int(data["top"][i])
        w = int(data["width"][i])
        h = int(data["height"][i])
        line_num = int(data.get("line_num", [0] * n)[i])

        tokens.append(OCRToken(text=txt, conf=conf, bbox=(x, y, w, h), line_num=line_num))

    return OCRPageResult(
        page_index=page_index,
        width=img.width,
        height=img.height,
        tokens=tokens,
    )


def ocr_pdf_pages(
    pdf_path: str,
    page_indices: List[int],
    dpi: int = 350,
    lang: str = "fra+eng",
    min_conf: int = 0,
    tesseract_cmd: Optional[str] = None,
    tesseract_config: Optional[str] = None,
) -> List[OCRPageResult]:
    """
    OCR de plusieurs pages d'un PDF.
    """
    page_indices = _safe_page_indices(pdf_path, page_indices)
    results: List[OCRPageResult] = []
    for p in page_indices:
        results.append(
            ocr_page_tokens(
                pdf_path=pdf_path,
                page_index=p,
                dpi=dpi,
                lang=lang,
                min_conf=min_conf,
                tesseract_cmd=tesseract_cmd,
                tesseract_config=tesseract_config,
            )
        )
    return results


def run_ocr(
    pdf_path: str,
    pages: Union[int, Iterable[int]] = (0, 1),
    dpi: int = 350,
    lang: str = "fra+eng",
    min_conf: int = 0,
    tesseract_cmd: Optional[str] = None,
    tesseract_config: Optional[str] = None,
) -> List[OCRPageResult]:
    """
    API stable OCR (façade publique).
    - pages peut être : 0 ; [0,1] ; (0,1)
    - tesseract_config : ex "--oem 1 --psm 6"
    """
    if isinstance(pages, int):
        page_list = [pages]
    else:
        page_list = list(pages)

    return ocr_pdf_pages(
        pdf_path=pdf_path,
        page_indices=page_list,
        dpi=dpi,
        lang=lang,
        min_conf=min_conf,
        tesseract_cmd=tesseract_cmd,
        tesseract_config=tesseract_config,
    )
