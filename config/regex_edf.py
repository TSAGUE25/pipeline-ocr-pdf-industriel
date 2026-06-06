# -*- coding: utf-8 -*-
"""
regex_edf.py  —  Regex EDF robustes centralisees
=================================================
Source : benchmark X23 + audit corpus reel (37 834 PDFs)
         + codes v29/v95 + patterns OCR observes

Principes :
  1. Tolerance OCR maximale sur chaque lettre (ex: I=1=l=|)
  2. Separateur _S entre lettres (artefacts OCR entre lettres)
  3. Ancres ET stops testes sur corpus reel
  4. Distincts : DOC_TYPE permet REGLE_ZERO precoce
"""
from __future__ import annotations
import re

# =============================================================================
# SEPARATEUR OCR (entre lettres d'un meme mot)
# =============================================================================
_S = r"[\s\._,'`:\-\|\/\(\)\[\]\{\}\*\+\~]{0,3}"

# =============================================================================
# ANCRE P1A — LIBELLE (toutes variantes OCR observees)
# Exemples reels : LIBELLE, L1BELLE, LI8ELLE, L|BELLE, LlBELLE,
#                  L I B E L L E, LI BELLE, LlBELLE
# =============================================================================
ANCHOR_P1A_RE = re.compile(
    r"""(?ix)
    \b
    L  [\s]{0,2}  [Ii1l|]  [\s]{0,2}  [Bb8]  [\s]{0,2}
    [EeEe3]  [\s]{0,2}  [Ll1i|]  [\s]{0,2}  [Ll1i|]?  [\s]{0,2}
    [EeEe3]?
    [\s\:\.\-\/]{0,3}
    """,
    re.VERBOSE | re.IGNORECASE,
)

ANCHOR_P1A_LAX_RE = re.compile(
    r"(?i)L\s*[I1il|]\s*[B8b]\s*[EeEe3]\s*[Ll1i|]",
)

# Guard : exclure "FORMAT LIBELLE" (faux positif connu)
ANCHOR_P1A_FORMAT_EXCL = re.compile(r"(?i)FORMAT")

# =============================================================================
# ANCRE P1B — DESCRIPTION DE L'ECART
# =============================================================================
ANCHOR_P1B_STD_RE = re.compile(
    r"""(?ix)
    D[EeEe3]S?C?R[Ii1l]PT[Ii1l][O0o]N
    \s{0,5}
    DE
    \s{0,5}
    L['`\u2019\s]?[EeEe3]C[Aa4]RT
    """,
    re.VERBOSE | re.IGNORECASE,
)

ANCHOR_P1B_LAX_RE = re.compile(
    r"""(?ix)
    D[EeEe3]{0,2}S?C{0,2}R[Ii1l]{0,2}P{0,2}T{0,2}[Ii1l]{0,2}[O0o]{0,2}N
    .{0,10}
    [EeEe3]C[Aa4]RT
    """,
    re.VERBOSE | re.IGNORECASE,
)

# =============================================================================
# ANCRE P1C — Cartouche technique (DATE / DEMANDEUR)
# ATTENTION : P1C ne doit s'activer que dans les FICHES NAVETTE
# Dans les Fiches d'adaptation → REGLE_ZERO
# =============================================================================
ANCHOR_P1C_RE = re.compile(
    r"""(?imx)
    ^[\s]*
    (?:
        [D0O][Aa4][Tt][Ee3]                              # DATE
        | [D0O][Ee3][Mm][Aa4][Nn][D0O][Ee3][Uu][Rr]     # DEMANDEUR
        | D[Ee3][Ii1][Mm][Aa4][Nn][D0O][Ee3][Uu]        # DEiIANDEUR OCR
        | D[Ee3][Mm][Aa4][Nn][D0O][Ee3][Uu]F             # DEMANDEUF OCR
    )
    [\s\:\-]{0,5}
    """,
    re.VERBOSE | re.IGNORECASE | re.MULTILINE,
)

# =============================================================================
# DETECTION DU TYPE DE DOCUMENT
# Ces patterns permettent le routage precoce vers REGLE_ZERO
# =============================================================================

# Fiche Navette EDF (P1A/P1B/P1C sont valides ici)
DOC_FICHE_NAVETTE_RE = re.compile(
    r"(?i)FICHE[\s\._]{0,3}NAVETTE",
)

# Fiche d'adaptation → REGLE_ZERO (pas d'ancre de nos priorites)
DOC_FICHE_ADAPTATION_RE = re.compile(
    r"(?i)Fiche\s+d[''`\u2019]?adaptation",
)

# Formulaire adaptation (contient DATE + DEMANDEUR + PARTIE OUVRAGE)
# detecte le layout du formulaire Fiche d'adaptation
DOC_FORMULAIRE_ADAPTATION_RE = re.compile(
    r"""(?imx)
    ^DATE\b.{0,5}$
    [\s\S]{0,100}
    ^DEMANDEUR\b
    [\s\S]{0,100}
    ^PARTIE\s+OUVRAGE\b
    """,
    re.VERBOSE | re.IGNORECASE | re.MULTILINE,
)

