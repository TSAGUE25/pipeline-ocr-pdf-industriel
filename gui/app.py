# -*- coding: utf-8 -*-
"""
app.py
======

Interface Tkinter professionnelle :
- Logs colorés (✅ vert / ❌ rouge / ⚠️ orange / 🔵 bleu)
- Barre de progression avec % + N/Total + ETA
- Stats live avec couleurs (OK vert / KO rouge / Quarantaine orange)
- Workers réglables (6→10) avec affichage temps réel
- Bouton STOP avec sauvegarde d'état (reprise garantie)
- Thème sombre professionnel
- Thread-safe (self.after pour tous les appels UI depuis thread)
"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import List, Dict, Optional

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from gui.worker_pool import WorkerPool
from exporters.excel_exporter import export_to_excel
from exporters.jsonl_exporter import export_to_jsonl


# ============================================================
# Palette couleurs
# ============================================================
C_BG        = "#1e1e2e"   # fond principal (bleu nuit)
C_BG2       = "#2a2a3e"   # fond secondaire (panneaux)
C_BG3       = "#313145"   # fond entrées
C_ACCENT    = "#7c6af7"   # violet (bouton principal)
C_ACCENT2   = "#5a4fd6"   # violet foncé (hover)
C_DANGER    = "#e06c75"   # rouge (Stop / KO)
C_SUCCESS   = "#98c379"   # vert (OK)
C_WARN      = "#e5c07b"   # orange (Quarantaine)
C_INFO      = "#61afef"   # bleu (info)
C_TEXT      = "#abb2bf"   # texte principal
C_TEXT2     = "#6b6f83"   # texte secondaire
C_BORDER    = "#414158"   # bordures


class App(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Extracteur Libellés — P1..P6 + Règle Zéro")
        self.geometry("1050x780")
        self.minsize(900, 650)
        self.configure(bg=C_BG)

        # État run
        self._stop_requested = False
        self._thread: Optional[threading.Thread] = None
        self._pool: Optional[WorkerPool] = None
        self._results: List[Dict] = []
        self._start_time: Optional[float] = None

        # Vars UI
        self.var_input_dir       = tk.StringVar(value="")
        self.var_output_excel    = tk.StringVar(value="")
        self.var_output_dir      = tk.StringVar(value=str(Path.cwd() / "output"))
        self.var_workers         = tk.IntVar(value=6)
        self.var_dpi             = tk.IntVar(value=350)
        self.var_quarantine_dir  = tk.StringVar(value="")
        self.var_quarantine_mode = tk.StringVar(value="COPY")

        # Stats
        self.var_ok    = tk.StringVar(value="0")
        self.var_ko    = tk.StringVar(value="0")
        self.var_quar  = tk.StringVar(value="0")
        self.var_total = tk.StringVar(value="0")
        self.var_pct   = tk.StringVar(value="0%")
        self.var_eta   = tk.StringVar(value="--:--")
        self.var_speed = tk.StringVar(value="0 PDF/min")

        self._apply_style()
        self._build_ui()

    # ============================================================
    # Style ttk
    # ============================================================
    def _apply_style(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        # Fond général
        style.configure(".",
            background=C_BG,
            foreground=C_TEXT,
            fieldbackground=C_BG3,
            insertcolor=C_TEXT,
            troughcolor=C_BG2,
            bordercolor=C_BORDER,
            darkcolor=C_BG2,
            lightcolor=C_BG3,
        )

        # Frame
        style.configure("TFrame", background=C_BG)
        style.configure("Card.TFrame", background=C_BG2, relief="flat")

        # LabelFrame
        style.configure("TLabelframe",
            background=C_BG2, bordercolor=C_BORDER, relief="flat")
        style.configure("TLabelframe.Label",
            background=C_BG2, foreground=C_ACCENT, font=("Segoe UI", 9, "bold"))

        # Label
        style.configure("TLabel", background=C_BG, foreground=C_TEXT, font=("Segoe UI", 9))
        style.configure("Title.TLabel", background=C_BG, foreground=C_TEXT,
                        font=("Segoe UI", 11, "bold"))
        style.configure("Stat.TLabel", background=C_BG2, font=("Segoe UI", 20, "bold"))
        style.configure("StatSub.TLabel", background=C_BG2, foreground=C_TEXT2,
                        font=("Segoe UI", 8))

        # Entry
        style.configure("TEntry",
            fieldbackground=C_BG3, foreground=C_TEXT, bordercolor=C_BORDER,
            insertcolor=C_TEXT, font=("Segoe UI", 9))
        style.map("TEntry", bordercolor=[("focus", C_ACCENT)])

        # Spinbox
        style.configure("TSpinbox",
            fieldbackground=C_BG3, foreground=C_TEXT, bordercolor=C_BORDER,
            arrowcolor=C_TEXT, font=("Segoe UI", 9))

        # Button principal
        style.configure("Accent.TButton",
            background=C_ACCENT, foreground="white",
            font=("Segoe UI", 10, "bold"), padding=(16, 8),
            borderwidth=0, relief="flat")
        style.map("Accent.TButton",
            background=[("active", C_ACCENT2), ("disabled", C_BG3)],
            foreground=[("disabled", C_TEXT2)])

        # Button Stop
        style.configure("Stop.TButton",
            background=C_DANGER, foreground="white",
            font=("Segoe UI", 10, "bold"), padding=(16, 8),
            borderwidth=0, relief="flat")
        style.map("Stop.TButton",
            background=[("active", "#c0535e"), ("disabled", C_BG3)],
            foreground=[("disabled", C_TEXT2)])

        # Button secondaire
        style.configure("Secondary.TButton",
            background=C_BG3, foreground=C_TEXT,
            font=("Segoe UI", 9), padding=(10, 6),
            borderwidth=0, relief="flat")
        style.map("Secondary.TButton",
            background=[("active", C_BORDER)])

        # Progressbar
        style.configure("TProgressbar",
            troughcolor=C_BG3, background=C_ACCENT,
            bordercolor=C_BG3, lightcolor=C_ACCENT, darkcolor=C_ACCENT,
            thickness=18)

        # Scale
        style.configure("TScale",
            background=C_BG, troughcolor=C_BG3,
            sliderthickness=18, sliderrelief="flat")
        style.map("TScale", background=[("active", C_ACCENT)])

        # Radiobutton
        style.configure("TRadiobutton",
            background=C_BG2, foreground=C_TEXT, font=("Segoe UI", 9))
        style.map("TRadiobutton", background=[("active", C_BG2)])

    # ============================================================
    # Construction UI
    # ============================================================
    def _build_ui(self):
        # ── En-tête ───────────────────────────────────────────
        hdr = tk.Frame(self, bg=C_BG2, pady=14)
        hdr.pack(fill="x")
        tk.Label(hdr, text="⚡ Extracteur de Libellés PDF",
                 bg=C_BG2, fg=C_ACCENT,
                 font=("Segoe UI", 16, "bold")).pack(side="left", padx=20)
        tk.Label(hdr, text="P1 · P2 · P3 · P4 · P5 · P6 + Règle Zéro",
                 bg=C_BG2, fg=C_TEXT2,
                 font=("Segoe UI", 10)).pack(side="left", padx=4)

        # ── Corps principal ────────────────────────────────────
        body = tk.Frame(self, bg=C_BG)
        body.pack(fill="both", expand=True, padx=16, pady=10)
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)
        body.rowconfigure(1, weight=1)

        # Colonne gauche : config + journal
        left = tk.Frame(body, bg=C_BG)
        left.grid(row=0, column=0, rowspan=2, sticky="nsew", padx=(0, 8))
        left.rowconfigure(1, weight=1)

        self._build_config(left)
        self._build_journal(left)

        # Colonne droite : stats + actions
        right = tk.Frame(body, bg=C_BG)
        right.grid(row=0, column=1, rowspan=2, sticky="nsew")
        right.rowconfigure(1, weight=1)

        self._build_stats_panel(right)
        self._build_actions(right)

    # ── Configuration ──────────────────────────────────────────
    def _build_config(self, parent):
        cfg = ttk.LabelFrame(parent, text="  📁  Configuration")
        cfg.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        p = {"padx": 10, "pady": 4}

        def entry_row(frame, label, var, btn_text, btn_cmd, row):
            tk.Label(frame, text=label, bg=C_BG2, fg=C_TEXT2,
                     font=("Segoe UI", 8)).grid(row=row, column=0, sticky="w", **p)
            e = tk.Entry(frame, textvariable=var, bg=C_BG3, fg=C_TEXT,
                         insertbackground=C_TEXT, relief="flat",
                         font=("Segoe UI", 9), bd=4)
            e.grid(row=row, column=1, sticky="ew", padx=(0, 4), pady=4)
            ttk.Button(frame, text=btn_text, style="Secondary.TButton",
                       command=btn_cmd).grid(row=row, column=2, padx=(0, 10), pady=4)

        cfg.columnconfigure(1, weight=1)
        entry_row(cfg, "Dossier PDF :", self.var_input_dir, "📂", self._pick_input_dir, 0)
        entry_row(cfg, "Sortie Excel :", self.var_output_excel, "💾", self._pick_output_excel, 1)
        entry_row(cfg, "Dossier sortie :", self.var_output_dir, "📂", self._pick_output_dir, 2)

        # Séparateur
        sep = tk.Frame(cfg, bg=C_BORDER, height=1)
        sep.grid(row=3, column=0, columnspan=3, sticky="ew", padx=10, pady=4)

        # Workers + DPI
        wd = tk.Frame(cfg, bg=C_BG2)
        wd.grid(row=4, column=0, columnspan=3, sticky="ew", padx=10, pady=4)

        tk.Label(wd, text="Workers :", bg=C_BG2, fg=C_TEXT2,
                 font=("Segoe UI", 8)).pack(side="left")
        self._lbl_workers = tk.Label(wd, textvariable=self.var_workers,
                                      bg=C_BG2, fg=C_ACCENT,
                                      font=("Segoe UI", 11, "bold"), width=3)
        self._lbl_workers.pack(side="left", padx=4)
        sc = ttk.Scale(wd, from_=6, to=10, orient="horizontal",
                       variable=self.var_workers,
                       command=self._on_workers_scale)
        sc.pack(side="left", fill="x", expand=True, padx=8)
        tk.Label(wd, text="DPI :", bg=C_BG2, fg=C_TEXT2,
                 font=("Segoe UI", 8)).pack(side="left", padx=(12, 4))
        ttk.Spinbox(wd, from_=250, to=600, textvariable=self.var_dpi,
                    width=5, font=("Segoe UI", 9)).pack(side="left")

        # Quarantaine
        qf = tk.Frame(cfg, bg=C_BG2)
        qf.grid(row=5, column=0, columnspan=3, sticky="ew", padx=10, pady=(4, 8))
        qf.columnconfigure(1, weight=1)

        tk.Label(qf, text="Quarantaine :", bg=C_BG2, fg=C_TEXT2,
                 font=("Segoe UI", 8)).grid(row=0, column=0, sticky="w")
        eq = tk.Entry(qf, textvariable=self.var_quarantine_dir, bg=C_BG3, fg=C_TEXT,
                      insertbackground=C_TEXT, relief="flat",
                      font=("Segoe UI", 9), bd=4)
        eq.grid(row=0, column=1, sticky="ew", padx=4)
        ttk.Button(qf, text="📂", style="Secondary.TButton",
                   command=self._pick_quarantine_dir).grid(row=0, column=2)

        rm = tk.Frame(qf, bg=C_BG2)
        rm.grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 0))
        tk.Label(rm, text="Mode :", bg=C_BG2, fg=C_TEXT2,
                 font=("Segoe UI", 8)).pack(side="left")
        for txt, val in [("Copier", "COPY"), ("Déplacer", "MOVE")]:
            tk.Radiobutton(rm, text=txt, value=val, variable=self.var_quarantine_mode,
                           bg=C_BG2, fg=C_TEXT, selectcolor=C_ACCENT,
                           activebackground=C_BG2, activeforeground=C_TEXT,
                           font=("Segoe UI", 9)).pack(side="left", padx=8)

    # ── Journal ────────────────────────────────────────────────
    def _build_journal(self, parent):
        jf = ttk.LabelFrame(parent, text="  📋  Journal")
        jf.grid(row=1, column=0, sticky="nsew", pady=(0, 0))
        jf.rowconfigure(0, weight=1)
        jf.columnconfigure(0, weight=1)

        self.txt = tk.Text(
            jf, bg="#0d0d1a", fg=C_TEXT,
            font=("Consolas", 9), wrap="word",
            insertbackground=C_TEXT, relief="flat",
            state="disabled", padx=8, pady=6,
        )
        self.txt.grid(row=0, column=0, sticky="nsew")

        sb = ttk.Scrollbar(jf, command=self.txt.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.txt.configure(yscrollcommand=sb.set)

        # Tags couleurs
        self.txt.tag_configure("ok",    foreground=C_SUCCESS)
        self.txt.tag_configure("ko",    foreground=C_DANGER)
        self.txt.tag_configure("warn",  foreground=C_WARN)
        self.txt.tag_configure("info",  foreground=C_INFO)
        self.txt.tag_configure("bold",  foreground=C_TEXT, font=("Consolas", 9, "bold"))
        self.txt.tag_configure("dim",   foreground=C_TEXT2)

    # ── Panneau stats ──────────────────────────────────────────
    def _build_stats_panel(self, parent):
        sp = ttk.LabelFrame(parent, text="  📊  Statistiques")
        sp.pack(fill="x", pady=(0, 8))

        # Ligne 1 : 4 compteurs
        row1 = tk.Frame(sp, bg=C_BG2)
        row1.pack(fill="x", padx=8, pady=8)
        for col, (label, var, color) in enumerate([
            ("TOTAL",      self.var_total, C_TEXT),
            ("✅  OK",      self.var_ok,    C_SUCCESS),
            ("❌  KO",      self.var_ko,    C_DANGER),
            ("⚠️  QUAR.",   self.var_quar,  C_WARN),
        ]):
            box = tk.Frame(row1, bg=C_BG3, padx=12, pady=8)
            box.grid(row=0, column=col, padx=4, sticky="ew")
            row1.columnconfigure(col, weight=1)
            tk.Label(box, textvariable=var, bg=C_BG3, fg=color,
                     font=("Segoe UI", 22, "bold")).pack()
            tk.Label(box, text=label, bg=C_BG3, fg=C_TEXT2,
                     font=("Segoe UI", 8)).pack()

        # Ligne 2 : Progression
        row2 = tk.Frame(sp, bg=C_BG2)
        row2.pack(fill="x", padx=8, pady=(0, 4))

        prog_hdr = tk.Frame(row2, bg=C_BG2)
        prog_hdr.pack(fill="x")
        tk.Label(prog_hdr, text="Progression", bg=C_BG2, fg=C_TEXT2,
                 font=("Segoe UI", 8)).pack(side="left")
        tk.Label(prog_hdr, textvariable=self.var_pct, bg=C_BG2, fg=C_ACCENT,
                 font=("Segoe UI", 10, "bold")).pack(side="right")

        self.pbar = ttk.Progressbar(row2, mode="determinate", length=300)
        self.pbar.pack(fill="x", pady=4)

        # Ligne 3 : ETA + vitesse
        row3 = tk.Frame(sp, bg=C_BG2)
        row3.pack(fill="x", padx=8, pady=(0, 8))

        for lbl, var in [("ETA :", self.var_eta), ("Vitesse :", self.var_speed)]:
            f = tk.Frame(row3, bg=C_BG2)
            f.pack(side="left", expand=True)
            tk.Label(f, text=lbl, bg=C_BG2, fg=C_TEXT2,
                     font=("Segoe UI", 8)).pack(side="left")
            tk.Label(f, textvariable=var, bg=C_BG2, fg=C_INFO,
                     font=("Segoe UI", 9, "bold")).pack(side="left", padx=4)

    # ── Boutons action ─────────────────────────────────────────
    def _build_actions(self, parent):
        af = tk.Frame(parent, bg=C_BG)
        af.pack(fill="x", pady=8)

        self.btn_start = ttk.Button(
            af, text="▶  Lancer l'extraction",
            style="Accent.TButton", command=self._start)
        self.btn_start.pack(fill="x", pady=(0, 6))

        self.btn_stop = ttk.Button(
            af, text="⏹  Arrêter (avec sauvegarde)",
            style="Stop.TButton", command=self._stop, state="disabled")
        self.btn_stop.pack(fill="x")

        # Info sauvegarde
        tk.Label(af, text="✓ L'arrêt sauvegarde l'état — reprise garantie",
                 bg=C_BG, fg=C_TEXT2,
                 font=("Segoe UI", 8, "italic")).pack(pady=(6, 0))

    # ============================================================
    # Pickers
    # ============================================================
    def _pick_input_dir(self):
        d = filedialog.askdirectory(title="Choisir le dossier PDF")
        if d:
            self.var_input_dir.set(d)

    def _pick_output_excel(self):
        f = filedialog.asksaveasfilename(
            title="Choisir la sortie Excel",
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx")],
        )
        if f:
            self.var_output_excel.set(f)

    def _pick_output_dir(self):
        d = filedialog.askdirectory(title="Choisir le dossier sortie")
        if d:
            self.var_output_dir.set(d)

    def _pick_quarantine_dir(self):
        d = filedialog.askdirectory(title="Choisir le dossier quarantaine")
        if d:
            self.var_quarantine_dir.set(d)

    def _on_workers_scale(self, v):
        self.var_workers.set(int(float(v)))

    # ============================================================
    # Logging coloré — thread-safe
    # ============================================================
    def _log(self, msg: str, tag: str = ""):
        self.txt.configure(state="normal")
        if tag:
            self.txt.insert("end", msg + "\n", tag)
        else:
            self.txt.insert("end", msg + "\n")
        self.txt.see("end")
        self.txt.configure(state="disabled")

    # ============================================================
    # Mise à jour progression + stats — thread-safe
    # ============================================================
    def _on_progress(self, done: int, total: int):
        if total <= 0:
            return

        self.pbar["maximum"] = total
        self.pbar["value"]   = done

        pct = int(done / total * 100)
        self.var_pct.set(f"{pct}%")
        self.var_total.set(str(total))

        ok   = sum(1 for r in self._results if str(r.get("OK","")).upper() == "OUI")
        ko   = len(self._results) - ok
        quar = sum(1 for r in self._results if str(r.get("Quarantaine","")).upper() == "OUI")
        self.var_ok.set(str(ok))
        self.var_ko.set(str(ko))
        self.var_quar.set(str(quar))

        # ETA + vitesse
        if self._start_time and done > 0:
            elapsed = time.time() - self._start_time
            rate    = done / elapsed           # PDF/s
            rem     = (total - done) / max(rate, 0.001)
            mins    = int(rem // 60)
            secs    = int(rem % 60)
            self.var_eta.set(f"{mins:02d}:{secs:02d}")
            self.var_speed.set(f"{rate * 60:.1f} PDF/min")

    # ============================================================
    # Stop flag
    # ============================================================
    def _stop_flag(self) -> bool:
        return self._stop_requested

    # ============================================================
    # Lancer
    # ============================================================
    def _start(self):
        if self._thread and self._thread.is_alive():
            messagebox.showwarning("En cours", "Un traitement est déjà en cours.")
            return

        if not self.var_input_dir.get().strip() or \
           not Path(self.var_input_dir.get().strip()).exists():
            messagebox.showerror("Erreur", "Choisissez un dossier PDF valide.")
            return

        if not self.var_output_excel.get().strip():
            messagebox.showerror("Erreur", "Choisissez un fichier Excel de sortie.")
            return

        # Reset
        self._stop_requested = False
        self._results = []
        self._pool = None
        self._start_time = time.time()

        # Reset UI
        self.txt.configure(state="normal")
        self.txt.delete("1.0", "end")
        self.txt.configure(state="disabled")
        self.var_ok.set("0"); self.var_ko.set("0")
        self.var_quar.set("0"); self.var_total.set("0")
        self.var_pct.set("0%"); self.var_eta.set("--:--")
        self.var_speed.set("0 PDF/min")
        self.pbar["value"] = 0

        self.btn_start.config(state="disabled")
        self.btn_stop.config(state="normal")

        self._thread = threading.Thread(target=self._run_batch, daemon=True)
        self._thread.start()

    # ============================================================
    # Stop avec sauvegarde
    # ============================================================
    def _stop(self):
        self._stop_requested = True
        self.after(0, self._log,
                   "⏹  STOP demandé — arrêt propre après le fichier courant...\n"
                   "   L'état est sauvegardé. Relancez pour reprendre.", "warn")

    # ============================================================
    # Batch (thread secondaire)
    # ============================================================
    def _run_batch(self):
        try:
            input_dir    = self.var_input_dir.get().strip()
            output_excel = self.var_output_excel.get().strip()
            output_dir   = self.var_output_dir.get().strip()
            qdir         = self.var_quarantine_dir.get().strip() or None
            qmode        = self.var_quarantine_mode.get().strip() or "COPY"
            workers      = int(self.var_workers.get())
            dpi          = int(self.var_dpi.get())

            pdfs  = sorted(str(p) for p in Path(input_dir).rglob("*.pdf"))
            total = len(pdfs)

            self.after(0, self._log,
                       f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                       f"  ▶  DÉMARRAGE — {total} PDF détectés\n"
                       f"     Workers : {workers}  |  DPI : {dpi}\n"
                       f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "bold")

            self.after(0, self._on_progress, 0, total)

            # WorkerPool
            self._pool = WorkerPool(
                workers=workers,
                dpi=dpi,
                output_dir=output_dir,
                quarantine_dir=qdir,
                quarantine_mode=qmode,
                progress_cb=lambda d, t: self.after(0, self._on_progress, d, t),
                log_cb=self._route_log,
                stop_flag=self._stop_flag,
            )

            res = self._pool.run(pdfs)
            self._results.extend(res)

            # Export
            self.after(0, self._log, "\n📊 Export Excel en cours...", "info")
            export_to_excel(self._results, output_excel)

            jsonl_path = str(Path(output_dir) / "audit.jsonl")
            self.after(0, self._log, "📊 Export JSONL en cours...", "info")
            export_to_jsonl(self._results, jsonl_path)

            # Résumé final
            ok   = sum(1 for r in self._results if str(r.get("OK","")).upper() == "OUI")
            ko   = len(self._results) - ok
            quar = sum(1 for r in self._results if str(r.get("Quarantaine","")).upper() == "OUI")
            elapsed = time.time() - (self._start_time or time.time())
            mins, secs = int(elapsed // 60), int(elapsed % 60)

            self.after(0, self._log,
                       f"\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                       f"  ✅  TERMINÉ en {mins:02d}:{secs:02d}\n"
                       f"     OK : {ok}  |  KO : {ko}  |  Quarantaine : {quar}\n"
                       f"     Excel : {output_excel}\n"
                       f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "ok")

            self.after(0, lambda: messagebox.showinfo(
                "Traitement terminé",
                f"✅  {ok} libellés extraits\n"
                f"❌  {ko} KO\n"
                f"⚠️  {quar} en quarantaine\n\n"
                f"Durée : {mins:02d}:{secs:02d}\n"
                f"Excel : {output_excel}"
            ))

        except Exception as e:
            import traceback
            tb = traceback.format_exc()
            self.after(0, self._log, f"❌  ERREUR FATALE : {e}", "ko")
            self.after(0, self._log, tb, "dim")
            self.after(0, lambda: messagebox.showerror("Erreur fatale", str(e)))

        finally:
            self.after(0, lambda: self.btn_start.config(state="normal"))
            self.after(0, lambda: self.btn_stop.config(state="disabled"))
            self._stop_requested = False
            self._pool = None

    def _route_log(self, msg: str):
        """Routage des logs vers la bonne couleur selon contenu."""
        if not msg:
            return
        if msg.startswith("✅") or "[OK]" in msg:
            tag = "ok"
        elif msg.startswith("❌") or "[KO]" in msg or "ERREUR" in msg:
            tag = "ko"
        elif msg.startswith("⚠️") or "QUARANTAINE" in msg or "REGLE_ZERO" in msg:
            tag = "warn"
        elif msg.startswith("📊") or msg.startswith("📂") or msg.startswith("ℹ"):
            tag = "info"
        elif msg.startswith("⏹") or "STOP" in msg:
            tag = "warn"
        else:
            tag = ""
        self.after(0, self._log, msg, tag)


def run_gui():
    app = App()
    app.mainloop()
