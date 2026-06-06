# 📐 Architecture détaillée — Explication fichier par fichier

> Ce document est le **Wiki technique** du projet.
> Il explique en détail le rôle de chaque fichier, ses entrées/sorties,
> ses dépendances et les concepts clés qu'il implémente.
> Le README donne la vue d'ensemble. Ce document va dans le détail.

---

## `main.py` — Point d'entrée

**Rôle :** Lancer l'application. C'est le seul fichier que l'utilisateur
exécute directement : `python main.py`.

**Ce qu'il fait :**
1. Crée les dossiers standards (`logs/`, `output/`) s'ils n'existent pas
2. Appelle `mp.freeze_support()` — indispensable sous Windows pour
   que le multiprocessing ne se relance pas en boucle infinie
3. Lance la GUI via `run_gui()`

**Pourquoi `mp.freeze_support()` ?**
Sous Windows, quand Python crée un nouveau processus fils (pour l'OCR
parallèle), il réexécute le script principal. Sans cette protection,
chaque processus fils relancerait la GUI → boucle infinie.

**Dépendances :** `config/global_config.py`, `gui/app.py`

---

## `config/` — Configuration centralisée

### `config/global_config.py`

**Rôle :** Constantes globales partagées par tous les modules.

**Contient :**
- `PROJECT_ROOT` / `LOG_DIR` : chemins calculés dynamiquement
- `OCR_DPI_DEFAULT = 350` : qualité de rasterisation PDF
- `OCR_LANG = "fra+eng"` : langues Tesseract
- `DEFAULT_WORKERS = 6` : workers parallèles par défaut
- `MAX_CAPTURE_LINES = 6` / `MAX_CAPTURE_CHARS = 500` : limites sécurité
- `MIN_LIBELLE_LENGTH = 10` / `MIN_LETTER_RATIO = 0.5` : seuils CRS globaux

**Pourquoi centraliser ici ?**
Si on veut changer le DPI de 350 à 400 sur toute la chaîne, on modifie
une seule ligne ici. Sans ce fichier, on chercherait "350" dans 10 fichiers.

---

### `config/regex_shared.py`

**Rôle :** Source unique de vérité pour toutes les briques regex partagées.

**Contient :**
- `OCR_SEP_STD = {0,3}` : séparateur standard (3 parasites max entre lettres)
- `OCR_SEP_LAX = {0,12}` : séparateur lâche (fallback uniquement)
- `ocr_word("MOT", sep)` : construit `M{sep}O{sep}T` automatiquement
- `compile_re(pattern, flags)` : wrapper de `re.compile`
- `STOP_REF_ENVOI_EDF_RE` : STOP EDF absolu (le plus critique)
- `STOP_VALIDATION_BANDEAU_RE_STD` : bandeaux validation (P5)
- Regex de nettoyage : `INVISIBLE_CHARS_RE`, `MULTISPACE_RE`, etc.

**Concept OCR_SEP :**
L'OCR peut insérer des parasites entre les lettres d'un mot.
`LIBELLÉ` peut devenir `L I B.E L-L É` dans un PDF scanné.
`OCR_SEP_STD` = `[\s\._,'':\-\|\/\(\)...]{0,3}` tolère jusqu'à
3 caractères parasites entre chaque lettre du mot à détecter.

---

### `config/p1_config.py` à `config/p6_config.py`

**Rôle :** Configuration spécifique à chaque priorité.

**Structure commune :**
- `PX_NAME`, `PX_DESCRIPTION` : identifiants
- `PX_ANCHOR_RE_STD` : ancre principale (détection pure, sans capture)
- `PX_ANCHOR_RE_LAX` : ancre fallback (plus permissive, log audit)
- `PX_STOP_SECTIONS_RE_STD` : STOP lignes entières (rubriques)
- `PX_INLINE_STOP_RE_STD` : STOP intra-ligne (coupe au milieu)
- `PX_POST_STRIP_RE_STD` : purge finale (sécurité anti-fuite)
- `PX_FIRST_SENTENCE_ONLY` : extraire 1ère phrase uniquement
- `PX_MAX_LINES`, `PX_MAX_CHARS` : limites de capture
- `PX_MIN_LENGTH`, `PX_MIN_LETTER_RATIO` : seuils CRS

