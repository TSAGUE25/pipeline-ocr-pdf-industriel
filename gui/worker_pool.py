# -*- coding: utf-8 -*-
"""
worker_pool.py — V2.1
======================
Corrections vs V2 :
  1. Auto-detection Tesseract (Program Files, PATH)
  2. FITZ_MIN_USEFUL = 30 (evite faux positifs scans)
  3. OCR X23 : image_to_data() + reconstruction Y->X (PSM=11, DPI=350)
  4. PAGE 1 SEULEMENT (max_pages=1 — X23 Ecart 5)
  5. LINE_Y_TOL = 7px (benchmark TKF — pas 12)
  6. clean_ocr_artifacts() sur texte fitz
  7. stat_cb(ok, ko, quar) remonte les stats a la GUI
  8. fitz_useful et Source_OCR remontés dans chaque résultat
"""
from __future__ import annotations

import io
import multiprocessing as mp
import os
import shutil
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Callable, Dict, List, Optional, Any, Tuple

import fitz
import pytesseract
from PIL import Image

from pipeline.priority_runner import PriorityRunner
from pipeline.quarantine import quarantine_file, QuarantineConfig
from pipeline.state_store import load_state, save_state, mark_processed, mark_error

# =============================================================================
# AUTO-DETECTION TESSERACT
# =============================================================================

_TESSERACT_CANDIDATES = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    r"C:\Users\Public\Tesseract-OCR\tesseract.exe",
]


def _find_tesseract() -> Optional[str]:
    for path in _TESSERACT_CANDIDATES:
        if os.path.isfile(path):
            return path
    return shutil.which("tesseract")


_TESSERACT_CMD = _find_tesseract()
if _TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = _TESSERACT_CMD

# =============================================================================
# CONSTANTES
# =============================================================================

OCR_DPI_DEFAULT = 350
OCR_LANG        = "fra+eng"
FITZ_MIN_USEFUL = 30    # < 30 lettres utiles → scan → OCR obligatoire
LINE_Y_TOL      = 7     # px — regroupement Y (benchmark TKF gagnant)

# =============================================================================
# NETTOYAGE OCR (import depuis utils)
# =============================================================================

try:
    from utils.text_cleaning import clean_ocr_artifacts
except ImportError:
    import re as _re
    def clean_ocr_artifacts(t: str) -> str:
        if not t:
            return ""
        t = _re.sub(r'[\u201c\u201d\u00ab\u00bb]', '"', t)
        t = _re.sub(r'[\u2018\u2019]', "'", t)
        t = _re.sub(r'[\$#\*=~]{3,}|\.{4,}', " ", t)
        return _re.sub(r"\s+", " ", t).strip()

# =============================================================================
# OCR X23
# =============================================================================

def _page_to_pil(page: fitz.Page, dpi: int) -> Image.Image:
    zoom = dpi / 72.0
    pix  = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    return Image.open(io.BytesIO(pix.tobytes("png")))


def _ocr_tokens(image: Image.Image) -> List[Dict]:
    try:
        data = pytesseract.image_to_data(
            image, lang=OCR_LANG,
            config="--oem 1 --psm 11",
            output_type=pytesseract.Output.DICT,
        )
    except Exception:
        return []
    tokens = []
    for i in range(len(data["text"])):
        text = (data["text"][i] or "").strip()
        if not text:
            continue
        try:
            conf = float(data["conf"][i])
        except (ValueError, TypeError):
            conf = 0.0
        tokens.append({
            "text"  : text,
            "left"  : int(data["left"][i]),
            "top"   : int(data["top"][i]),
            "width" : int(data["width"][i]),
            "height": int(data["height"][i]),
            "conf"  : conf,
        })
    return tokens


def _tokens_to_lines(tokens: List[Dict], y_tol: int = LINE_Y_TOL) -> List[str]:
    """Reconstruction Y→X : tri haut→bas puis gauche→droite."""
    if not tokens:
        return []
    tokens_s = sorted(tokens, key=lambda t: (t["top"] + t["height"] / 2, t["left"]))
    groups: List[List[Dict]] = []
    cur: List[Dict]          = []
    cur_y                    = -9999.0

    for tok in tokens_s:
        mid_y = tok["top"] + tok["height"] / 2
        if abs(mid_y - cur_y) <= y_tol and cur:
            cur.append(tok)
        else:
            if cur:
                groups.append(cur)
            cur   = [tok]
            cur_y = mid_y
    if cur:
        groups.append(cur)

    lines = []
    for g in groups:
        line = " ".join(t["text"] for t in sorted(g, key=lambda t: t["left"])).strip()
        if line:
            lines.append(line)
    return lines


