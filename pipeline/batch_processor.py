# -*- coding: utf-8 -*-
"""
pipeline.batch_processor
========================

BatchProcessor = orchestration séquentielle "audit-ready".

Rôles :
- résoudre input_paths -> PDF
- OCR pages 1–2 (via ocr.ocr_engine.run_ocr)
- reconstruire les lignes OCR (tokens -> lignes, ordre Y→X)
- exécuter le PriorityRunner (P1..P6 + règle zéro)
- gérer quarantaine (QuarantineManager)
- enregistrer l'état pour reprise (state_store)
- exporter Excel + JSONL audit

Conformité CDC :
- Sortie : Libellé, Priorité, Méthode, Statut, Raison,
           Nom fichier, Référence fournisseur, Année, Chemin
- Quarantaine si OK = NON (règle zéro incluse)
- Pas de logique métier P1..P6 ici
- Pas de dépendances fantômes
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
import time
import traceback

from exporters.excel_exporter import export_to_excel
from exporters.jsonl_exporter import export_to_jsonl
from pipeline.priority_runner import PriorityRunner
from pipeline.quarantine import QuarantineManager, QuarantineConfig
from pipeline.state_store import RunState, load_state, save_state, mark_processed, mark_error
from ocr.ocr_engine import run_ocr
from utils.text_cleaning import clean_lines_basic


# ============================================================
# Helpers internes
# ============================================================

def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _empty_run_state() -> RunState:
    """Crée un RunState vide avec timestamps corrects (fallback)."""
    now = _now_iso()
    return RunState(
        processed=set(),
        errors={},
        created_at=now,
        last_update=now,
    )


def _default_quarantine_config() -> QuarantineConfig:
    """
    QuarantineConfig par défaut.
    root_dir est obligatoire dans QuarantineConfig → on fournit un chemin sûr.
    """
    return QuarantineConfig(root_dir=Path("quarantine"), mode="COPY")


# ============================================================
# Config Batch
# ============================================================

@dataclass
class BatchConfig:
    input_paths: List[str]
    output_dir: str

    # OCR
    ocr_pages: Tuple[int, int] = (0, 1)   # pages 1–2 (index 0-based)
    ocr_dpi: int = 350
    ocr_lang: str = "fra+eng"
    ocr_min_conf: int = 0
    tesseract_cmd: Optional[str] = None

    # pipeline
    runner: Dict[str, Any] = field(default_factory=dict)

    # quarantine
    quarantine: QuarantineConfig = field(default_factory=_default_quarantine_config)

    # state (reprise)
    state_path: Optional[str] = None


# ============================================================
# Helpers OCR -> lignes (ordre Y→X, conforme CDC)
# ============================================================

def _tokens_to_lines(tokens: Sequence[Any]) -> List[str]:
    """
    Regroupe les tokens OCR par line_num Tesseract,
    puis trie chaque ligne par coordonnée X (gauche→droite).
    Ordre global = Y→X = ordre de lecture humain.
    """
    by_line: Dict[int, List[Any]] = {}
    for t in tokens:
        ln = int(getattr(t, "line_num", 0))
        by_line.setdefault(ln, []).append(t)

    lines: List[str] = []
    for ln in sorted(by_line.keys()):
        row_sorted = sorted(by_line[ln], key=lambda z: int(getattr(z, "bbox")[0]))
        s = " ".join((getattr(z, "text") or "").strip() for z in row_sorted).strip()
        if s:
            lines.append(s)
    return lines


def _ocr_pdf_as_lines(pdf_path: str, cfg: BatchConfig) -> Dict[int, List[str]]:
    """
    Lance l'OCR sur cfg.ocr_pages.
    Retourne : {page_index: [lignes nettoyées]}
    """
    page_results = run_ocr(
        pdf_path=pdf_path,
        pages=cfg.ocr_pages,
        dpi=cfg.ocr_dpi,
        lang=cfg.ocr_lang,
        min_conf=cfg.ocr_min_conf,
        tesseract_cmd=cfg.tesseract_cmd,
    )

    out: Dict[int, List[str]] = {}
    for pr in page_results:
        tokens = getattr(pr, "tokens", [])
        lines = _tokens_to_lines(tokens)
        lines = clean_lines_basic(lines)
        out[int(getattr(pr, "page_index", 0))] = lines
    return out


# ============================================================
# Batch Processor
# ============================================================

class BatchProcessor:

    def __init__(self, cfg: BatchConfig) -> None:
        self.cfg = cfg
        self.output_dir = Path(cfg.output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.runner = PriorityRunner()
        self.quarantine_mgr = QuarantineManager(cfg.quarantine)
        self._stop_requested = False

        # État reprise (arrêt/relance)
        self.state: Optional[RunState] = None
        if cfg.state_path:
            try:
                self.state = load_state(Path(cfg.state_path))
            except Exception:
                self.state = _empty_run_state()

    # ----------------------------------------------------------
    # Contrôle externe (GUI)
    # ----------------------------------------------------------

    def request_stop(self) -> None:
        """Demande un arrêt propre (bouton Stop de la GUI)."""
        self._stop_requested = True

    # ----------------------------------------------------------
    # Itération PDF
    # ----------------------------------------------------------

    def iter_pdf_files(self) -> Iterable[str]:
        """Résout cfg.input_paths (fichiers ou dossiers) -> chemins PDF."""
        for p in self.cfg.input_paths:
            path = Path(p)
            if path.is_file() and path.suffix.lower() == ".pdf":
                yield str(path)
            elif path.is_dir():
                for pdf in sorted(path.rglob("*.pdf")):
                    yield str(pdf)

    # ----------------------------------------------------------
    # État reprise
    # ----------------------------------------------------------

    def _already_done(self, pdf_path: str) -> bool:
        if not self.state:
            return False
        try:
            return pdf_path in self.state.processed
        except Exception:
            return False

    def _mark_done(self, pdf_path: str) -> None:
        if not self.state:
            return
        try:
            mark_processed(self.state, pdf_path)
        except Exception:
            pass
        if self.cfg.state_path:
            try:
                save_state(Path(self.cfg.state_path), self.state)
            except Exception:
                pass

    def _mark_failed(self, pdf_path: str) -> None:
        if not self.state:
            return
        try:
            mark_error(self.state, pdf_path, "ERREUR")
        except Exception:
            pass
        if self.cfg.state_path:
            try:
                save_state(Path(self.cfg.state_path), self.state)
            except Exception:
                pass

    # ----------------------------------------------------------
    # Traitement d'un PDF
    # ----------------------------------------------------------

    def process_one(self, pdf_path: str) -> Dict[str, Any]:
        """
        Traite un PDF complet :
        1) OCR pages 1–2 -> lignes (ordre Y→X)
        2) PriorityRunner P1..P6 + règle zéro
        3) Quarantaine si KO (OK = NON)
        4) Retourne dict conforme CDC (Libellé, Priorité, Statut, etc.)
        """
        t0 = time.time()

        # Résultat de base (conforme aux colonnes CDC)
        base_result: Dict[str, Any] = {
            "Fichier":               Path(pdf_path).name,
            "Chemin":                pdf_path,
            "Référence fournisseur": "",
            "Année":                 "",
            "Indice":                "",
            "Priorité":              "",
            "Libellé":               "",
            "OK":                    "NON",
            "Raison":                "",
            "Ancre":                 "",
            "Stop":                  "",
            "Quarantaine":           "NON",
            "Quarantaine_sous_dossier": "",
            "Erreur":                "",
            "Duree_s":               0.0,
        }

        try:
            # 1) Extraction texte : fitz en priorite, Tesseract en fallback
            import fitz as _fitz
            _doc = _fitz.open(pdf_path)
            _fitz_text = "\n".join(
                _doc[i].get_text() for i in range(min(2, len(_doc)))
            )
            _doc.close()
            _fitz_lines = [
                ln.strip() for ln in _fitz_text.splitlines() if ln.strip()
            ]
            _fitz_useful = sum(1 for c in _fitz_text if c.isalpha())
            if _fitz_useful >= 150:
                all_lines = _fitz_lines
                full_text = _fitz_text
            else:
                lines_by_page = _ocr_pdf_as_lines(pdf_path, self.cfg)
                all_lines = []
                for page_idx in sorted(lines_by_page.keys()):
                    all_lines.extend(lines_by_page[page_idx])
                full_text = "\n".join(all_lines)

            # 2) PriorityRunner P1..P6 (+ règle zéro interne)
            res = self.runner.run(
                lines=all_lines,
                full_text=full_text,
                pdf_path=pdf_path,
            )
            if not isinstance(res, dict):
                raise RuntimeError("PriorityRunner.run() doit renvoyer un dict.")

            base_result.update(res)

            # 3) Quarantaine si KO (OK = NON, conforme CDC)
            if str(base_result.get("OK", "")).upper() == "NON":
                reason = (
                    base_result.get("Raison")
                    or base_result.get("Priorité")
                    or "QUARANTAINE"
                )
                try:
                    self.quarantine_mgr.quarantine(pdf_path, reason=str(reason))
                    base_result["Quarantaine"] = "OUI"
                    base_result["Quarantaine_sous_dossier"] = str(reason)
                except Exception:
                    pass

            self._mark_done(pdf_path)

        except Exception as e:
            base_result["OK"]     = "NON"
            base_result["Raison"] = "ERREUR_PIPELINE"
            base_result["Erreur"] = f"{type(e).__name__}: {e}"
            base_result["Quarantaine"] = "OUI"
            base_result["Quarantaine_sous_dossier"] = "REGLE_ZERO/PDF_ERROR"
            # on stocke la trace complète pour audit
            base_result["Trace"] = traceback.format_exc()
            self._mark_failed(pdf_path)

            try:
                self.quarantine_mgr.quarantine(pdf_path, reason="REGLE_ZERO/PDF_ERROR")
            except Exception:
                pass

        base_result["Duree_s"] = round(time.time() - t0, 3)
        return base_result

    # ----------------------------------------------------------
    # Lancement batch complet
    # ----------------------------------------------------------

    def run(self) -> List[Dict[str, Any]]:
        """
        Exécute le batch séquentiellement sur tous les PDF.
        Le multiprocessing est piloté côté GUI (workers).
        """
        results: List[Dict[str, Any]] = []

        for pdf_path in self.iter_pdf_files():
            if self._stop_requested:
                break
            if self._already_done(pdf_path):
                continue
            r = self.process_one(pdf_path)
            results.append(r)

        # Export Excel (résultats + stats)
        try:
            excel_path = str(self.output_dir / "extraction.xlsx")
            export_to_excel(results, excel_path)
        except Exception:
            pass

        # Export JSONL (audit complet)
        try:
            jsonl_path = str(self.output_dir / "audit.jsonl")
            export_to_jsonl(results, jsonl_path)
        except Exception:
            pass

        return results