**Règle critique — ancre pure :**
Les ancres ne capturent PAS la valeur (pas de `(?P<valeur>.*)`).
Elles détectent uniquement la ligne d'ancre.
La valeur est capturée par l'extracteur dans les lignes suivantes.

---

### `config/path_metadata.py`

**Rôle :** Extraire des métadonnées depuis le chemin du fichier, sans
ouvrir le PDF.

**Ce qu'il extrait :**
- `year` : premier segment `19xx`/`20xx` trouvé dans le chemin
- `supplier_ref` : dossier juste avant l'année (ex: `FR001`)
- `index` : indice depuis le nom de fichier (ex: `A`, `CH-D`)

**Exemple :**
```
C:\pdfs\FR001\2023\FAC-08-00420-A.pdf
         ↑      ↑               ↑
  fournisseur  année          indice
```

**Pourquoi sans ouvrir le PDF ?**
C'est instantané (0 OCR). Permet d'enrichir la sortie Excel
avec des métadonnées fiables même sur des PDFs illisibles.

---

### `config/regle_zero_config.py`

**Rôle :** Définir les raisons standardisées et les sous-dossiers
de quarantaine pour les documents sans libellé.

**Raisons canon :**
`NO_ANCHOR`, `CRS_KO`, `OCR_EMPTY`, `PDF_ERROR`,
`DOC_TYPE_NAVETTE`, `DOC_TYPE_OUT_OF_SCOPE`, `UNKNOWN`

**Mapping raison → sous-dossier :**
```python
RZ_QUARANTINE_SUBDIR = {
    "NO_ANCHOR":  "REGLE_ZERO/NO_ANCHOR",
    "CRS_KO":     "REGLE_ZERO/CRS_KO",
    ...
}
```

Permet un tri automatique des documents en quarantaine
par type de problème, facilitant l'analyse des cas difficiles.

---

## `ocr/` — Moteur OCR

### `ocr/ocr_engine.py`

**Rôle :** Interface entre les PDFs et Tesseract OCR.

**Flux :**
```
PDF → fitz.open() → page.get_pixmap(dpi=350) → PIL.Image
    → pytesseract.image_to_data() → OCRToken[]
```

**Structures de données :**
```python
OCRToken(text, conf, bbox=(x,y,w,h), line_num)
OCRPageResult(page_index, width, height, tokens=[])
```

**Fonctions publiques :**
- `run_ocr(pdf_path, pages=(0,1), dpi=350)` : façade principale
- `ocr_pdf_pages(pdf_path, page_indices=[0,1], dpi=350)` : niveau intermédiaire
- `ocr_page_tokens(...)` : OCR d'une seule page

**Pourquoi DPI=350 ?**
En dessous de 300, les petits caractères sont mal reconnus.
Au-dessus de 400, le gain est marginal mais le temps triple.
350 est le meilleur compromis pour les PDF A4 scannés.

---

### `ocr/layout_rebuild.py`

**Rôle :** Reconstruire le texte dans l'ordre de lecture humain (Y→X).

**Problème résolu :**
Tesseract renvoie les tokens dans un ordre parfois incohérent
(colonnes mélangées, tokens hors ordre). Les regex d'ancres
ont besoin d'un texte dans l'ordre naturel pour fonctionner.

**Algorithme :**
1. Regrouper les tokens par coordonnée Y (clustering vertical, tolérance=10px)
2. Trier les groupes par Y croissant (haut → bas)
3. Dans chaque groupe, trier par X croissant (gauche → droite)
4. Insérer des espaces quand le gap X est grand (> 12px)

**Sortie :** `(lines: List[str], full_text: str)`

---

### `ocr/ocr_quality.py`

**Rôle :** Mesurer la qualité de l'OCR pour décider si un document
est lisible ou doit aller en quarantaine `OCR_EMPTY`.

**Indicateurs calculés :**
- `token_count` : nombre de mots reconnus
- `letter_ratio` : proportion de lettres (vs chiffres/symboles)
- `has_enough_text` : heuristique booléenne (≥ 2 lignes, ≥ 30 chars, ratio ≥ 0.15)

---

## `extractors/` — Extracteurs métier

### `extractors/base_extractor.py`

**Rôle :** Définir le contrat commun à tous les extracteurs.

