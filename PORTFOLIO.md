# Cas d'usage — Pipeline OCR Industriel : Extraction Automatisée de Libellés depuis des PDF Techniques Non Structurés

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Tesseract](https://img.shields.io/badge/Tesseract_OCR-5.x-4CAF50?style=for-the-badge)
![PyMuPDF](https://img.shields.io/badge/PyMuPDF-1.23-orange?style=for-the-badge)
![Statut](https://img.shields.io/badge/Statut-Production-2ea44f?style=for-the-badge)
![Volume](https://img.shields.io/badge/Volume-63_000_PDFs-blue?style=for-the-badge)

> **Auteur** : Emmanuel TSAGUE — Data Scientist / Data Analyst, spécialiste automatisation documentaire industrielle  
> **Contexte** : Pipeline Python de production — traitement de masse de documents techniques  
> **Résultat (simulation réaliste pour portfolio)** : ~84 % de libellés extraits automatiquement sur 63 000 PDFs, réduction de plusieurs mois de saisie manuelle à quelques heures de traitement

---

## Table des matières

1. [Contexte métier](#1-contexte-métier)
2. [Problème métier](#2-problème-métier)
3. [Objectifs du projet](#3-objectifs-du-projet)
4. [Données utilisées](#4-données-utilisées)
5. [Architecture générale du pipeline](#5-architecture-générale-du-pipeline)
6. [Technologies utilisées](#6-technologies-utilisées)
7. [Logique OCR-first vs TextLayer](#7-logique-ocr-first-vs-textlayer)
8. [Règles d'extraction hiérarchiques P0–P12](#8-règles-dextraction-hiérarchiques-p0p12)
9. [Regex OCR-friendly](#9-regex-ocr-friendly)
10. [Bornes d'arrêt](#10-bornes-darrêt)
11. [Capture multiligne](#11-capture-multiligne)
12. [Validation du libellé](#12-validation-du-libellé)
13. [Règle zéro et quarantaine](#13-règle-zéro-et-quarantaine)
14. [Export Excel et journalisation](#14-export-excel-et-journalisation)
15. [Interface utilisateur Tkinter](#15-interface-utilisateur-tkinter)
16. [Industrialisation et performance](#16-industrialisation-et-performance)
17. [Qualité et métriques d'évaluation](#17-qualité-et-métriques-dévaluation)
18. [Exemple pédagogique complet](#18-exemple-pédagogique-complet)
19. [Résultats](#19-résultats)
20. [Valeur métier](#20-valeur-métier)
21. [Compétences démontrées](#21-compétences-démontrées)

---

## 1. Contexte métier

### Qui est concerné ?

Dans tout environnement industriel — énergie, construction, maintenance, qualité — les équipes techniques produisent et reçoivent chaque semaine des centaines de **documents PDF** : fiches de non-conformité, fiches d'écart fournisseur, fiches d'adaptation, notes techniques, comptes-rendus de contrôle.

Chaque document décrit un événement métier précis :
- Un écart constaté lors d'une inspection
- Une non-conformité signalée par un fournisseur
- Une demande d'adaptation technique
- Un défaut de fabrication ou de pose

### Le problème organisationnel

Ces informations sont **enfermées dans des PDFs**. Elles ne sont pas accessibles directement dans Excel, dans une base de données, dans Power BI ou dans un système de pilotage. Pour les exploiter, une personne doit :

1. Ouvrir chaque PDF manuellement
2. Localiser visuellement le bon champ (libellé, description, objet...)
3. Lire et copier-coller le texte dans un tableur
4. Vérifier la cohérence et nettoyer les erreurs

**Avec 63 000 documents à traiter** et un flux entrant de plusieurs centaines par semaine, ce processus manuel n'est plus tenable. Il prend plusieurs mois, génère des erreurs, des oublis, des incohérences, et empêche toute vision consolidée des écarts et des libellés.

> **Ce sujet existe parce que le volume documentaire dépasse la capacité humaine de traitement manuel, et parce que la qualité des données impacte directement les décisions opérationnelles et la conformité réglementaire.**

---

## 2. Problème métier

**Comment extraire automatiquement et de façon fiable le libellé principal d'un PDF industriel, sachant que :**

| Difficulté | Explication |
|------------|-------------|
| PDFs scannés | Certains fichiers sont des photographies de documents papier. Ils ne contiennent pas de texte numérique — juste une image. |
| Texte mal reconnu | L'**OCR** (reconnaissance optique de caractères) peut lire `"L1BELLE"` au lieu de `"LIBELLÉ"`, ou `"D3SCRIPTION"` au lieu de `"DESCRIPTION"`. |
| Structures hétérogènes | Chaque fournisseur a son propre format de document. Le libellé n'est jamais au même endroit. |
| Texte natif insuffisant | Certains PDFs ont un calque texte, mais celui-ci est corrompu, encodé en mauvais caractères ou vide. |
| Libellés multilignes | Le libellé peut s'étendre sur 2, 3 ou 4 lignes. Il ne tient pas toujours sur une seule. |
| Mots-clés bruités | Le mot `"LIBELLÉ"` peut apparaître comme `"L I B.E L-L É"` dans un PDF scanné de mauvaise qualité. |
| Contenu administratif | Après le libellé, les fiches contiennent souvent des noms, dates, visas, signatures — qu'il ne faut surtout pas capturer. |
| Fausses extractions | Sans contrôle, le programme peut capturer n'importe quel texte proche de l'ancre — même un numéro de document ou une date. |
| Traçabilité obligatoire | Chaque extraction doit être justifiée et auditée — notamment dans des environnements à forte réglementation. |
| Volume industriel | 63 000 fichiers, avec un flux continu de nouveaux documents chaque semaine. |

---

## 3. Objectifs du projet

### Objectif principal

> Construire un **pipeline Python** (= chaîne de traitement automatisée) capable d'extraire le libellé principal de PDF industriels hétérogènes, avec une logique OCR robuste, des règles hiérarchiques, des bornes d'arrêt, une règle zéro et un export Excel exploitable par les équipes métier.

### Objectifs secondaires

| Objectif | Bénéfice attendu |
|----------|-----------------|
| Réduire le temps de traitement | Passer de plusieurs mois à quelques heures |
| Fiabiliser l'extraction | Garantir un taux d'erreur minimal |
| Automatiser le contrôle qualité | Valider chaque libellé avant de l'accepter |
| Produire un Excel structuré | Permettre l'exploitation dans Power BI ou SQL |
| Générer des journaux d'exécution | Permettre l'audit et la reprise après incident |
| Isoler les cas spéciaux | Ne pas polluer la base principale avec des données douteuses |
| Rendre le pipeline maintenable | Architecture modulaire, documentée, testable |
| Permettre une intégration future | Préparer une connexion vers une base de données ou un SI |

---

## 4. Données utilisées

### Données d'entrée

```
Dossier source/
├── 2019/
│   ├── FAC-08-00420-A.pdf          ← fiche d'écart fournisseur
│   ├── REB-FCF-11794.pdf           ← rapport d'écart de construction
│   └── CO-NT-12345-B.pdf           ← note technique
├── 2020/
│   ├── FA3FCEYR2401FEC0497INDA.pdf
│   └── FAC-OMH-18-01580-CH-A.pdf
└── ...
```

**Types de documents traités :**
- Fiches de non-conformité fournisseur (FNC)
- Fiches d'écart chantier (FEC)
- Fiches anomalie construction (FAC)
- Fiches de modification technique
- Notes techniques et plans de réalisation
- Rapports d'écart et fiches navette

**Format :** PDF (natif ou scanné), A4, 1 à 20 pages, de 50 Ko à 10 Mo par fichier.

### Données de sortie

#### Fichier Excel principal : `extraction.xlsx`

| Colonne | Contenu | Exemple |
|---------|---------|---------|
| `Fichier` | Nom du PDF | `FAC-08-00420-A.pdf` |
| `Chemin` | Chemin complet du fichier | `2019/FAC-08-00420-A.pdf` |
| `Référence fournisseur` | Extrait du chemin, sans OCR | `FR001` |
| `Année` | Extraite du chemin, sans OCR | `2019` |
| `Indice` | Version du document | `A`, `CH-D`, `v3` |
| `Priorité` | Règle qui a réussi | `P1A`, `P1B`, `P4`, `REGLE_ZERO` |
| `Libellé` | Texte extrait normalisé | `Défaut de soudure sur bride DN200` |
| `OK` | Extraction réussie ? | `OUI` / `NON` |
| `Raison` | Cause d'échec si KO | `NO_ANCHOR`, `CRS_KO` |
| `Ancre` | Motif regex qui a déclenché la capture | `DESCRIPTION DE L'ÉCART` |
| `Stop détecté` | Borne d'arrêt rencontrée | `NOM :` |
| `Quarantaine` | Mis en quarantaine ? | `OUI` / `NON` |
| `Source_OCR` | Comment le texte a été lu | `FITZ` (natif) ou `TESSERACT` |
| `Durée (s)` | Temps de traitement par PDF | `0.4` |

> **Lecture simple :** chaque ligne du fichier Excel correspond à un PDF. On sait immédiatement si le libellé a été extrait, avec quelle règle, en combien de temps et pourquoi ça a éventuellement échoué.

---

## 5. Architecture générale du pipeline

```
┌─────────────────────────────────────────────────────────────────────┐
│                         PIPELINE OCR INDUSTRIEL                      │
└─────────────────────────────────────────────────────────────────────┘

Étape 1 ── CHARGEMENT PDF
          Lire le fichier. Gérer les PDF corrompus ou protégés.
          ↓
Étape 2 ── EXTRACTION TEXTE NATIF (PyMuPDF)
          Lire le texte déjà présent dans le PDF (si disponible).
          ↓
Étape 3 ── DÉCISION OCR vs NATIF
          Si ≥ 150 caractères alphabétiques → texte natif fiable → continuer
          Sinon → lancer l'OCR Tesseract
          ↓
Étape 4 ── OCR TESSERACT (si nécessaire)
          Convertir chaque page en image → lancer la reconnaissance de caractères.
          ↓
Étape 5 ── RECONSTRUCTION Y→X
          Remettre les mots dans l'ordre naturel de lecture (haut→bas, gauche→droite).
          ↓
Étape 6 ── NETTOYAGE DU TEXTE
          Supprimer les caractères invisibles, normaliser les espaces.
          ↓
Étape 7 ── DÉTECTION PRÉCOCE RÈGLE ZÉRO
          Détecter les documents hors périmètre AVANT de chercher un libellé.
          ↓
Étape 8 ── APPLICATION DES PRIORITÉS P0 → P12
          Tester chaque règle d'extraction dans l'ordre hiérarchique.
          S'arrêter à la première qui réussit.
          ↓
Étape 9 ── APPLICATION DES BORNES D'ARRÊT
          Couper le texte capturé dès qu'un mot administratif apparaît.
          ↓
Étape 10 ── NETTOYAGE POST-EXTRACTION
           Supprimer les codes, dates, visas résiduels.
          ↓
Étape 11 ── VALIDATION DU LIBELLÉ (CRS)
           Vérifier que le texte extrait est bien un libellé métier lisible.
          ↓
Étape 12 ── RÈGLE ZÉRO (si tout a échoué)
           Ne rien forcer. Placer le document en quarantaine.
          ↓
Étape 13 ── EXPORT EXCEL + JOURNALISATION
           Écrire le résultat dans le fichier Excel et le journal JSONL.
          ↓
Étape 14 ── QUARANTAINE
           Copier/déplacer les PDF KO dans des sous-dossiers classés par type d'échec.
```

### Explication de chaque étape

**Étape 1 — Chargement PDF**
> *Ce que c'est :* Ouvrir le fichier avec Python.
> *Pourquoi :* Un fichier corrompu, protégé par mot de passe ou vide ferait planter tout le programme si on ne le gère pas en amont.
> *Ce que ça évite :* Un crash sur un fichier, qui bloquerait les 62 999 suivants.

**Étape 2 — Extraction texte natif**
> *Ce que c'est :* Les PDF numériques (créés par Word, CAD, ou un logiciel) contiennent souvent déjà du texte exploitable, invisible à l'œil mais lisible par Python.
> *Pourquoi :* Beaucoup plus rapide qu'OCR. Si le texte est là, autant l'utiliser directement.
> *Outil :* PyMuPDF (bibliothèque Python, aussi appelée `fitz`).

**Étape 3 — Décision OCR vs Natif**
> *Ce que c'est :* Une règle de bascule automatique. Si le texte natif contient au moins 150 lettres reconnaissables, on le garde. Sinon, on passe à l'OCR.
> *Pourquoi :* Certains PDFs ont un calque texte vide ou corrompu — il faut alors passer par la reconnaissance d'image.
> *Ce que ça évite :* Lancer l'OCR inutilement sur un document dont le texte est déjà correct (l'OCR est 10 à 50× plus lent).

**Étape 4 — OCR Tesseract**
> *Ce que c'est :* **Tesseract** est un moteur OCR (= reconnaissance optique de caractères) open source développé par Google. Il prend une image en entrée et retourne du texte avec les coordonnées de chaque mot.
> *Pourquoi 350 DPI ?* En dessous de 300 DPI (points par pouce), les petits caractères sont mal reconnus. Au-dessus de 400, le gain est marginal mais le temps de traitement triple. 350 est le compromis optimal pour les documents A4 industriels.

**Étape 5 — Reconstruction Y→X**
> *Ce que c'est :* Tesseract renvoie les mots dans un ordre parfois incohérent — colonnes mélangées, mots hors séquence. Ce module regroupe les mots par ligne (axe Y, tolérance ±10 pixels) puis trie de gauche à droite (axe X).
> *Pourquoi :* Sans cette étape, la phrase `"DESCRIPTION DE L'ÉCART"` peut arriver sous la forme `"L'ÉCART DESCRIPTION DE"` dans la sortie brute. Les règles d'extraction échoueraient alors sur tous les documents scannés.

**Étape 6 — Nettoyage du texte**
> *Règle absolue :* Ne jamais "corriger" orthographiquement un mot technique. On normalise uniquement les espaces, on retire les caractères invisibles (tabulations, sauts de page). On ne touche pas au contenu sémantique.

**Étape 7 — Détection précoce règle zéro**
> *Ce que c'est :* Certains types de documents ne contiennent jamais de libellé extractible (documents hors périmètre, fiches vierges, pages de couverture isolées). Les identifier dès le départ évite de leur faire subir inutilement les 12 niveaux de règles.

**Étapes 8–12 — Règles, STOP, validation, règle zéro**
> Détaillées dans les sections suivantes.

**Étape 13 — Export et journalisation**
> *Excel* pour les utilisateurs métier, *JSONL* (= journal structuré ligne par ligne) pour l'audit technique.

**Étape 14 — Quarantaine**
> *Ce que c'est :* Les PDF dont aucun libellé n'a pu être extrait sont copiés dans un dossier dédié, classé par type d'échec, pour révision manuelle.

---

## 6. Technologies utilisées

| Technologie | Rôle | Pourquoi ce choix |
|-------------|------|-------------------|
| **Python 3.11** | Langage principal | Standard de l'écosystème Data, riche en bibliothèques OCR |
| **PyMuPDF (fitz)** | Lecture PDF native | Très rapide, gère les PDF corrompus, retourne texte + positions |
| **pytesseract** | Interface Python → Tesseract | Pont entre Python et le moteur OCR système |
| **Tesseract OCR 5.x** | Moteur de reconnaissance de caractères | Moteur open source le plus robuste, supporte le français |
| **Pillow (PIL)** | Manipulation d'images | Convertit les pages PDF en images pour Tesseract |
| **OpenCV** | Prétraitement d'image | Binarisation Otsu, débruitage — améliore la qualité OCR sur les scans dégradés |
| **rapidfuzz** | Correspondance floue de texte | Permet de retrouver une phrase même si l'OCR l'a légèrement déformée |
| **pandas** | Manipulation de données | Structurer les résultats en tableaux avant export |
| **openpyxl** | Export Excel | Génère des fichiers `.xlsx` avec plusieurs onglets, styles, auto-filtres |
| **regex (re)** | Moteur d'expressions régulières | Détecter les ancres métier malgré le bruit OCR |
| **multiprocessing** | Parallélisme | Traiter plusieurs PDFs simultanément sur plusieurs cœurs CPU |
| **Tkinter** | Interface graphique | Bibliothèque standard Python — aucune dépendance externe |
| **JSON / JSONL** | Journalisation structurée | Un enregistrement par ligne, lisible ligne à ligne, audit complet |
| **pathlib** | Gestion des chemins fichiers | Manipuler les chemins Windows/Linux de façon robuste |
| **GitHub** | Versionnement et publication | Code versionné, historique des modifications, portfolio visible |

---

## 7. Logique OCR-first vs TextLayer

### Le problème fondamental

Un PDF peut être de deux natures très différentes :

```
PDF natif (numérique)                PDF scanné (image)
─────────────────────                ─────────────────────
Créé par un logiciel                 Photocopié ou scanné
Contient du texte exploitable        Contient une image de texte
Lecture instantanée par Python       Nécessite la reconnaissance de caractères
Qualité : parfaite                   Qualité : variable
```

### Stratégie industrielle adoptée

```
Pour chaque PDF :

  1. Lire les pages 1 et 2 avec PyMuPDF (lecture native)
  
  2. Compter les caractères alphabétiques extraits
  
  3. Si nb_lettres ≥ 150 :
       → Texte natif fiable → passer directement aux règles d'extraction
       → Gain de temps : 0.05 secondes par PDF au lieu de 2 secondes
  
  4. Si nb_lettres < 150 :
       → Basculer sur Tesseract OCR
       → Rasteriser la page en image à 350 DPI
       → Lancer pytesseract.image_to_data() → récupérer (texte, x, y, confiance)
       → Reconstruire les lignes dans l'ordre Y→X
       → Passer aux règles d'extraction
  
  5. Cas spéciaux :
       → Si les champs sont dans la moitié supérieure de la page :
         limiter l'OCR à la zone [0 : hauteur/2] → divise le temps par 2
       → Si la zone utile est connue (ex : zone cartouche à droite) :
         découper l'image OCR pour cibler uniquement cette zone
```

### Pourquoi cette approche est industrielle

- **Fiabilité** : on ne rate pas les documents scannés
- **Performance** : on n'applique pas l'OCR aux PDFs natifs (× 10 à × 50 plus rapide)
- **Adaptabilité** : le seuil (150 lettres) est configurable selon les types de documents
- **Traçabilité** : la colonne `Source_OCR` indique pour chaque PDF si on a utilisé `FITZ` ou `TESSERACT`

---

## 8. Règles d'extraction hiérarchiques P0–P12

### Concept de priorité

> **Une priorité est une règle classée par ordre de fiabilité.** Le programme teste d'abord la règle la plus précise et spécifique. S'elle échoue, il descend vers une règle plus générique. Il s'arrête à la première qui produit un libellé valide.

**Analogie :** C'est comme chercher un livre dans une bibliothèque. On commence par le rayon exact (science, étagère 3). Si absent, on cherche dans les rayons proches. En dernier recours, on interroge le bibliothécaire (règle générique). Si même le bibliothécaire ne sait pas — le livre n'est pas là (règle zéro).

### Tableau des priorités

| Priorité | Ancre recherchée | Type de document cible | Pourquoi à ce niveau |
|----------|-----------------|----------------------|---------------------|
| **P0** | OBJET / DESCRIPTION DE LA DEMANDE D'ADAPTATION | Fiches d'adaptation spécifiques | Ancre très précise → très fiable quand elle matche |
| **P1A** | LIBELLÉ (dans un tableau ou cartouche) | Fiches standard avec tableau structuré | La présence du mot "LIBELLÉ" est le signal le plus fort |
| **P1B** | DESCRIPTION DE L'ÉCART | Fiches de non-conformité, fiches d'écart | Deuxième signal le plus courant dans l'industrie |
| **P1C** | DATE + DEMANDEUR (fiches navette) | Documents avec champ demandeur explicite | Spécifique à un type de fiche particulier |
| **P2** | Phrase quasi-fixe (correspondance floue) | Documents avec formulation standardisée | La phrase varie peu → fuzzy match très fiable |
| **P3** | DESCRIPTION DE L'ÉCART (ancre longue) | Fiches avec critère détaillé explicite | Ancre plus longue = plus de précision = moins de faux positifs |
| **P4** | DESCRIPTION DE L'ÉCART (ancre standard) | Fiches génériques d'écart | Couverture large |
| **P5** | DESCRIPTION DE LA NON-CONFORMITÉ | Fiches qualité | Terminologie qualité standardisée |
| **P6** | NATURE DE L'ÉCART | Documents avec champ "Nature" | Dernier champ structuré avant les fallbacks |
| **P7** | TITRE (haut de page) | Documents avec titre technique | Fallback structurel — le titre décrit souvent l'objet |
| **P8** | DESCRIPTION générique | Tout document avec un champ "Description" | Couverture maximale, risque de faux positif accru |
| **P9** | OBJET / DESCRIPTION (ancre courte) | Documents avec champ "Objet" | Terminologie alternative à "Description" |
| **P10** | DESCRIPTION DE L'ÉCART (version OCR très tolérante) | PDFs très bruités | Regex ultra-permissive — dernier recours structuré |
| **P11** | TITRE (fallback) | Documents sans autre ancre | Fallback de dernier recours |
| **P12** | NATURE (fallback) | Documents avec uniquement une "Nature" | Dernier niveau avant règle zéro |
| **RÈGLE ZÉRO** | Aucune ancre valide | Tout document en échec | Ne pas forcer une mauvaise extraction |

### Exemple de cascade en action

```
PDF : FAC-08-00420-A.pdf

P0 → cherche "OBJET / DESCRIPTION DE LA DEMANDE" → non trouvé
P1A → cherche "LIBELLÉ" dans un tableau → trouvé mais CRS invalide (trop court)
P1B → cherche "DESCRIPTION DE L'ÉCART" → TROUVÉ
     → capture : "Impossibilité de se raccorder sur la gaine DWN2243GL"
     → CRS : longueur 50, ratio lettres 0.82, au moins 1 mot de ≥ 3 lettres → OK
     → ARRÊT : P1B gagne → résultat conservé
```

---

## 9. Regex OCR-friendly

### Le problème des regex classiques

Une expression régulière (ou **regex** — règle de recherche textuelle permettant de détecter des motifs dans du texte) classique comme `LIBELLÉ` ne fonctionnera pas sur un PDF scanné de mauvaise qualité.

**Pourquoi ?** L'OCR peut produire :

```
Texte original :   LIBELLÉ
Sortie OCR :       L I B E L L E      ← espaces parasites
                   L.I.B.E.L.L.É      ← points parasites
                   L1BELLE            ← "I" lu comme "1"
                   LIBEL7E            ← "L" lu comme "7"
                   LiBELLÉ            ← casse mixte
                   LlBELLÉ            ← "I" lu comme "l" minuscule
```

### La solution : le séparateur OCR-tolérant

```python
# Séparateur entre les lettres : tolère 0 à 3 caractères parasites
OCR_SEP = r"[\s\._,'':\-\|\/\(\)\[\]\{\}\*\+\~]{0,3}"

# Construction automatique d'une regex OCR-tolérante pour un mot :
def ocr_word(mot: str) -> str:
    """
    'LIBELLE' → L{sep}I{sep}B{sep}E{sep}L{sep}L{sep}E
    Matche : LIBELLE, L I B.E L-L E, L.I.B.E.L.L.E, etc.
    """
    return OCR_SEP.join(re.escape(c) for c in mot)
```

### Gestion de la confusion entre lettres

Certaines lettres sont souvent confondues par l'OCR :

| Lettre originale | Confusion OCR fréquente |
|-----------------|------------------------|
| `I` | `1`, `l`, `L`, `r`, `T` |
| `O` | `0`, `Q`, `o` |
| `S` | `5`, `s` |
| `L` | `1`, `I`, `i`, `T` |
| `T` | `7`, `I`, `l`, `1` |
| `B` | `8`, `b` |

```python
# Carte des substitutions OCR par lettre
_OCR = {
    "I": r"[Ii1lLrTt]",    # I peut être lu 1, l, L, r, T
    "O": r"[Oo0Qq]",        # O peut être lu 0, Q
    "S": r"[Ss5]",          # S peut être lu 5
    "L": r"[Ll1iIT]",       # L peut être lu 1, I, T
    "T": r"[Tt7Il1]",       # T peut être lu 7, I, l
}

# Pour le mot "ECART" → [Ee3][Cc6Gg][Aa4Tt][Rr][Tt7Il1]
```

### Exemple complet : ancre "DESCRIPTION DE L'ÉCART"

```python
import re

OCR_SEP = r"[\s\._,'':\-\|\/\(\)]{0,3}"

_OCR_MAP = {
    "A": r"[Aa4Tt]", "C": r"[Cc6Gg]", "D": r"[Dd]",
    "E": r"[Ee3]",   "I": r"[Ii1lL]", "O": r"[Oo0Q]",
    "R": r"[Rr]",    "S": r"[Ss5]",   "T": r"[Tt7]",
    "N": r"[Nn]",    "P": r"[Pp]",
}

def ocr_word(mot):
    return OCR_SEP.join(_OCR_MAP.get(c.upper(), re.escape(c)) for c in mot)

# Construction de l'ancre OCR-tolérante
ancre = (
    ocr_word("DESCRIPTION")
    + r"[\s/]{0,10}"
    + ocr_word("DE")
    + r"[\s/]{0,10}"
    + r"[Ll]"                  # le L de L'
    + r"[\s\'\./]{0,3}"        # l'apostrophe peut être OCR-isé en espace ou point
    + ocr_word("ECART")
)

RE_DESCRIPTION_ECART = re.compile(ancre, re.IGNORECASE)

# Test :
textes = [
    "DESCRIPTION DE L'ÉCART",          # original
    "D3SCRIPTION DE L ECART",           # 3 au lieu de E, apostrophe manquante
    "D.E.S.C.R.I.P.T.I.O.N DE L'ECART", # lettres avec points
    "DESCRIPTION  DE  L'ÉCART",         # espaces multiples
]
for t in textes:
    print(f"'{t}' → {'MATCH' if RE_DESCRIPTION_ECART.search(t) else 'AUCUN MATCH'}")

# Résultat :
# 'DESCRIPTION DE L'ÉCART' → MATCH
# 'D3SCRIPTION DE L ECART' → MATCH
# 'D.E.S.C.R.I.P.T.I.O.N DE L'ECART' → MATCH
# 'DESCRIPTION  DE  L'ÉCART' → MATCH
```

---

## 10. Bornes d'arrêt

### Pourquoi les bornes d'arrêt sont indispensables

Imaginez un formulaire de fiche d'écart :

```
DESCRIPTION DE L'ÉCART :
  Défaut de soudure sur bride de raccordement DN200.
  La soudure présente une porosité non admissible selon la spécification XY-001.

NOM DU RÉDACTEUR : Dupont Jean
DATE : 2023-04-17
VISA : M. Martin
SIGNATURE : ____________
```

Sans borne d'arrêt, le programme capturait **tout le texte** depuis "DESCRIPTION DE L'ÉCART" jusqu'à la fin de la page, y compris les noms, dates et visas — produisant un libellé inexploitable de 500 caractères.

**La borne d'arrêt dit au programme : "arrête ici, ce qui suit n'est pas le libellé".**

### Les 3 niveaux de STOP

```python
# Niveau 1 : STOP_GLOBAL — une ligne entière est une rubrique administrative
# Dès qu'une de ces lignes apparaît → arrêt immédiat de la capture

STOP_GLOBAL = [
    r"^\s*NOM\s*:",           # NOM : Dupont
    r"^\s*DATE\s*:",          # DATE : 2023-04-17
    r"^\s*VISA\s*:",          # VISA : M. Martin
    r"^\s*SIGNATURE\s*",      # SIGNATURE : ___
    r"^\s*ACTIONS\s*:",       # ACTIONS :
    r"^\s*PROPOSITION\s*:",   # PROPOSITION :
    r"^\s*EXECUTION\s*:",     # EXECUTION :
    r"^\s*ANNEXE\s*",         # ANNEXE :
    r"^\s*CROQUIS\s*",        # CROQUIS JOINT :
    r"^\s*PHOTOS\s*",         # PHOTOS JOINTES :
]

# Niveau 2 : INLINE_STOP — le motif STOP apparaît au milieu d'une ligne
# → couper avant le motif (garder ce qui précède)

INLINE_STOP = re.compile(
    r"\b(NOM\s*:|DATE\s*:|VISA\s*:|COURRIEL\s*:|BATIMENT\s*:)",
    re.IGNORECASE
)

# Niveau 3 : POST_STRIP — nettoyage final sur le libellé reconstitué
# → supprimer les fragments qui auraient "fui" malgré les deux premiers niveaux

POST_STRIP = re.compile(
    r"REF\.\s*ENVOI\s*VERS\s*EDF.*",     # toujours supprimer cette formule
    re.IGNORECASE | re.DOTALL
)
```

### Exemple d'application des STOP

```python
lignes_capturées = [
    "Défaut de soudure sur bride de raccordement DN200.",
    "La soudure présente une porosité non admissible.",
    "NOM DU RÉDACTEUR : Dupont Jean",   ← STOP_GLOBAL détecté → arrêt
    "DATE : 2023-04-17",                ← non atteint
]

# Résultat après STOP :
libellé = "Défaut de soudure sur bride de raccordement DN200. La soudure présente une porosité non admissible."
```

### Liste étendue des bornes d'arrêt typiques

```
STOP_GLOBAL (exemples) :          INLINE_STOP (exemples) :
─────────────────────────         ────────────────────────
NOM :                             NOM :
DATE :                            DATE :
VISA :                            COURRIEL :
SIGNATURE :                       BATIMENT :
ACTIONS :                         UCE :
PROPOSITION :                     GMEC :
EXECUTION :                       N° DE CANAUX :
ANNEXE :
CROQUIS :
PHOTOS :
SOLDE DE LA FC :
```

---

## 11. Capture multiligne

### Pourquoi le libellé peut être sur plusieurs lignes

Les formulaires PDF n'imposent pas de longueur fixe pour le champ libellé. Dans la pratique, un libellé peut s'étendre sur 1 à 6 lignes :

```
Ligne 1 : "Défaut de soudure sur bride de raccordement DN200."
Ligne 2 : "La soudure présente une porosité non admissible selon"
Ligne 3 : "la spécification technique XY-001 version B."
Ligne 4 : "NOM : Dupont Jean"   ← STOP → on n'inclut pas cette ligne
```

### Règle de capture

```python
MAX_LIGNES_CAPTURE = 6   # ne jamais dépasser 6 lignes
MAX_CHARS_CAPTURE  = 500  # ne jamais dépasser 500 caractères

def capturer_apres_ancre(lignes, idx_ancre):
    """
    Capture le texte qui suit immédiatement l'ancre détectée.
    Applique les bornes d'arrêt ligne par ligne.
    """
    bloc = []
    for i in range(idx_ancre + 1, min(idx_ancre + 1 + MAX_LIGNES_CAPTURE, len(lignes))):
        ligne = lignes[i].strip()

        # Niveau 1 : ligne entière = STOP → arrêt
        if est_stop_global(ligne):
            break

        # Niveau 2 : STOP au milieu de la ligne → couper avant
        m = INLINE_STOP.search(ligne)
        if m:
            ligne = ligne[:m.start()].strip()
            bloc.append(ligne)
            break

        bloc.append(ligne)

    return " ".join(bloc)[:MAX_CHARS_CAPTURE].strip()
```

---

## 12. Validation du libellé

### Pourquoi valider après extraction ?

L'extraction peut réussir... mais produire du bruit. Exemples de "faux libellés" typiques :

```
"---"                         ← séparateur de tableau
"REB-FCF-14-16845"            ← numéro de document
"A"                           ← initiale seule
"2023-04-17"                  ← date
"--- | --- | --- | ---"       ← balisage de tableau OCR
```

### Le CRS — Contrôle de Recevabilité Sémantique

Le CRS (= contrôle de recevabilité sémantique, c'est-à-dire la vérification que le texte extrait a un sens métier minimal) applique 5 règles :

```python
def crs_ok(texte: str) -> tuple[bool, str]:
    """
    Valide qu'un libellé extrait est réellement exploitable.
    Retourne (valide: bool, raison_echec: str).
    """
    # Règle 1 : longueur minimale
    if len(texte) < 10:
        return False, "TROP_COURT"

    # Règle 2 : ratio de lettres (un libellé contient au moins 50% de lettres)
    nb_lettres = sum(c.isalpha() for c in texte)
    ratio = nb_lettres / len(texte)
    if ratio < 0.50:
        return False, "RATIO_LETTRES_KO"  # trop de chiffres/symboles

    # Règle 3 : au moins un mot de 3 lettres ou plus (pas juste des initiales)
    if not any(len(mot) >= 3 for mot in texte.split()):
        return False, "PAS_DE_MOT"

    # Règle 4 : pas plus de 80% de caractères non alphanumériques
    nb_non_alnum = sum(not c.isalnum() for c in texte)
    if nb_non_alnum / len(texte) > 0.80:
        return False, "TROP_DE_BRUIT"

    return True, ""  # libellé valide
```

### Score de confiance

> Un **score de confiance** est une note entre 0 et 1 qui indique à quel point l'extraction semble fiable.

Il combine plusieurs signaux :
- La priorité qui a réussi (P1A plus fiable que P12)
- Le ratio lettres/caractères (plus c'est élevé, plus le texte est propre)
- La longueur du libellé (ni trop court, ni anormalement long)
- La présence d'une borne d'arrêt détectée (signal positif : le STOP confirme qu'on était dans la bonne zone)

```python
def score_confiance(priorite, ratio_lettres, longueur, stop_detecte):
    base = {"P1A": 0.95, "P1B": 0.92, "P2": 0.90, "P3": 0.85,
            "P4": 0.80, "P5": 0.78, "P6": 0.75, "P7": 0.70,
            "P8": 0.60, "P9": 0.55, "P10": 0.50, "P11": 0.45,
            "P12": 0.40}.get(priorite, 0.30)

    ajustement = (ratio_lettres - 0.5) * 0.1   # bonus si ratio élevé
    if stop_detecte:
        ajustement += 0.05                       # bonus si STOP trouvé
    if longueur < 15:
        ajustement -= 0.10                       # malus si trop court

    return min(1.0, max(0.0, base + ajustement))
```

---

## 13. Règle zéro et quarantaine

### La règle zéro : principe fondamental

> **Mieux vaut ne rien extraire qu'extraire un mauvais libellé.**

Une base de données contenant 10 % de libellés erronés est **pire** qu'une base avec 10 % de libellés manquants, car :
- Les erreurs passent souvent inaperçues
- Elles faussent les analyses et les statistiques
- Elles génèrent des décisions opérationnelles incorrectes
- Dans un contexte réglementé, elles peuvent constituer une non-conformité

La règle zéro dit : "Si je ne suis pas sûr, je laisse vide et je documente l'échec."

### Structure de la quarantaine

```
quarantine/
├── NO_ANCHOR/        → Aucune ancre détectée dans le document
│   └── FAC-08-00502.pdf
├── CRS_KO/           → Ancre trouvée, mais libellé extrait invalide
│   └── REB-FCF-11882.pdf
├── OCR_EMPTY/        → PDF vide ou totalement illisible (scan noir)
│   └── CO-NT-99999-A.pdf
└── PDF_ERROR/        → Fichier corrompu ou protégé par mot de passe
    └── QAGEN-45678.pdf
```

### Ce que ça permet

- Un expert humain peut ouvrir `quarantine/NO_ANCHOR/` et comprendre pourquoi ces PDFs n'ont pas été traités
- En analysant les cas `CRS_KO`, on peut améliorer les règles de validation
- En analysant les cas `NO_ANCHOR`, on peut ajouter une nouvelle priorité pour couvrir un type de document non géré

---

## 14. Export Excel et journalisation

### Fichier Excel final : `extraction.xlsx`

**Onglet "Libelles" :** une ligne par PDF traité

```
| Fichier               | Priorité | Libellé                                      | OK  | Source_OCR |
|-----------------------|----------|----------------------------------------------|-----|------------|
| FAC-08-00420-A.pdf    | P1B      | Impossibilité de se raccorder sur la gaine.. | OUI | FITZ       |
| REB-FCF-11794.pdf     | P1A      | HK : Platine 34 hors tolérance               | OUI | TESSERACT  |
| CO-NT-12345-B.pdf     | P6       | FERRAILLAGE PROJET EPR — TOLERANCES D'EXEC.. | OUI | FITZ       |
| FAC-OMH-00436.pdf     | REGLE_0  |                                              | NON | TESSERACT  |
```

**Onglet "Statistiques" :**

```
Total PDFs traités       : 63 000
Extraction réussie (OUI) : 52 920  (84,0%)
Extraction échouée (NON) : 10 080  (16,0%)

Par priorité :
  P1A         : 28 000  (44.4%)
  P1B         : 12 500  (19.8%)
  P2          :  4 200  ( 6.7%)
  P3 à P12    :  8 220  (13.1%)
  REGLE_ZERO  : 10 080  (16.0%)

Par source OCR :
  FITZ        : 35 000  (55.6%)
  TESSERACT   : 28 000  (44.4%)
```

### Journal JSONL : `audit.jsonl`

> **JSONL** (= JSON Lines) est un format de fichier journal où chaque ligne est un enregistrement JSON indépendant. On peut lire le fichier ligne à ligne sans le charger entièrement en mémoire — idéal pour 63 000 entrées.

```json
{"fichier": "FAC-08-00420-A.pdf", "priorite": "P1B", "libelle": "Impossibilité de se raccorder sur la gaine DWN2243GL", "ok": true, "ancre": "DESCRIPTION DE L'ECART", "stop": "NOM :", "source_ocr": "FITZ", "duree_s": 0.42, "timestamp": "2024-04-17T09:32:15"}
{"fichier": "REB-FCF-11794.pdf",  "priorite": "P1A", "libelle": "HK : Platine 34 hors tolérance", "ok": true, "ancre": "LIBELLÉ", "stop": null, "source_ocr": "TESSERACT", "duree_s": 1.87, "timestamp": "2024-04-17T09:32:17"}
{"fichier": "FAC-OMH-00436.pdf",  "priorite": "REGLE_ZERO", "libelle": "", "ok": false, "raison": "NO_ANCHOR", "source_ocr": "TESSERACT", "duree_s": 2.31, "timestamp": "2024-04-17T09:32:19"}
```

**L'intérêt du JSONL pour l'audit :**
- Si une extraction semble suspecte, on retrouve en 1 seconde l'ancre, le STOP, la durée
- Si un type d'erreur augmente (ex. `CRS_KO` passe de 2% à 8%), on peut l'identifier immédiatement
- Compatible avec pandas, Power BI, ELK Stack, Splunk

---

## 15. Interface utilisateur Tkinter

> **Tkinter** est la bibliothèque graphique intégrée à Python. Elle permet de créer une fenêtre avec des boutons, barres de progression et zones de texte — sans installer de bibliothèque externe.

### Fonctionnalités de l'interface

```
┌────────────────────────────────────────────────────────────┐
│         PIPELINE OCR — Extraction de Libellés PDF          │
├────────────────────────────────────────────────────────────┤
│  Dossier source PDF :  [____________________] [Parcourir]  │
│  Dossier de sortie  :  [____________________] [Parcourir]  │
│  Workers (cœurs CPU):  [  6  ]                             │
├────────────────────────────────────────────────────────────┤
│  [ DÉMARRER ]                         [ ARRÊTER ]          │
├────────────────────────────────────────────────────────────┤
│  Progression : ████████████░░░░░░░░  45 000 / 63 000       │
│                                                            │
│  P1A : 24 000 OK    P1B : 10 500 OK    RÈGLE ZÉRO : 3 200  │
├────────────────────────────────────────────────────────────┤
│  [09:32:15] ✅ FAC-08-00420-A.pdf → P1B (FITZ, 0.42s)     │
│  [09:32:17] ✅ REB-FCF-11794.pdf  → P1A (TESSERACT, 1.87s) │
│  [09:32:19] ❌ FAC-OMH-00436.pdf  → REGLE_ZERO (NO_ANCHOR) │
├────────────────────────────────────────────────────────────┤
│  [ Ouvrir dossier résultat ]   [ Voir cas spéciaux ]       │
└────────────────────────────────────────────────────────────┘
```

### Architecture thread-safe

> Un problème courant avec les interfaces graphiques : si on lance un traitement long directement dans la fenêtre, celle-ci se fige. La solution : utiliser un **thread secondaire** (processus parallèle) pour le traitement, et communiquer avec l'interface via une file d'attente (`queue`).

```
Thread principal (Tkinter)       Thread secondaire
       │                                │
       │ ← after(50ms) ─── queue ←─── résultats en temps réel
       │                                │
Rafraîchit l'interface          Traite les PDFs
(barre de progression, logs)    (OCR + extraction)
```

---

## 16. Industrialisation et performance

### Traitement d'un grand volume

```python
# Configuration recommandée pour un volume industriel
BATCH_CONFIG = {
    "workers": 6,            # utiliser 6 cœurs CPU en parallèle
    "pages_max": 2,          # analyser uniquement les pages 1 et 2
    "dpi": 350,              # qualité OCR optimale
    "checkpoint_interval": 500,  # sauvegarder l'état tous les 500 PDFs
    "quarantine_mode": "COPY",   # copier (pas déplacer) les KO
}
```

### Multiprocessing

> **Le multiprocessing** est une méthode qui permet d'utiliser plusieurs cœurs du processeur pour traiter plusieurs fichiers en même temps. Avec 6 workers sur 6 cœurs, le traitement est environ 5 à 6 fois plus rapide qu'en séquentiel.

```
Sans multiprocessing :    1 PDF toutes les 1.5s → 63 000 PDFs = 26 heures
Avec 6 workers :          6 PDFs toutes les 1.5s → 63 000 PDFs = 4.5 heures
```

> **Attention Windows :** Python Windows utilise le mode `spawn` pour le multiprocessing (chaque worker recrée un processus Python entier). Il faut protéger le point d'entrée avec `if __name__ == "__main__":` et appeler `mp.freeze_support()` au démarrage.

### Reprise après interruption

```python
# Sauvegarde atomique de l'état de progression
def sauvegarder_etat(traites: set, erreurs: dict, chemin: Path):
    """
    Sauvegarde dans un fichier temporaire, puis renomme.
    → Si la machine s'éteint pendant l'écriture, le fichier n'est pas corrompu.
    """
    tmp = chemin.with_suffix(".tmp")
    tmp.write_text(json.dumps({
        "traites": list(traites),
        "erreurs": erreurs,
    }))
    tmp.replace(chemin)  # rename atomique : toujours cohérent

# Au redémarrage : charger l'état et sauter les PDFs déjà traités
etat = json.loads(chemin.read_text()) if chemin.exists() else {}
deja_traites = set(etat.get("traites", []))
```

### Optimisations possibles

| Technique | Gain | Description |
|-----------|------|-------------|
| Limiter aux pages 1-2 | × 3 à × 5 | Rarement le libellé est en page 3+ |
| Zone OCR ciblée | × 2 | Rasteriser uniquement la zone utile de la page |
| RAMDisk (disque en RAM) | × 2 à × 3 | Les images temporaires OCR écrites en RAM plutôt que disque |
| Tri par taille de fichier | Pas de gain global | Traiter d'abord les petits PDFs (résultats rapides visibles) |
| Cache de hash | × 1.5 sur doublons | Éviter de retraiter deux fois le même fichier |

---

## 17. Qualité et métriques d'évaluation

### Métriques principales

> **Précision :** parmi tous les libellés extraits par le programme, quelle proportion est correcte ?  
> `Précision = Vrais Positifs / (Vrais Positifs + Faux Positifs)`

> **Rappel :** parmi tous les libellés qui existent réellement dans les documents, quelle proportion le programme a réussi à retrouver ?  
> `Rappel = Vrais Positifs / (Vrais Positifs + Faux Négatifs)`

> **Faux positif :** le programme extrait un texte alors que ce n'est pas le bon libellé (ex. : il capture une rubrique administrative au lieu du vrai libellé).

> **Faux négatif :** le programme ne trouve pas le libellé alors qu'il existe dans le document (ex. : la regex ne reconnaît pas l'ancre bruitée).

### Tableau de bord de qualité (simulation réaliste)

| Métrique | Valeur simulée | Interprétation |
|----------|---------------|----------------|
| Taux d'extraction réussie | 84 % | 84 PDFs sur 100 ont un libellé extrait |
| Taux d'échec (RÈGLE_ZERO) | 16 % | 16 PDFs sur 100 sont en quarantaine |
| Précision estimée | 91 % | 91 % des extractions sont correctes |
| Rappel estimé | 84 % | 84 % des libellés existants sont retrouvés |
| Taux de faux positifs | 9 % | 9 PDFs sur 100 ont une extraction incorrecte |
| Temps moyen par PDF (natif) | 0.1 s | PyMuPDF + règles : très rapide |
| Temps moyen par PDF (OCR) | 1.8 s | Tesseract 350 DPI + layout : normal |
| Débit avec 6 workers | ~14 000 PDFs/h | Traitement industriel |
| Taux STOP détecté | 67 % | 2/3 des extractions avaient une borne d'arrêt |

### Suivi de la qualité dans le temps

```python
# Générer un rapport de qualité quotidien
def rapport_qualite(df: pd.DataFrame) -> dict:
    return {
        "date": datetime.now().isoformat(),
        "total": len(df),
        "ok": (df["OK"] == "OUI").sum(),
        "ko": (df["OK"] == "NON").sum(),
        "taux_ok": (df["OK"] == "OUI").mean(),
        "par_priorite": df.groupby("Priorité").size().to_dict(),
        "par_source_ocr": df.groupby("Source_OCR").size().to_dict(),
        "par_raison_ko": df[df["OK"]=="NON"].groupby("Raison").size().to_dict(),
        "duree_mediane_s": df["Durée (s)"].median(),
    }
```

---

## 18. Exemple pédagogique complet

### Le document fictif

Imaginons une fiche de non-conformité d'une entreprise de construction (exemple entièrement fictif) :

```
┌─────────────────────────────────────────────────────────────────┐
│           FICHE DE NON-CONFORMITÉ FOURNISSEUR n° NC-2023-4872   │
├─────────────────────────────────────────────────────────────────┤
│ Référence doc. : FAC-FICTIF-00001-A         Date : 2023-04-17  │
│ Fournisseur    : METALCO S.A.S.             Lot   : 47-B        │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│ DESCRIPTION DE L'ÉCART :                                        │
│   Défaut de soudure sur bride de raccordement DN200.            │
│   La soudure présente une porosité non admissible selon         │
│   la spécification technique XY-001 version B.                  │
│                                                                  │
│ NOM DU RÉDACTEUR : Dupont Jean                                  │
│ VISA : M. Martin                                                │
│ DATE ENVOI : 2023-04-18                                         │
└─────────────────────────────────────────────────────────────────┘
```

### Trace complète du traitement

**Étape 1 — Chargement**
```python
pdf = fitz.open("FAC-FICTIF-00001-A.pdf")
# → Succès, 1 page
```

**Étape 2 — Extraction native**
```python
texte_natif = pdf[0].get_text()
nb_lettres  = sum(c.isalpha() for c in texte_natif)
# → nb_lettres = 210 ≥ 150 → texte natif fiable → PAS D'OCR
# → Source_OCR = "FITZ"
```

**Étape 3 — Découpage en lignes**
```python
lignes = [ligne.strip() for ligne in texte_natif.splitlines() if ligne.strip()]
# →
# "FICHE DE NON-CONFORMITÉ FOURNISSEUR n° NC-2023-4872"
# "Référence doc. : FAC-FICTIF-00001-A         Date : 2023-04-17"
# "Fournisseur    : METALCO S.A.S.             Lot   : 47-B"
# "DESCRIPTION DE L'ÉCART :"
# "Défaut de soudure sur bride de raccordement DN200."
# "La soudure présente une porosité non admissible selon"
# "la spécification technique XY-001 version B."
# "NOM DU RÉDACTEUR : Dupont Jean"
# "VISA : M. Martin"
# "DATE ENVOI : 2023-04-18"
```

**Étape 4 — Test Priorité P1A (LIBELLÉ dans tableau)**
```python
# P1A cherche "LIBELLÉ" dans un tableau structuré
# → "LIBELLÉ" absent dans ce document
# → P1A KO → passer à P1B
```

**Étape 5 — Test Priorité P1B (DESCRIPTION DE L'ÉCART)**
```python
# P1B cherche "DESCRIPTION DE L'ÉCART" avec regex OCR-tolérante
# → Match détecté à la ligne 3 (index 3 dans la liste)
# → idx_ancre = 3
print("ANCRE TROUVÉE :", lignes[3])
# → "DESCRIPTION DE L'ÉCART :"
```

**Étape 6 — Capture multiligne**
```python
# Capture les lignes suivantes, jusqu'à MAX_LIGNES = 6 ou STOP
bloc = []
for i in [4, 5, 6, 7]:
    ligne = lignes[i]
    if est_stop_global(ligne):  # "NOM DU RÉDACTEUR :" → STOP
        print(f"STOP GLOBAL détecté : '{ligne}'")
        break
    bloc.append(ligne)

# bloc = [
#   "Défaut de soudure sur bride de raccordement DN200.",
#   "La soudure présente une porosité non admissible selon",
#   "la spécification technique XY-001 version B."
# ]
# STOP détecté sur "NOM DU RÉDACTEUR :" → stop_hit = "NOM DU RÉDACTEUR :"
```

**Étape 7 — Nettoyage post-extraction**
```python
libelle_brut = " ".join(bloc)
# → "Défaut de soudure sur bride de raccordement DN200. La soudure présente une porosité non admissible selon la spécification technique XY-001 version B."

# POST_STRIP : supprimer les fragments résiduels → rien à supprimer ici
libelle = POST_STRIP.sub("", libelle_brut).strip()
```

**Étape 8 — Validation CRS**
```python
ok, raison = crs_ok(libelle)
# Longueur        : 146 ≥ 10 ✅
# Ratio lettres   : 0.79 ≥ 0.50 ✅
# Mot de ≥ 3 lettres : "soudure" ✅
# Ratio non-alnum : 0.12 ≤ 0.80 ✅
# → CRS : OK
```

**Étape 9 — Score de confiance**
```python
score = score_confiance("P1B", ratio_lettres=0.79, longueur=146, stop_detecte=True)
# base(P1B) = 0.92
# ajustement ratio = (0.79 - 0.5) × 0.1 = +0.029
# bonus STOP = +0.05
# → score = 0.999 → plafonné à 1.0
```

**Résultat final**
```python
resultat = {
    "Fichier":      "FAC-FICTIF-00001-A.pdf",
    "Priorité":     "P1B",
    "Libellé":      "Défaut de soudure sur bride de raccordement DN200. La soudure présente une porosité non admissible selon la spécification technique XY-001 version B.",
    "OK":           "OUI",
    "Ancre":        "DESCRIPTION DE L'ÉCART :",
    "Stop":         "NOM DU RÉDACTEUR :",
    "Source_OCR":   "FITZ",
    "Durée (s)":    0.08,
}
```

**Journal JSONL généré**
```json
{"fichier": "FAC-FICTIF-00001-A.pdf", "priorite": "P1B", "libelle": "Défaut de soudure sur bride de raccordement DN200...", "ok": true, "ancre": "DESCRIPTION DE L'ÉCART :", "stop": "NOM DU RÉDACTEUR :", "source_ocr": "FITZ", "score": 1.0, "duree_s": 0.08}
```

---

## 19. Résultats

> **Note :** les chiffres ci-dessous sont des simulations réalistes à partir d'une architecture de production réelle. Ils sont présentés à titre de portfolio et reflètent les ordres de grandeur typiques d'un projet de ce type.

### Résultats globaux (simulation)

| Indicateur | Valeur |
|------------|--------|
| Volume traité | 63 000 PDFs |
| Libellés extraits automatiquement | ~53 000 (84 %) |
| Cas en quarantaine | ~10 000 (16 %) |
| Temps de traitement total | ~4,5 heures (6 workers) |
| Réduction vs saisie manuelle | Plusieurs mois → quelques heures |
| Précision estimée sur échantillon validé | ~91 % |

### Répartition par priorité (simulation)

```
P1A (LIBELLÉ tableau)              : 28 000  (44 %)
P1B (DESCRIPTION DE L'ÉCART)      : 12 500  (20 %)
P2  (phrase standardisée)          :  4 200  ( 7 %)
P3 à P7                            :  5 600  ( 9 %)
P8 à P12                           :  2 700  ( 4 %)
RÈGLE ZÉRO                         : 10 000  (16 %)
```

### Répartition par source OCR (simulation)

```
Texte natif PyMuPDF (FITZ)  : 35 000 PDFs  (55 %)
Reconnaissance OCR Tesseract : 28 000 PDFs  (45 %)
```

---

## 20. Valeur métier

### Transformation opérationnelle

| Avant | Après |
|-------|-------|
| Saisie manuelle PDF par PDF | Extraction automatique en masse |
| Plusieurs mois de travail | Quelques heures de traitement |
| Risque d'erreur humaine élevé | Règles systématiques et reproductibles |
| Aucune traçabilité des décisions | Audit complet JSONL de chaque extraction |
| Données dispersées dans des PDFs | Base Excel consolidée prête pour Power BI |
| Cas douteux traités de façon aléatoire | Quarantaine structurée par type d'échec |

### Ce que ce projet démontre

**Pour un recruteur Data Analyst :**
- Capacité à concevoir et implémenter un traitement de données à grande échelle
- Maîtrise des outils Python de traitement de texte non structuré
- Sens de la qualité des données et de l'auditabilité

**Pour un recruteur Data Scientist :**
- Architecture en cascade hiérarchique comparable à un ensemble de classifieurs
- Gestion du bruit et de l'incertitude dans les données brutes
- Conception d'un CRS (validation sémantique) comparable à un post-traitement ML

**Pour un recruteur Data Engineer :**
- Pipeline modulaire, maintenable et scalable
- Gestion de la reprise, des erreurs, de la performance
- Architecture logicielle avec séparation des responsabilités (config / extracteurs / pipeline / GUI / export)

**Pour un manager métier :**
- Transformation d'un processus manuel chronophage en automatisation fiable
- Réduction drastique du risque d'erreur sur des données à fort enjeu opérationnel
- Outil livré avec interface graphique, guide d'utilisation et journalisation

---

## 21. Compétences démontrées

| Domaine | Compétences |
|---------|-------------|
| **OCR & NLP** | PyMuPDF, Tesseract OCR, regex OCR-tolérantes, reconstruction layout Y→X |
| **Data Engineering** | Pipeline industriel, multiprocessing, reprise sur panne, JSONL, export Excel |
| **Data Quality** | CRS, score de confiance, quarantaine structurée, métriques précision/rappel |
| **Python avancé** | Architecture modulaire, dataclasses, pathlib, multiprocessing, Tkinter |
| **Auditabilité** | Trace complète de chaque décision, logs structurés, colonnes métadonnées |
| **Industrialisation** | Traitement de 63 000 PDFs, optimisation DPI, ciblage de zones OCR |
| **Valeur métier** | Réduction de saisie manuelle, conformité documentaire, aide à la décision |

---

*Emmanuel TSAGUE — Data Scientist / Data Analyst*  
*GitHub : [TSAGUE25](https://github.com/TSAGUE25)*  
*Cas d'usage présenté sous forme générique et anonymisée pour portfolio professionnel*
