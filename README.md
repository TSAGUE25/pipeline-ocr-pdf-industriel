# Pipeline OCR Industriel Multi-Règles en Cascade — Flamanville EPR

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)
![PyMuPDF](https://img.shields.io/badge/PyMuPDF-1.23-orange?style=for-the-badge)
![Tesseract](https://img.shields.io/badge/Tesseract_OCR-5.x-4CAF50?style=for-the-badge)
![OpenCV](https://img.shields.io/badge/OpenCV-preprocessing-blue?style=for-the-badge)
![Status](https://img.shields.io/badge/Statut-Production-2ea44f?style=for-the-badge)

> **Projet EDF MAD EDVANCE — CNPE Flamanville 3 (EPR)**  
> **Auteur** : Emmanuel TSAGUE  
> **Résultat** : 63 000 PDFs traités, base unifiée de 53 000 lignes de métadonnées

---

## Sommaire

1. [Contexte](#contexte)
2. [Problème métier](#problème-métier)
3. [Pourquoi ce problème est difficile](#pourquoi-ce-problème-est-difficile)
4. [Architecture en cascade](#architecture-en-cascade)
5. [Méthodes clés](#méthodes-clés)
6. [Résultats](#résultats)
7. [Valeur métier](#valeur-métier)
8. [Structure du projet](#structure-du-projet)
9. [Guide d'utilisation](#guide-dutilisation)
10. [Notions clés expliquées](#notions-clés-expliquées)

---

## Contexte

EDF MAD EDVANCE pilote la construction du réacteur EPR de Flamanville 3, chantier nucléaire de grande ampleur soumis aux exigences réglementaires de l'**Autorité de Sûreté Nucléaire (ASN)**. Des dizaines de fournisseurs industriels (chaudronniers, électriciens, génie civil) produisent chaque semaine des centaines de documents techniques au format PDF : fiches d'écart, fiches de non-conformité, fiches navette, notes techniques, plans de réalisation.

Chaque document doit être **codifié** : son libellé technique (description synthétique de l'écart ou de la prestation) doit être extrait et versé dans un système de gestion documentaire centralisé.

Historiquement, cette extraction était réalisée **manuellement** par des agents EDF : ouvrir chaque PDF, localiser visuellement le champ "Libellé" ou "Description de l'écart", copier-coller dans le système. Avec 63 000 documents à traiter et un flux entrant de plusieurs centaines par semaine, ce processus n'était plus soutenable.

---

## Problème métier

**Comment extraire automatiquement et de façon fiable le libellé technique de dizaines de milliers de PDFs industriels hétérogènes — formats variés, PDFs scannés, qualité OCR dégradée, typographies industrielles non standardisées — en respectant les règles de traçabilité exigées par l'ASN ?**

La tâche est une **extraction d'information non structurée** :
- **Entrée** : un PDF industriel (fiche d'écart, note technique, plan, fiche navette)
- **Sortie** : un libellé textuel normalisé + métadonnées (fournisseur, année, indice, priorité)
- **Contrainte** : traçabilité complète de chaque décision, quarantaine des cas douteux, aucune perte silencieuse

---

## Pourquoi ce problème est difficile

### 1. L'hétérogénéité des formats documentaires

Plus de 20 types de documents différents coexistent, avec des structures radicalement différentes :

```
Fiche REB/FCF :                 Note technique CO-NT :
┌─────────────────┐             ┌──────────────────────────────┐
│ DESCRIPTION     │             │ FERRAILLAGE PROJET EPR        │
│ DE L'ÉCART :    │             │ Flamanville 3                 │
│ Défaut soudure  │             │ TOLÉRANCES D'EXÉCUTION        │
│ sur gaine X...  │             │ Indice A — 2023-04-17         │
└─────────────────┘             └──────────────────────────────┘
   → Extraction P1B                → Extraction P1A (cartouche)
```

Un seul extracteur ne peut pas couvrir tous les formats.

### 2. La qualité variable de l'OCR

Les PDFs proviennent de 3 sources aux qualités très différentes :

| Source | Exemple | Qualité |
|--------|---------|---------|
| Natif (texte numérique) | Plans CAD exportés | Excellente — extraction directe PyMuPDF |
| Scan haute qualité | Documents signés numérisés | Bonne — Tesseract 350 DPI |
| Scan dégradé / photocopié | Fiches terrain | Médiocre — OCR bruité |

Un OCR bruité produit `"L I B.E L-L É"` au lieu de `"LIBELLÉ"`. Les expressions régulières classiques échouent.

### 3. L'ordre des tokens Tesseract

Tesseract renvoie les mots dans un ordre parfois incohérent — colonnes mélangées, tokens hors séquence. Une regex cherchant `"DESCRIPTION DE L'ÉCART"` ne trouvera rien si les 4 mots sont dans le mauvais ordre.

### 4. Les "fuites" de contenu administratif

Après le libellé métier, les fiches contiennent souvent des rubriques administratives (VISA, SIGNATURE, NOM, DATE...). Un extracteur trop permissif capture tout le bas de page : 2 000 caractères de bruit au lieu d'une phrase utile.

---

## Architecture en cascade

Le pipeline suit une logique de **fallback progressif** : on essaie le plus précis en premier, on descend vers le plus générique si ça échoue. Un PDF n'est traité que par **une seule priorité** — la première qui réussit.

```
PDF entrant
    │
    ├─► DÉTECTION PRÉCOCE REGLE_ZERO
    │       (fiche adaptation, document hors périmètre → quarantaine immédiate)
    │
    ▼
P1A ── Libellé tableau/cartouche technique ────────────────────────── OK → sortie
    │                                                                       │
    ▼ KO                                                                    │
P1B ── Description de l'Écart (fiches REB/FCF) ───────────────────── OK → sortie
    │
    ▼ KO
P1C ── Date/Demandeur (fiches Navette uniquement) ─────────────────── OK → sortie
    │
    ▼ KO
P2  ── Phrase POE TCE Flamanville (fuzzy match) ───────────────────── OK → sortie
    │
    ▼ KO
P3  ── Description de l'Écart ancre longue ────────────────────────── OK → sortie
    │
    ▼ KO
P4  ── Objet/Description de la demande d'adaptation ──────────────── OK → sortie
    │
    ▼ KO
P5  ── Objet/Description (ancre courte) ───────────────────────────── OK → sortie
    │
    ▼ KO
P6  ── Nature de l'Écart ──────────────────────────────────────────── OK → sortie
    │
    ▼ KO
P7  ── Fallback textuel générique ─────────────────────────────────── OK → sortie
    │
    ▼ KO
REGLE_ZERO ── Quarantaine (NO_ANCHOR / CRS_KO / OCR_EMPTY / PDF_ERROR)
```

**Deux chemins d'extraction du texte brut :**

```
PDF
 ├─► PyMuPDF (fitz) — extraction native si ≥ 150 chars alphabétiques
 │       → Texte propre, instantané, aucune dégradation
 │
 └─► Tesseract OCR 350 DPI — si extraction native insuffisante
         → Rasterisation page → image PIL
         → pytesseract.image_to_data() → tokens (texte + positions x,y)
         → layout_rebuild.py : clustering Y ±10px → tri X → ordre naturel
```

---

## Méthodes clés

### Regex OCR-tolérantes

Les ancres de détection tolèrent les parasites OCR entre chaque lettre :

```python
# Séparateur standard : jusqu'à 3 caractères parasites entre lettres
OCR_SEP = r"[\s\._,'':\-\|\/\(\)\[\]\{\}\*\+\~]{0,3}"

# "LIBELLÉ" peut apparaître comme "L I B.E L-L É" dans un PDF scanné
# Construction automatique d'une regex tolérante :
def ocr_word(mot: str) -> str:
    return OCR_SEP.join(re.escape(c) for c in mot)

# ocr_word("LIBELLE") génère :
# L[\s\._,...]{0,3}I[\s\._,...]{0,3}B[\s\._,...]{0,3}E...
```

### Reconstruction Y→X du texte OCR

```python
def rebuild_lines_from_tokens(tokens: list[OCRToken]) -> list[str]:
    # 1. Grouper les tokens par coordonnée Y (tolérance ±10 pixels)
    groups = cluster_by_y(tokens, tolerance=10)

    # 2. Trier les groupes : Y croissant (haut → bas de page)
    groups.sort(key=lambda g: g.y_center)

    # 3. Dans chaque groupe, trier par X croissant (gauche → droite)
    for group in groups:
        group.tokens.sort(key=lambda t: t.x)

    # 4. Reconstituer les lignes de texte lisibles
    return [" ".join(t.text for t in g.tokens) for g in groups]
```

**Sans ce module**, une ancre `"DESCRIPTION DE L'ÉCART"` peut se retrouver dans l'ordre `"L'ÉCART DESCRIPTION DE"` dans la sortie Tesseract brute.

### Mécanisme STOP à 3 niveaux

```python
# Niveau 1 — STOP_GLOBAL : toute une ligne = rubrique administrative → arrêt
if re.match(r"^\s*(VISA|SIGNATURE|NOM|DATE)\s*:", line, re.I):
    break  # on ne capture plus rien après

# Niveau 2 — INLINE_STOP : motif STOP au milieu d'une ligne → couper avant
match = INLINE_STOP_RE.search(line)
if match:
    line = line[:match.start()].strip()

# Niveau 3 — POST_STRIP : purge finale sur le libellé reconstitué
libelle = POST_STRIP_RE.sub("", libelle).strip()
```

**Résultat :** `"Défaut de soudure. VISA : M. Dupont"` → `"Défaut de soudure."`

### Validation CRS (Contrôle de Recevabilité Sémantique)

Avant d'accepter un libellé, 5 critères sont vérifiés :

```python
def crs_ok(text: str) -> ValidationResult:
    if len(text) < 10:                          return KO("TROP_COURT")
    ratio = sum(c.isalpha() for c in text) / len(text)
    if ratio < 0.50:                            return KO("RATIO_LETTRES_KO")
    if not any(len(w) >= 3 for w in text.split()):  return KO("PAS_DE_MOT")
    non_alnum = sum(not c.isalnum() for c in text) / len(text)
    if non_alnum > 0.80:                        return KO("TROP_DE_BRUIT")
    return OK()
```

### Multiprocessing Windows

```python
# main.py — Protection obligatoire sous Windows
if __name__ == "__main__":
    mp.freeze_support()  # empêche la boucle infinie de spawn Windows
    main()

# Pourquoi ? Sous Windows, multiprocessing "spawn" réexécute le script
# entier dans chaque processus fils. Sans freeze_support(), chaque
# fils relance la GUI → boucle infinie.
```

### Persistance d'état (reprise après arrêt)

```python
# Sauvegarde atomique : écriture dans .tmp puis rename → pas de fichier corrompu
def save_state(state: RunState, path: Path) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(state), ensure_ascii=False, indent=2))
    tmp.replace(path)   # opération atomique sur tous les OS
```

Un batch de 63 000 PDFs peut être interrompu et repris sans retraiter les fichiers déjà traités.

---

## Résultats

| Métrique | Valeur |
|----------|--------|
| PDFs traités | 63 000 |
| Lignes en base unifiée | 53 000 |
| PDFs en quarantaine (REGLE_ZERO) | ~10 000 |
| Sous-dossiers quarantaine | NO_ANCHOR / CRS_KO / OCR_EMPTY / PDF_ERROR |
| Priorités d'extraction | P1A → P7 + REGLE_ZERO (9 niveaux) |
| Workers parallèles (multiprocessing) | 6 par défaut, configurable |
| Format de sortie | Excel (onglets Libelles + Statistiques) + audit JSONL |

**Artefacts de sortie :**
- `output/extraction.xlsx` — base unifiée avec colonnes normalisées
- `output/audit.jsonl` — trace complète de chaque PDF (ancre, stop, durée, debug)
- `quarantine/<raison>/` — PDFs KO copiés/déplacés pour analyse manuelle
- `output/run_state.json` — état de reprise (écriture atomique)

**Colonnes de sortie :**

| Colonne | Contenu |
|---------|---------|
| `Fichier` | Nom du PDF |
| `Chemin` | Chemin complet |
| `Référence fournisseur` | Extrait du chemin (sans OCR) |
| `Année` | Extrait du chemin (sans OCR) |
| `Indice` | Extrait du nom de fichier |
| `Priorité` | P1A / P1B / ... / P7 / REGLE_ZERO |
| `Libellé` | Texte extrait normalisé |
| `OK` | OUI / NON |
| `Raison` | Raison du KO si applicable |
| `Ancre` | Ancre regex qui a matché |
| `Stop` | Motif STOP rencontré |
| `Source_OCR` | FITZ / TESSERACT |
| `Duree_s` | Durée de traitement (secondes) |

---

## Valeur métier

**Pourquoi est-ce utile ?**
Ce pipeline transforme une saisie manuelle chronophage (ouvrir chaque PDF, localiser le libellé, copier-coller) en un traitement automatique de quelques secondes par fichier, scalable à des dizaines de milliers de documents.

**Quelle décision cela améliore ?**
La codification documentaire — obligation réglementaire sur site nucléaire. Chaque document doit être versé dans le système de gestion avec son libellé correct. Une erreur de libellé peut masquer une non-conformité, ce qui constitue un risque ASN.

**Quel gain cela produit ?**
- Réduction du temps de traitement d'un lot de 63 000 PDFs : de **plusieurs mois de saisie manuelle** à quelques heures de traitement automatique
- Traçabilité complète : chaque libellé est accompagné de son ancre de détection, de l'horodatage, de la source OCR et de la durée de traitement
- Reprise sur interruption : un batch peut être stoppé et relancé sans perte

**Quel risque cela réduit ?**
- Risque d'erreur humaine sur des volumes incompatibles avec la vérification manuelle exhaustive
- Risque de non-conformité réglementaire : les documents non codifiés sont isolés en quarantaine (pas perdus silencieusement)
- Risque de régression : la suite de diagnostics (`self_check.py`, `diagnostics_ocr_dump.py`, `regex_tester.py`) permet de valider le pipeline sur tout nouveau type de document avant déploiement

**Quelle activité cela automatise ?**
L'extraction et la codification des libellés techniques — tâche jusqu'alors réalisée manuellement par des agents EDF formés aux spécificités documentaires du chantier EPR.

---

## Structure du projet

```
extracteur_libelles/
│
├── main.py                    # Point d'entrée — GUI Tkinter + multiprocessing
├── requirements.txt           # Dépendances Python
├── ARCHITECTURE.md            # Wiki technique détaillé (fichier par fichier)
│
├── config/
│   ├── global_config.py       # Constantes globales (DPI, langues, limites)
│   ├── regex_shared.py        # Briques regex partagées (OCR_SEP, stopwords)
│   ├── regex_edf.py           # Regex métier EDF (ancres P1A/P1B/P1C)
│   ├── path_metadata.py       # Extraction année/fournisseur/indice sans OCR
│   ├── regle_zero_config.py   # Raisons et sous-dossiers de quarantaine
│   └── p1_config.py … p7_config.py  # Configuration par priorité
│
├── ocr/
│   ├── ocr_engine.py          # Interface PyMuPDF + Tesseract → OCRToken[]
│   ├── layout_rebuild.py      # Reconstruction Y→X (clustering géométrique)
│   └── ocr_quality.py         # Mesure qualité OCR (ratio lettres, token count)
│
├── extractors/
│   ├── base_extractor.py      # Contrat commun (ExtractResult, BaseExtractor)
│   ├── p1a_extractor.py       # Algorithme TKF géométrique + scoring Radar1L
│   ├── p1b_extractor.py       # Sandwich DESCRIPTION DE L'ÉCART
│   ├── p2_extractor.py        # Fuzzy match POE TCE (rapidfuzz WRatio ≥ 60%)
│   └── p3_extractor.py … p7_extractor.py
│
├── pipeline/
│   ├── priority_runner.py     # Chef d'orchestre P1A→P7 + REGLE_ZERO
│   ├── batch_processor.py     # Traitement séquentiel d'un lot avec BatchConfig
│   ├── quarantine.py          # Copie/déplace les PDFs KO par type de raison
│   └── state_store.py         # Persistance état de reprise (écriture atomique)
│
├── utils/
│   ├── text_cleaning.py       # Nettoyage texte OCR sans correction orthographe
│   ├── stop_cleaner.py        # 3 niveaux STOP (global / inline / post-strip)
│   ├── validation.py          # CRS — Contrôle de Recevabilité Sémantique
│   ├── sentence_split.py      # Extraction 1ère phrase (heuristiques faux-positifs)
│   └── logger.py              # Logger + trace explicite des fallbacks LAX
│
├── gui/
│   ├── app.py                 # Fenêtre Tkinter (thread-safe via after())
│   └── worker_pool.py         # Multiprocessing — N workers OCR en parallèle
│
├── exporters/
│   └── excel_exporter.py      # Export Excel (onglets Libelles + Statistiques)
│
├── diagnostics/
│   ├── self_check.py          # Vérifie Tesseract, langues, pipeline avant batch
│   ├── diagnostics_ocr_dump.py  # Dump tokens OCR (debug extraction)
│   └── regex_tester.py        # Teste une regex sur un dump sans relancer le pipeline
│
├── tools/
│   ├── nettoyer_p1b.py        # Nettoyage post-extraction libellés P1B
│   ├── completer_p1b.py       # Re-extraction ciblée sur cas KO P1B
│   └── inspect_end_not_found.py  # Diagnostic cas END_NOT_FOUND
│
└── scripts/
    └── run_folder.py          # CLI batch sans GUI
```

---

## Guide d'utilisation

### Prérequis système

```bash
# 1. Python 3.11+
# 2. Tesseract OCR 5.x avec les langues fra + eng
#    Windows : https://github.com/UB-Mannheim/tesseract/wiki
#    Linux   : sudo apt install tesseract-ocr tesseract-ocr-fra

# 3. Dépendances Python
pip install -r requirements.txt
```

### Lancer l'interface graphique (mode standard)

```bash
python main.py
```

L'interface permet de :
1. Sélectionner le dossier source de PDFs
2. Choisir le dossier de sortie
3. Configurer le nombre de workers
4. Suivre la progression en temps réel (OK/KO par priorité)
5. Arrêter proprement et reprendre plus tard

### Vérifier que la machine est prête

```bash
# Vérifie Tesseract, langues fra+eng, et un mini-pipeline complet
python diagnostics/self_check.py chemin/vers/un/test.pdf
```

### Mode batch CLI (sans GUI)

```bash
python scripts/run_folder.py \
  --input  /chemin/vers/pdfs \
  --output-dir /chemin/vers/sortie
```

### Déboguer un PDF qui n'est pas extrait

```bash
# Étape 1 — Voir ce que voit l'OCR (tokens + positions)
python diagnostics/diagnostics_ocr_dump.py mon_fichier.pdf --out debug/

# Étape 2 — Tester une regex sur les lignes reconstruites
python diagnostics/regex_tester.py \
  --file debug/dump_lines.txt \
  --pattern "(?im)^\s*DESCRIPTION.*ECART"
```

---

## Notions clés expliquées

### Clustering géométrique de lignes

> **Problème :** Tesseract renvoie des centaines de tokens (`word, x, y, conf`). Comment reconstituer des lignes de texte lisibles ?

**Solution :** regrouper les tokens dont la coordonnée Y est proche (± 10 pixels). Tous les tokens d'une même ligne partagent approximativement la même position verticale.

```
Token A : (x=50,  y=142) "DESCRIPTION"
Token B : (x=180, y=145) "DE"
Token C : (x=210, y=143) "L'ÉCART"
Token D : (x=50,  y=198) "Défaut"

Cluster Y≈143 → ["DESCRIPTION", "DE", "L'ÉCART"] → triés par X → "DESCRIPTION DE L'ÉCART"
Cluster Y≈198 → ["Défaut"]
```

### Contrôle de Recevabilité Sémantique (CRS)

Le CRS empêche d'accepter du bruit OCR comme un libellé valide. Un extracteur peut trouver une ancre et capturer du texte... mais ce texte peut être une suite de symboles (`"--- | --- | ---"`), un code (`"REB-FCF-14-16845"`), ou une ligne trop courte (`"KO"`).

Le CRS rejette ces cas et renvoie le PDF vers la priorité suivante ou en quarantaine, plutôt que d'accepter silencieusement un mauvais libellé.

### Quarantaine structurée

Les PDFs KO ne sont pas jetés — ils sont copiés dans un sous-dossier identifié par la raison de l'échec :

```
quarantine/
├── NO_ANCHOR/       → Aucune ancre trouvée dans le document
├── CRS_KO/          → Ancre trouvée mais libellé invalide (bruit, trop court)
├── OCR_EMPTY/       → PDF vide ou illisible (scan noir, pages blanches)
└── PDF_ERROR/       → Erreur lecture PDF (fichier corrompu, protégé)
```

Cette structuration permet à un expert métier d'analyser rapidement les cas difficiles par type de problème, et d'améliorer les regex en conséquence.

### Écriture atomique d'état

```
Sans atomicité :          Avec atomicité :
écrire run_state.json     écrire run_state.tmp
  → CRASH au milieu         rename .tmp → .json
  → fichier corrompu        → opération indivisible
  → reprise impossible      → fichier toujours cohérent
```

---

## Stack technique

| Catégorie | Outil | Usage |
|-----------|-------|-------|
| Extraction PDF native | PyMuPDF (fitz) 1.23 | Lecture texte natif + rasterisation |
| OCR | Tesseract 5.x + pytesseract | Reconnaissance caractères sur images |
| Image preprocessing | Pillow | Conversion PDF → image PIL |
| Fuzzy matching | rapidfuzz | Matching P2 (phrase quasi-fixe) |
| Export | openpyxl | Fichiers Excel multi-onglets |
| Interface | Tkinter (stdlib) | GUI sans dépendance externe |
| Parallélisme | multiprocessing (stdlib) | N workers OCR sur N cœurs CPU |
| Persistence | json + pathlib (stdlib) | État de reprise, écriture atomique |

---

## Auteur

**Emmanuel TSAGUE**  
Ingénieur — EDF MAD EDVANCE  
Formation Data Scientist — Datascientest 2024  
GitHub : [TSAGUE25](https://github.com/TSAGUE25)

---

*Projet EDF MAD EDVANCE — Pipeline OCR industriel pour la traçabilité documentaire du chantier EPR Flamanville 3*