**`ExtractResult` — dataclass de résultat :**
```python
@dataclass
class ExtractResult:
    pdf_path: str        # chemin complet
    file_name: str       # nom du fichier seul
    priority: str        # "P1", "P4", "REGLE_ZERO"...
    label: str           # libellé extrait (ou "")
    ok: bool             # True si extraction réussie
    reason: str          # raison si KO
    anchor_hit: str      # ancre qui a matché
    stop_hit: str        # STOP rencontré
    debug: dict          # infos debug (fallback utilisé, etc.)
```

**`BaseExtractor` :**
Classe abstraite avec `extract()` à implémenter.
Garantit que tous les extracteurs ont la même interface,
ce qui permet au `PriorityRunner` de les appeler uniformément.

---

### `extractors/p1_extractor.py`

**Rôle :** Extracteur le plus complexe — 4 cas en cascade.

**Architecture interne :**
```
extract()
  └─ _try_cas_a()  → ancre LIBELLÉ tableau → texte à droite
  └─ _try_cas_b()  → ancre DESCRIPTION DE L'ÉCART → sous l'ancre
  └─ _try_cas_c()  → titre technique (zone TOP 35%)
  └─ _try_cas_d()  → ancre LIBELLÉ entête → lignes alignées
  └─ KO si tout échoue
```

**Helpers partagés :**
- `_is_admin_line(line)` : détecte une ligne administrative (code, date)
- `_is_title_form(line)` : vérifie la forme d'un titre technique
- `_is_section_stop(line)` : heuristique titre (MAJUSCULES + marqueur)
- `_clean_and_validate(raw)` : post-strip + 1ère phrase + CRS

---

### `extractors/p2_extractor.py`

**Rôle :** Matching fuzzy d'une phrase quasi-fixe (POE TGE/TCE).

**Stratégie :**
1. Ancre `Ouvrage :` (CDC §2) → fenêtre 300 chars
2. `rapidfuzz.fuzz.WRatio` sur toutes les variantes
3. Si score ≥ 60% → retourner **toujours** la forme officielle
4. Fallback `difflib` si `rapidfuzz` non installé

**Pourquoi retourner la forme officielle et non le texte OCR ?**
Le texte OCR peut être `"Rea1isation des sup3rstructures..."`.
Le CDC impose de retourner la version propre normalisée.

---

### `extractors/p3_extractor.py` à `p6_extractor.py`

**Structure identique (pattern commun) :**
```python
def extract(...):
    # 1. Chercher ancre STD
    idx = _find_anchor(lines, use_lax=False)
    # 2. Fallback LAX si STD échoue
    if idx is None:
        idx = _find_anchor(lines, use_lax=True)
    # 3. Capturer SOUS la ligne d'ancre (anchor_idx + 1)
    block = lines[idx+1 : idx+1+MAX_LINES]
    # 4. Appliquer STOP (global + inline)
    decision = apply_stop_rules(block, ...)
    # 5. Post-strip (purge finale)
    raw = post_strip(joined_lines, POST_STRIP_RE)
    # 6. Première phrase
    final = first_sentence(raw)
    # 7. Validation CRS
    v = validate_label(final, ...)
    # 8. Retourner ExtractResult
```

**Différences entre P3..P6 :**

| | P3 | P4 | P5 | P6 |
|---|---|---|---|---|
| Ancre | Très longue (critère + tolérance) | DESCRIPTION DE L'ÉCART | DESCRIPTION DE LA NON-CONFORMITÉ | NATURE DE L'ÉCART |
| Particularité | Ancre entière obligatoire | Mention schéma optionnelle | HEAD_NOISE + double STOP | "DE L'ÉCART" obligatoire |

---

## `pipeline/` — Orchestration

### `pipeline/priority_runner.py`

**Rôle :** Chef d'orchestre — lance P1..P6 dans l'ordre et applique
la règle zéro.

**Flux :**
```python
for ext in [P1, P2, P3, P4, P5, P6]:
    res = ext.extract(lines, full_text, pdf_path)
    if res.ok:
        winner = res
        break
# Si aucun gagnant → construire un ExtractResult REGLE_ZERO
winner = ExtractResult(priority="REGLE_ZERO", ok=False, ...)
# Enrichir avec métadonnées chemin
out = {
    "Fichier": ..., "Chemin": ...,
    "Référence fournisseur": meta.supplier_ref,
    "Année": meta.year, "Indice": meta.index,
    "Priorité": winner.priority,
    "Libellé": winner.label,
    "OK": "OUI" / "NON",
    "Quarantaine": "OUI" / "NON",
    ...
}
```