def _ocr_pdf_x23(pdf_path: str, dpi: int, max_pages: int = 1) -> Tuple[List[str], str]:
    """
    OCR X23 : image_to_data + reconstruction Y→X.
    max_pages=1 (X23 Ecart 5 — page 1 seulement).
    """
    all_lines: List[str] = []
    try:
        doc = fitz.open(pdf_path)
        for idx in range(min(max_pages, len(doc))):
            img    = _page_to_pil(doc[idx], dpi)
            tokens = _ocr_tokens(img)
            all_lines.extend(_tokens_to_lines(tokens))
        doc.close()
    except Exception:
        pass
    return all_lines, "\n".join(all_lines)

# =============================================================================
# PARAMS WORKER
# =============================================================================

@dataclass
class WorkerParams:
    dpi:             int = OCR_DPI_DEFAULT
    quarantine_dir:  str = ""
    quarantine_mode: str = "COPY"

# =============================================================================
# WORKER (top-level pour multiprocessing)
# =============================================================================

def _process_one_pdf(args: Dict[str, Any]) -> Dict:
    """
    Pipeline complet pour 1 PDF :
      1. fitz text layer (page 1)
      2. Si insuffisant → OCR X23 (image_to_data Y→X, 350 DPI, page 1)
      3. Si OCR vide → fallback OCR brut (PSM 6)
      4. PriorityRunner (P1A → P1B → P1C → … → REGLE_ZERO)
      5. Quarantaine si demandé
    """
    pdf_path: str  = args["pdf_path"]
    params:   Dict = args["params"]
    dpi           = int(params.get("dpi", OCR_DPI_DEFAULT))
    qdir          = params.get("quarantine_dir", "")
    qmode         = params.get("quarantine_mode", "COPY")

    # Reconfigurer Tesseract dans le sous-process
    _cmd = _find_tesseract()
    if _cmd:
        pytesseract.pytesseract.tesseract_cmd = _cmd

    fitz_useful = 0
    source      = "vide"

    try:
        # ── Etape 1 : text layer fitz (page 1 seulement) ─────────────────
        doc       = fitz.open(pdf_path)
        fitz_text = doc[0].get_text() if len(doc) > 0 else ""
        doc.close()
        fitz_useful = sum(1 for c in fitz_text if c.isalpha())

        if fitz_useful >= FITZ_MIN_USEFUL:
            fitz_text = clean_ocr_artifacts(fitz_text)
            lines     = [ln.strip() for ln in fitz_text.splitlines() if ln.strip()]
            full_text = fitz_text
            source    = "fitz"
        else:
            # ── Etape 2 : OCR X23 (image_to_data + Y→X) ──────────────────
            lines, full_text = _ocr_pdf_x23(pdf_path, dpi=dpi, max_pages=1)
            source = "ocr_x23"

            # ── Etape 3 : fallback OCR brut si vide ──────────────────────
            if not full_text.strip():
                try:
                    doc = fitz.open(pdf_path)
                    img = _page_to_pil(doc[0], dpi)
                    doc.close()
                    raw   = pytesseract.image_to_string(
                        img, lang=OCR_LANG, config="--oem 1 --psm 6"
                    ) or ""
                    raw   = clean_ocr_artifacts(raw)
                    lines     = [ln.strip() for ln in raw.splitlines() if ln.strip()]
                    full_text = raw
                    source    = "ocr_brut"
                except Exception:
                    lines, full_text = [], ""

        # ── Etape 4 : PriorityRunner ──────────────────────────────────────
        out = PriorityRunner().run(
            lines=lines,
            full_text=full_text,
            pdf_path=pdf_path,
            source_ocr=source,
            fitz_useful=fitz_useful,
        )

        # ── Etape 5 : Quarantaine ─────────────────────────────────────────
        if qdir and str(out.get("Quarantaine", "")).upper() == "OUI":
            try:
                quarantine_file(
                    pdf_path,
                    QuarantineConfig(root_dir=Path(qdir), mode=qmode),
                    str(out.get("Quarantaine_sous_dossier", "REGLE_ZERO/UNKNOWN")),
                )
            except Exception:
                pass

        return out

    except Exception as e:
        return {
            "Fichier"                  : Path(pdf_path).name,
            "Chemin"                   : pdf_path,
            "Référence fournisseur"    : "",
            "Année"                    : "",
            "Indice"                   : "",
            "Priorité"                 : "ERREUR",
            "Libellé"                  : "",
            "OK"                       : "NON",
            "Raison"                   : f"WORKER_EXCEPTION: {type(e).__name__}: {e}",
            "Ancre"                    : "",
            "Stop"                     : "",
            "Quarantaine"              : "OUI",
            "Quarantaine_sous_dossier" : "REGLE_ZERO/PDF_ERROR",
            "Source_OCR"               : "erreur",
            "fitz_useful"              : fitz_useful,
        }