# REB-FCF (Fiche Constat — P1B)
DOC_REB_FCF_RE = re.compile(
    r"(?i)(?:REB[-\s]?FCF|FICHE[-\s]?CONSTAT|FCF[-\s](?:SITE|AUTO|BLOQUANTE|SOLD))",
)

# Documents hors perimetre
DOC_OUT_OF_SCOPE_RE = re.compile(
    r"(?i)(?:\bCO[-\s]?OQ\b|\bQAGEN\b|\bCEIDRE\b|\bVSOSR\b)",
)

# =============================================================================
# STOP EDF — base sur audit reel du corpus Excel (v1, v2, v6)
# Patterns reels observes :
#   "vensEDF", "versEDF"         → VERS EDF OCR
#   "oecnruaux", "oecnrunux"     → (N° DE CANAUX) OCR
#   "eruvorvERS"                  → ENVOI VERS OCR
#   "DRreo", "Dnreo"              → DATE D'ENVOI OCR
#   "COURRIEL"                    → COURRIEL direct
#   "cnruaux", "cnrunux"          → CANAUX OCR
# =============================================================================
STOP_EDF_RE = re.compile(
    r"""(?ix)\b(?:
        # REF ENVOI VERS EDF — formule complete et fragments
        R[EeEe3F](?:F|R)?\.?\s*ENVO[Ii1l]?\s*(?:VERS?|VEns|vENs)?\s*EDF
        | REF\s*ENVOI
        | vens\s*EDF | versEDF | vensEDF | VERS\s+EDF

        # DATE D'ENVOI — variantes OCR reelles
        | DATE\s*D[''`\u2019]?ENVOI
        | D[,\.]?\s*ENvoi
        | DRreo | Dnreo | DRrro | DRneo | DRr[oe]o | Dnteo | DRteo

        # CANAUX — variantes OCR reelles (corpus v1 confirme)
        | \bCANAUX\b | cnrunux | cnruaux | cnnnux | cANAUX
        | oecnruaux | oecnrunux | oecANAUX | oecnnux | oecanaux | oecnun

        # ENVOI VERS fragmente (OCR tres degrade)
        | eruvorvERS | eruvorvens | eruvor(?:vens)? | eNvorvERs
        | e[Nn][Uu]vo[Rr] | ERUVo[Rr] | ERUVOVENS | ENVUOR | ENOT | ENOV

        # COURRIEL — variantes
        | COURRIEL | C0URRIEL | CORRI[EeEe3]L | courri[eE]

        # RBCO (reference doc = STOP)
        | RBCO[A-Z0-9]* | RBC0

        # En-tetes tableau (jamais un libelle)
        | DATE\s*[-\u2013]\s*DEMANDEUR
        | PARTIE\s+OUVRAGE
        | TRON[cCcC][oO0]N
    )\b""",
    re.IGNORECASE | re.VERBOSE,
)

# STOP structurels (sections du formulaire navette)
STOP_SECTION_RE = re.compile(
    r"""(?ix)(?:
        PROPOSITION\s+DE\s+(?:MODIFICATION|TRAITEMENT|VALIDATION|ADAPTATION)
        | ANALYSE\s+DES\s+CAUSES
        | DOCUMENT\s+DE\s+R[EeEe3]F[EeEe3]RENCE
        | AVIS\s+ET\s+D[EeEe3]CISION
        | D[EeEe3]CISION\s+FINALE
        | PLANS?\s*/?\s*INDICES
        | PI[EeEe3]CES?\s+JOINTES?
        | GMEC\s*EPR
        | CARACT[EeEe3]RISATION\s+(?:INITIALE|D[EeEe3]TAILL)
        | VOLET\s+[12I]\s*:
        | TRAITEMENT\s+ET\s+CARACT
    )""",
    re.IGNORECASE | re.VERBOSE,
)

# STOP ligne entiere (priorite absolue)
STOP_LINE_RE = re.compile(
    r"""(?imx)^\s*(?:
        REF\.?\s*ENVOI.*?EDF
        | VERS\s+EDF | vensEDF | versEDF
        | COURRIEL | C0URRIEL
        | PROPOSITION\s+DE\s+(?:MODIFICATION|TRAITEMENT)
        | ANALYSE\s+DES\s+CAUSES
        | DATE\s*[-\u2013]\s*DEMANDEUR
        | PLANS?\s*/?\s*INDICES?\s*/?\s*LIB
        | CARACT[EeEe3]RISATION\s+INITIALE
        | VOLET\s+[12I]\s*:
    )\s*$""",
    re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)