---

### `pipeline/batch_processor.py`

**Rôle :** Traiter un lot de PDFs en séquence.
Pour chaque PDF : OCR → reconstruction → runner → quarantaine.

**`BatchConfig` :** dataclass de configuration (DPI, workers, quarantaine, etc.)

**Reprise :**
```python
if cfg.state_path:
    self.state = load_state(Path(cfg.state_path))
# Dans la boucle :
if self._already_done(pdf_path):
    continue  # sauter les PDFs déjà traités
```

---

### `pipeline/quarantine.py`

**Rôle :** Copier ou déplacer les PDFs KO dans un sous-dossier structuré.

**`QuarantineConfig` :** dataclass `(root_dir, mode="COPY"|"MOVE")`

**`QuarantineManager` :** wrapper qui accepte soit un `QuarantineConfig`
directement, soit un chemin + mode (pour compatibilité).

**Anti-écrasement :**
```python
if dst.exists():
    dst = dst_dir / f"{stem}__{i}{suf}"  # FAC.pdf → FAC__2.pdf
```

---

### `pipeline/state_store.py`

**Rôle :** Persistance de l'état pour la reprise après arrêt.

**`RunState` :**
```python
@dataclass
class RunState:
    processed: Set[str]      # chemins déjà traités
    errors: Dict[str, str]   # chemin → raison erreur
    created_at: str
    last_update: str
```

**Sauvegarde atomique :**
```python
# Écriture dans .tmp puis rename → évite le fichier corrompu
tmp.write_text(json.dumps(...))
tmp.replace(state_path)        # opération atomique
```

**`StateStore` :** wrapper OO pour une API stable (`is_processed`,
`mark_processed`, `mark_error`, `save`).

---

## `utils/` — Utilitaires

### `utils/text_cleaning.py`

**Rôle :** Nettoyer le texte OCR sans altérer le sens métier.

**Règle absolue :** jamais de "correction intelligente".
On normalise les espaces, on retire les invisibles,
mais on ne corrige pas l'orthographe ni les codes techniques.

**Fonctions :**
- `clean_text_basic(text)` : nettoyage sur une chaîne multiligne
- `clean_lines_basic(lines)` : nettoyage + filtrage lignes vides/bruit
- `join_lines_preserve_newlines(lines)` : concatène en conservant `\n`

---

### `utils/stop_cleaner.py`

**Rôle :** Implémenter les 3 niveaux de STOP du CDC.

**Niveau 1 — STOP_GLOBAL :**
Si une ligne entière est une rubrique → arrêt immédiat.
Exemple : `"ANALYSE :"` en début de ligne = fin de la zone libellé.

**Niveau 2 — INLINE_STOP :**
Si un motif STOP apparaît au milieu d'une ligne → couper avant.
Exemple : `"Défaut de soudure. SIGNATURE :"` → garder uniquement
`"Défaut de soudure."`.

**Niveau 3 — POST_STRIP :**
Purge finale après reconstruction du libellé.
Élimine les fragments STOP qui auraient "fui" malgré les deux
premiers niveaux (notamment le STOP EDF absolu).

**`StopDecision` :** dataclass de résultat avec `stopped`, `cleaned_lines`,
`stop_hit` (pour audit).

---

### `utils/validation.py`

**Rôle :** Valider la qualité d'un libellé extrait (CRS).

**Checks effectués :**
1. Longueur ≥ 10 caractères
2. Ratio lettres/chars ≥ 0.5 (pas une suite de symboles)
3. Pas uniquement chiffres/symboles
4. Au moins 1 mot de ≥ 3 lettres
5. Ratio non-alphanum ≤ 0.80 (pas une ligne de bruit)

**`ValidationResult` :** `ok`, `reason`, `letter_ratio`, `length`

---

### `utils/sentence_split.py`

**Rôle :** Extraire la première phrase de façon robuste.