# =============================================================================
# WORKER POOL
# =============================================================================

class WorkerPool:
    """
    Pool multiprocessing contrôlé par la GUI.
    stat_cb(nb_ok, nb_ko, nb_quar) — mis à jour à chaque PDF.
    """

    def __init__(
        self,
        *,
        workers:         int  = 6,
        dpi:             int  = OCR_DPI_DEFAULT,
        output_dir:      str,
        quarantine_dir:  Optional[str] = None,
        quarantine_mode: str  = "COPY",
        progress_cb:     Optional[Callable[[int, int], None]] = None,
        log_cb:          Optional[Callable[[str], None]] = None,
        stat_cb:         Optional[Callable[[int, int, int], None]] = None,
        stop_flag:       Optional[Callable[[], bool]] = None,
    ):
        self.workers     = max(1, int(workers))
        self.dpi         = int(dpi)
        self.output_dir  = Path(output_dir)
        self.progress_cb = progress_cb
        self.log_cb      = log_cb
        self.stat_cb     = stat_cb
        self.stop_flag   = stop_flag or (lambda: False)

        self.params = WorkerParams(
            dpi             = self.dpi,
            quarantine_dir  = quarantine_dir or "",
            quarantine_mode = quarantine_mode,
        )

        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.output_dir / "run_state.json"
        self.state      = load_state(self.state_path)

        cmd = _find_tesseract()
        self._log(f"Tesseract : {cmd}" if cmd else "AVERTISSEMENT : Tesseract introuvable !")

    def _log(self, msg: str) -> None:
        if self.log_cb:
            self.log_cb(msg)

    def run(self, pdf_paths: List[str]) -> List[Dict]:
        todo  = [p for p in pdf_paths if p not in self.state.processed]
        total = len(todo)

        if total == 0:
            self._log("Aucun fichier à traiter.")
            return []

        self._log(
            f"DÉMARRAGE — {total} PDFs | Workers: {self.workers} | DPI: {self.dpi}"
        )

        results:    List[Dict] = []
        done = nb_ok = nb_ko = nb_quar = 0
        chunk_size  = max(5, self.workers * 2)
        params_dict = asdict(self.params)

        for start in range(0, total, chunk_size):
            if self.stop_flag():
                self._log("Arrêt demandé.")
                break

            chunk    = todo[start: start + chunk_size]
            payloads = [{"pdf_path": p, "params": params_dict} for p in chunk]

            try:
                with mp.Pool(processes=self.workers) as pool:
                    for out in pool.imap_unordered(_process_one_pdf, payloads):
                        results.append(out)

                        ok_val   = str(out.get("OK",          "NON")).upper()
                        quar_val = str(out.get("Quarantaine", "NON")).upper()
                        priorite = str(out.get("Priorité",    "")).upper()

                        if ok_val == "OUI":
                            nb_ok += 1
                        elif quar_val == "OUI" or "REGLE_ZERO" in priorite:
                            nb_quar += 1
                        else:
                            nb_ko += 1

                        pdf_p = out.get("Chemin") or ""
                        if pdf_p:
                            mark_processed(self.state, pdf_p)

                        done += 1
                        if self.progress_cb:
                            self.progress_cb(done, total)
                        if self.stat_cb:
                            self.stat_cb(nb_ok, nb_ko, nb_quar)

            except Exception as e:
                self._log(f"Erreur chunk {start}: {e}")
                for p in chunk:
                    mark_error(self.state, p, "MP_ERROR")
            finally:
                try:
                    save_state(self.state_path, self.state)
                except Exception:
                    pass

        self._log(
            f"Terminé : {done}/{total} | OK={nb_ok} KO={nb_ko} QUAR={nb_quar}"
        )
        return results