# =============================================================================
# BORNES DE FIN — P1B
# =============================================================================
P1B_END_RE = re.compile(
    r"""(?ix)\b(?:
        PLANS?\s*/?\s*INDICES?\s*/?\s*LIB
        | PI[EeEe3]CES?\s+JOINTES?
        | PROPOSITION\s+DE\s+(?:MODIFICATION|TRAITEMENT|VALIDATION|ADAPTATION)
        | AVIS\s+ET\s+D[EeEe3]CISION
        | D[EeEe3]CISION\s+FINALE
        | ANALYSE\s+DES\s+CAUSES
        | ACTIONS?\s+(?:ENGAG|CORR|CURATI)
        | OBJET\s+DE\s+L[''`\u2019]?(?:ECART|ADAPTATION)
    )\b""",
    re.IGNORECASE | re.VERBOSE,
)

# =============================================================================
# VALIDATION CRS
# =============================================================================
CRS_MIN_LEN     = 8
CRS_MIN_LETTERS = 4
CRS_MIN_RATIO   = 0.40

def crs_ok(text: str) -> bool:
    """Valide qu'un texte est un libelle credible."""
    if not text or len(text.strip()) < CRS_MIN_LEN:
        return False
    t       = text.strip()
    letters = sum(1 for c in t if c.isalpha())
    if letters < CRS_MIN_LETTERS:
        return False
    if letters / max(1, len(t)) < CRS_MIN_RATIO:
        return False
    # Pas une date seule
    if re.fullmatch(r"\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4}", t):
        return False
    # Pas une reference seule (code alphanum court)
    if re.fullmatch(r"[A-Z0-9\-_\/\.]{1,30}", t) and letters < 5:
        return False
    # Pas une ancre STOP residuelle
    if STOP_EDF_RE.search(t):
        return False
    return True

# Whitelist P1B court (FCF SITE, FCF AUTO SOLDEE...)
CRS_P1B_WHITELIST_RE = re.compile(
    r"(?i)^FCF\s+(?:SITE|AUTO|BLOQUANTE|SOLD[EeEe3]E|VIDE)\b"
)

# =============================================================================
# NETTOYAGE OCR
# =============================================================================
_TYPO_DBL  = re.compile(r'[\u201c\u201d\u201e\u201f\u00ab\u00bb\u2039\u203a]')
_TYPO_SGL  = re.compile(r'[\u2018\u2019\u201a\u201b]')
_GARBAGE   = re.compile(r'[\$#\*=~]{3,}|\.{4,}|_{3,}')
_ISO_SYM   = re.compile(r'(?<!\S)[©®™$#^`~\[\]{}](?!\S)')
_INVIS     = re.compile(r'[\u200b-\u200f\u202a-\u202e\u2060\ufeff\xa0]')


def clean_ocr(text: str) -> str:
    """Nettoyage OCR : guillemets typo + artefacts + symboles + invisibles."""
    if not text:
        return ""
    text = _INVIS.sub(" ", text)
    text = _TYPO_DBL.sub('"', text)
    text = _TYPO_SGL.sub("'", text)
    text = _GARBAGE.sub(" ", text)
    text = _ISO_SYM.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()


def cut_at_stop(text: str) -> str:
    """Coupe le texte au premier STOP EDF ou structurel detecte."""
    if not text:
        return ""
    best = len(text)
    for rx in (STOP_EDF_RE, STOP_SECTION_RE):
        m = rx.search(text)
        if m and m.start() < best:
            best = m.start()
    return re.sub(r"[\s,;:\-\|/\.]+$", "", text[:best]).strip()


def two_sentences(text: str, max_len: int = 300) -> str:
    """
    Garde au plus 2 phrases utiles.
    Evite de couper sur decimales (3.5m) ou abreviations courantes.
    """
    text = re.sub(r"\s+", " ", text).strip()
    # Split robuste sur point terminal (pas decimales, pas abreviations 1 lettre)
    parts = re.split(r"(?<![A-Z\d])\.(?=\s+[A-ZEEEEEEEEE\u00c0-\u00ff])", text)
    if len(parts) <= 2:
        result = text
    else:
        p0 = parts[0].strip()
        p1 = parts[1].strip()
        result = (p0 + ". " + p1 + ".") if p1 else p0 + "."
    return result[:max_len].strip()


def strip_anchor_prefix(text: str) -> str:
    """Retire l'ancre LIBELLE residuelle en debut de texte."""
    # Retire LIBELLE: / LI BELLE : / etc.
    text = re.sub(
        r"(?i)^[\s]*L\s*[Ii1l|]\s*[Bb8]\s*[EeEe3]\s*[Ll1i|]\s*[Ll1i|]?\s*[EeEe3]?\s*[:\.\-\/]?\s*",
        "", text,
    ).strip()
    # Retire prefixe reference doc (FA3FEC..., YR2401...)
    text = re.sub(
        r"^[A-Z0-9]{2,15}[-_][A-Z0-9]{2,15}(?:[-_][A-Z0-9]{0,10})?\s*[:\-|_]\s*",
        "", text,
    ).strip()
    # Retire bruit debut
    return re.sub(r"^[\s\-\|:\;\,\._/!]+", "", text).strip()