**Le problème :** en OCR, `3.5mm` contient un point mais ce n'est pas
une fin de phrase. De même `HK.` ou `FAC-08-00420-A.`.

**Heuristiques de faux-positifs évités :**
- Décimal : `\d\.\d` → pas fin de phrase
- Abréviation courte : `[A-Za-z]{1,3}\.` → pas fin de phrase
- Code-like : `[A-Z]{2,5}[-_0-9A-Z]{2,}\.` → pas fin de phrase

---

### `utils/logger.py`

**Rôle :** Logger standardisé + trace explicite des fallbacks.

**`log_fallback(logger, pdf_path, priority, detail)` :**
Chaque fois qu'un extracteur utilise une regex LAX (moins stricte),
il appelle cette fonction. Cela crée une trace auditée :
```
[FALLBACK] P4 | FAC-08-00420-A.pdf | Ancre LAX utilisée
```
Indispensable pour identifier les PDFs dont l'OCR est dégradé
et qui méritent une attention manuelle.

---

## `gui/` — Interface graphique

### `gui/app.py`

**Rôle :** Fenêtre Tkinter principale.

**Architecture thread :**
```
Main thread (Tkinter)
    └─ Thread secondaire (_run_batch)
           └─ WorkerPool
                  └─ Process 1 (OCR + extraction)
                  └─ Process 2 (OCR + extraction)
                  └─ ...
                  └─ Process N (OCR + extraction)
```

**Thread-safety :**
Tkinter n'est pas thread-safe. Tout appel à un widget depuis un thread
secondaire doit passer par `self.after(0, callback)` qui planifie
l'exécution dans le main thread.

**Logs colorés (tags Text) :**
```python
txt.tag_configure("ok",   foreground="#98c379")  # vert
txt.tag_configure("ko",   foreground="#e06c75")  # rouge
txt.tag_configure("warn", foreground="#e5c07b")  # orange
txt.tag_configure("info", foreground="#61afef")  # bleu
```

---

### `gui/worker_pool.py`

**Rôle :** Paralléliser le traitement OCR sur plusieurs cœurs CPU.

**Pourquoi `multiprocessing` et pas `threading` ?**
Python a un GIL (Global Interpreter Lock) qui empêche
deux threads d'exécuter du code Python simultanément.
Pour l'OCR (CPU-intensif), `multiprocessing` contourne ce
problème en créant de vrais processus séparés.

**Gestion du STOP :**
Le pool traite les PDFs par "chunks" (lots).
Entre chaque chunk, il vérifie `stop_flag()`.
Cela garantit un arrêt propre sans interrompre un traitement en cours.

**Reprise :**
Après chaque chunk, `save_state()` est appelé. Si la machine
s'arrête au milieu d'un chunk, seul ce chunk est perdu.

---

## `diagnostics/` — Outils de debug

### `diagnostics/self_check.py`

**Rôle :** Vérifier que la machine est correctement configurée
avant de lancer un batch de 10 000 PDFs.

**Checks :**
1. `pytesseract.get_tesseract_version()` → Tesseract accessible ?
2. `pytesseract.get_languages()` → langues `fra` et `eng` présentes ?
3. Mini-OCR sur un PDF fourni → pipeline complet fonctionnel ?

---

### `diagnostics/diagnostics_ocr_dump.py`

**Rôle :** "Voir ce que voit l'OCR" sur un PDF donné.

**Sorties :**
- `dump_words.csv` : chaque token avec `(page, text, x, y, w, h, conf)`
- `dump_lines.txt` : lignes reconstruites dans l'ordre Y→X

**Usage typique :**
Un libellé n'est pas extrait. On lance le dump, on lit `dump_lines.txt`
et on comprend pourquoi l'ancre ne matche pas (OCR dégradé, ordre
des mots incorrect, ancre absente, etc.).

---

### `diagnostics/regex_tester.py`

**Rôle :** Tester une regex directement sur `dump_lines.txt`.

**Usage :**
```bash
python diagnostics/regex_tester.py \
  --file debug/dump_lines.txt \
  --pattern "(?im)^\s*DESCRIPTION.*ECART" \
  --ignorecase
```

Affiche toutes les lignes qui matchent, avec leur numéro.
Permet d'affiner une regex sans relancer tout le pipeline.

---

*Document technique — Architecture Extracteur Libellés PDF*
