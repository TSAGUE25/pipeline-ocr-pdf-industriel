# -*- coding: utf-8 -*-
"""
pipeline/quarantine.py
Quarantaine des PDF (copie/déplacement).
"""

from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import shutil


@dataclass(frozen=True)
class QuarantineConfig:
    root_dir: Path
    mode: str = "COPY"

    def __post_init__(self) -> None:
        m = (self.mode or "").upper().strip()
        if m not in {"COPY", "MOVE"}:
            raise ValueError("QuarantineConfig.mode doit être 'COPY' ou 'MOVE'")
        object.__setattr__(self, "mode", m)


def quarantine_file(pdf_path, qcfg: QuarantineConfig, subdir: str) -> Path:
    src = Path(pdf_path)
    if not src.exists():
        raise FileNotFoundError(f"Fichier introuvable: {src}")

    dst_dir = (qcfg.root_dir / Path(subdir)).resolve()
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / src.name

    if dst.exists():
        stem, suf = src.stem, src.suffix
        i = 1
        while True:
            cand = dst_dir / f"{stem}__{i}{suf}"
            if not cand.exists():
                dst = cand
                break
            i += 1

    if qcfg.mode == "MOVE":
        shutil.move(str(src), str(dst))
    else:
        shutil.copy2(str(src), str(dst))

    return dst


class QuarantineManager:
    def __init__(self, quarantine_root_or_cfg, mode: str = "COPY") -> None:
        if isinstance(quarantine_root_or_cfg, QuarantineConfig):
            self.cfg = quarantine_root_or_cfg
        else:
            self.cfg = QuarantineConfig(root_dir=Path(quarantine_root_or_cfg), mode=mode)

    def quarantine(self, pdf_path, reason: str) -> Path:
        return quarantine_file(pdf_path=pdf_path, qcfg=self.cfg, subdir=reason)
