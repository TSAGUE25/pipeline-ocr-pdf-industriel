# -*- coding: utf-8 -*-
"""
P1_CONFIG.PY — Configuration extracteur P1 (LIBELLE)
Version: V7 — 2026-04-08
Support P1A (LIBELLE standard), P1B (DESCRIPTION DE L'ÉCART), P1C (Cartouche)
"""

import re

# =============================================================================
# CONSTANTES CRS — Validation minimale du libellé
# =============================================================================

CRS_MIN_LENGTH = 10
CRS_MIN_LETTERS = 6
CRS_MIN_LETTER_RATIO = 0.45
# Whitelist P1B : libellés courts mais légitimes (FCF SITE, FCF AUTO SOLDÉE…)
CRS_P1B_WHITELIST_RE = re.compile(
    r'(?i)^FCF\s+(SITE|AUTO|BLOQUANTE|SOLDEE|SOLD[EÉ]E)\b'
)

# =============================================================================
# NETTOYAGE GLOBAL — Ligatures, espaces, parasites
# =============================================================================

CLEANUP_LIGATURES = [
    ("\ufb01", "fi"),   # ﬁ
    ("\ufb02", "fl"),   # ﬂ
    ("\u0153", "oe"),  # œ
    ("\u0152", "OE"),  # Œ
    ("\u00e6", "ae"),  # æ
    ("\u00c6", "AE"),  # Æ
    ("\u2019", "'"),   # '
    ("\u2018", "'"),   # '
    ("\u201c", '"'),   # "
    ("\u201d", '"'),   # "
    ("\u2013", "-"),   # –
    ("\u2014", "-"),   # —
    ("\u00ad", ""),    # Soft hyphen
]

CLEANUP_UNICODE_INVISIBLE_RE = re.compile(
    r"[\u00a0\u200b\u200c\u200d\u2060\ufeff\u00ad]"
)

CLEANUP_SPACES_RE = re.compile(r"[ \t]+")

CLEANUP_STRAY_SYMBOLS_RE = re.compile(
    r"(?<!\S)[|\\]{1,3}(?!\S)"
)

CLEANUP_DOUBLE_PUNCT_RE = re.compile(r"([.!?]){2,}")

# =============================================================================
# STOPS INLINE — Email, URL, Téléphone, Date administrative
# =============================================================================

STOP_INLINE_EMAIL_RE = re.compile(
    r"\b[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}\b",
    re.IGNORECASE,
)

STOP_INLINE_URL_RE = re.compile(
    r"\b(?:https?://|www\.)\S+\b",
    re.IGNORECASE,
)

STOP_INLINE_TEL_RE = re.compile(
    r"\b(?:(?:t[eé]l|fax|portable|mobile)[\s:.\-]*|\+)\d[\d\s.\-]{6,}\b",
    re.IGNORECASE,
)

STOP_INLINE_DATE_RE = re.compile(
    r"\b(?:\d{1,2}[/.]\d{1,2}[/.]\d{2,4}|\d{4}-\d{1,2}-\d{1,2})\b",
)

# =============================================================================
# P1A — LIBELLÉ STANDARD (Fiches Navette EDF)
# =============================================================================

# Ancre STD : LIBELLE / LI BELLE / L1BELLE / LIBELLÉ
ANCHOR_LIBELLE_STD_RE = re.compile(
    r"""(?ix)
    \b
    L[I1iIlÏ|]\s*[B8]\s*[EÉ3eé]\s*L\s*L?\s*[EÉ3eé]
    \b
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Ancre LAX : variantes OCR plus dégradées (espace, confusion 0/O, etc.)
ANCHOR_LIBELLE_LAX_RE = re.compile(
    r"""(?ix)
    L\s*[I1il|]\s*[B8]\s*[EÉe3]\s*L\s*L?\s*[EÉe3]
    """,
    re.IGNORECASE | re.VERBOSE,
)

# STOP EDF absolu CAS A — rubriques administratives de la fiche navette
STOP_EDF_ABSOLU_RE = re.compile(
    r"""(?ix)
    \b(?:
        R[EÉe]f?\.?\s*envoi
        |REF[\.\ s]+ENVOI
        |VERS\s+EDF|vensEDF|versEDF
        |COURRIEL
        |N[°o]\s*DE\s*CANAUX
        |GMEC\s*EPR
        |CARACT[EÉe]RISATION
        |1\.\s*Caract
        |GMEC
        |CANAUX
    )\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

# STOP section CAS A — rubriques de section qui terminent le libellé
STOP_CAS_A_SECTION_RE = re.compile(
    r"""(?ix)
    ^\s*(?:
        B[AÂa]TIMENT
        |SYS\s*T[EÈe][MN]E
        |MAT[EÉe]RIEL
        |DATE\s+D['\u2019]?OUVERTURE
        |METRE\s+DE
        |IMPACT\s+SUR
        |CONSULTATION
        |DATE\s+DE\s+LA\s+DEMANDE
        |VOLET\s*[12]
        |IDENTIFICATION\s+DE\s+LA\s+DEMANDE
        |DESTINATAIRES
        |COPIES
        |Page\s*\d
    )\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

# =============================================================================
# P1B — DESCRIPTION DE L'ÉCART (REB-FCF / Fiche Constat)
# =============================================================================

# Ancre STD : DESCRIPTION DE L'ÉCART (orthographe correcte + OCR courants)
ANCHOR_DESCR_ECART_STD_RE = re.compile(
    r"""(?ix)
    DESCRIPTION\s+DE\s+L['\u2019\s]?[EÉe3]CART
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Ancre LAX : variantes OCR plus dégradées
ANCHOR_DESCR_ECART_LAX_RE = re.compile(
    r"""(?ix)
    D[EÉe3][SC5]\s*C?\s*R\s*[I1il]\s*P\s*T\s*[I1il]\s*[O0oq]\s*N
    \s*
    D[EÉe3]\s*L['\u2019\s]?\s*[EÉe3]?\s*C\s*A\s*R\s*T
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Bornes de fin hiérarchisées (CDC §9.5) — P1B
CAS_B_FIN_1_RE = re.compile(
    r"""(?ix)
    \b(?:
        PLANS?\s*/?\s*INDICES
        |PI[EÈe]CES?\s+JOINTES?
        |LIB[EÉe]LL[EÉe]S?\s+DES\s+PI[EÈe]CES
    )\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

CAS_B_FIN_2_RE = re.compile(
    r"""(?ix)
    \b(?:
        PROPOSITION\s+DE\s+MODIFICATION
        |PROPOSITION\s+DE\s+TRAITEMENT
        |PROPOSITION\s+D['\u2019]?ADAPTATION
    )\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

CAS_B_FIN_3_RE = re.compile(
    r"""(?ix)
    \b(?:
        AVIS\s+ET\s+D[EÉe]CISION
        |D[EÉe]CISION\s+FINALE
        |VALIDATION
    )\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Refs annulées (FCF AUTO SOLDEE, FCF BLOQUANTE, etc.)
REFS_ANNULEES_RE = re.compile(
    r"\bFCF\s+(?:AUTO\s+SOLD[EÉe]E|BLOQUANTE|SITE)\b",
    re.IGNORECASE,
)

# =============================================================================
# P1C — CARTOUCHE TECHNIQUE (CO-OQ, QAGEN, CO-NT)
# =============================================================================

# Ancre STD : identificateurs cartouche EDF
ANCHOR_CARTOUCHE_STD_RE = re.compile(
    r"""(?ix)
    \b(?:
        NUC\s*/\s*REP
        |EPR\s*Flamanville
        |CO[-\s]OQ
        |QAGEN
        |CO[-\s]NT
        |NUC[-/]REP
    )\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Ancre LAX cartouche
ANCHOR_CARTOUCHE_LAX_RE = re.compile(
    r"""(?ix)
    \b(?:
        N[UO][CG]\s*/?\s*R[EÉe][Pp]
        |[EÉe][Pp][Rr]\s*[Ff]laman
        |[Ff][Aa]3\s*[-/]?\s*[FfCcNn][NnCcAaOo][CcAa]
    )\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

# STOP cartouche : TYPE DE DOCUMENT
STOP_CARTOUCHE_RE = re.compile(
    r"""(?ix)
    \b(?:
        TYPE\s+DE\s+DOCUMENT
        |DOMAINE\s+TECHNIQUE
        |CLASSIFICATION
        |STADE
        |REVISION
        |[EÉe]METTEUR
        |AFFAIRE
        |INDICE
    )\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Format parasite A0-A4 (formats papier OCR)
FORMAT_PARASITE_RE = re.compile(
    r"""(?ix)
    ^(?:A[0-4]|[Ff]ormat\s+A[0-4])\s*$
    """,
    re.VERBOSE,
)

# Bruit pur (lignes sans contenu)
PURE_NOISE_RE = re.compile(
    r"""(?x)
    ^(?:
        [.\-_=+~#*]{2,}
        |l{3,}
        |0{3,}
        |[/\\|]{2,}
        |\s*
    )$
    """,
    re.VERBOSE,
)

# Lignes de mire OCR (ABERPFTHL…)
OCR_CALIBRATION_RE = re.compile(
    r"""(?ix)
    \b(?:
        ABERPFTHL[iI]
        |zsaeo[ck]muv
        |[Aa][Bb][Ee][Rr][Pp][Ff][Tt][Hh][Ll]
        |mire\s*ocr
    )\b
    """,
    re.VERBOSE,
)

# En-tête FORMAT LIBELLÉ (ligne N+1 après ancre cartouche)
HEADER_FORMAT_LIBELLE_RE = re.compile(
    r"""(?ix)
    \b(?:
        FORMAT\s+LIB[EÉe]LL[EÉe]
        |LIB[EÉe]LL[EÉe]\s*:
        |FORMAT\s+:
    )\b
    """,
    re.VERBOSE,
)

# =============================================================================
# BACKWARD COMPAT — Anciens noms utilisés par p1_extractor.py (V6)
# =============================================================================

ANCHOR_LIBELLE_PATTERNS = [
    r"L[I1]B[EÉ]LL?[EÉ]",
    r"LI\s*BELLE",
    r"L[I1]\s*B[EÉ]LL[EÉ]",
    r"LIBELLÉ",
]

ANCHOR_DESCR_ECART_PATTERNS = [
    r"DESCRIPTION\s+DE\s+L['\']?[EÉ]CART",
    r"DESCR[I1]PT[I1]ON\s+DE\s+L['\']?[EÉ]CART",
    r"DESCRIPTION\s+DE\s+L\s*['\']?\s*[EÉ]CART",
]

ANCHOR_TITRE_PATTERNS = [
    r"TITRE\s*:",
    r"OBJET\s*:",
    r"T[I1]TRE",
]

REGEX_LIBELLE_STD = re.compile(
    r"(" + "|".join(ANCHOR_LIBELLE_PATTERNS) + r")\s*[:\-]?\s*",
    re.IGNORECASE,
)

REGEX_DESCR_ECART = re.compile(
    r"(" + "|".join(ANCHOR_DESCR_ECART_PATTERNS) + r")\s*[:\-]?\s*",
    re.IGNORECASE,
)

REGEX_TITRE = re.compile(
    r"(" + "|".join(ANCHOR_TITRE_PATTERNS) + r")\s*[:\-]?\s*",
    re.IGNORECASE,
)

STOP_WORDS_NAVETTE = [
    r"R[EÉ]F[\.\s]*\s*ENV[O0][I1]",
    r"DATE\s+D['\\']?ENV[O0][I1]",
    r"N[°o]\s*DE\s*CANAUX",
    r"GMEC\s*EPR",
    r"CARACT[EÉ]RISATION",
    r"1\.\s*Caract",
    r"B[AÂ]TIMENT",
    r"SYST[EÈ]ME",
]

STOP_WORDS_REB = [
    r"PLANS\s*/?\\s*INDICES",
    r"PI[EÈ]CE\s*JOINTE",
]

ALL_STOP_WORDS = STOP_WORDS_NAVETTE + STOP_WORDS_REB

STOP_REGEX = re.compile(
    r"(" + "|".join(ALL_STOP_WORDS) + r")",
    re.IGNORECASE,
)

CLEANUP_PATTERNS = [
    (r"\s+", " "),
    (r"^\s+|\s+$", ""),
    (r"\|+", ""),
    (r"[\r\n]+", " "),
    (r"\s*[—–-]\s*$", ""),
    (r"\s+\.", "."),
    (r"\.{2,}", "."),
]


def clean_libelle(text: str) -> str:
    if not text:
        return ""
    result = text
    for pattern, replacement in CLEANUP_PATTERNS:
        result = re.sub(pattern, replacement, result)
    return result.strip()


MIN_LIBELLE_LENGTH = 10

INVALID_MARKERS = [
    r"^[A-Z]{1,3}$",
    r"^\d+$",
    r"^[\W\s]+$",
    r"Ek\s*pe",
    r"^[.\-_\s]+$",
]

INVALID_REGEX = re.compile("|".join(INVALID_MARKERS), re.IGNORECASE)


def is_valid_libelle(text: str) -> bool:
    if not text:
        return False
    if len(text) < MIN_LIBELLE_LENGTH:
        return False
    if INVALID_REGEX.search(text):
        return False
    words = text.split()
    if len(words) < 2:
        return False
    return True


P1_CASES = {
    "CAS_A": {
        "name": "LIBELLE_STD",
        "description": "Champ LIBELLE standard (fiches navette, FAC, etc.)",
        "anchor_regex": REGEX_LIBELLE_STD,
        "stop_words": STOP_WORDS_NAVETTE,
        "priority": 1,
    },
    "CAS_B": {
        "name": "DESCR_ECART_STD",
        "description": "Champ DESCRIPTION DE L'ÉCART (REB-FCF)",
        "anchor_regex": REGEX_DESCR_ECART,
        "stop_words": STOP_WORDS_REB,
        "priority": 2,
    },
    "CAS_C": {
        "name": "TITRE_TECHNIQUE",
        "description": "Champ TITRE ou OBJET",
        "anchor_regex": REGEX_TITRE,
        "stop_words": ALL_STOP_WORDS,
        "priority": 3,
    },
}

def compile_anchors():
    all_patterns = (
        ANCHOR_LIBELLE_PATTERNS +
        ANCHOR_DESCR_ECART_PATTERNS +
        ANCHOR_TITRE_PATTERNS
    )
    combined = "|".join(f"({p})" for p in all_patterns)
    return re.compile(combined, re.IGNORECASE)

ANCHOR_REGEX = compile_anchors()

# =============================================================================
# EXPORTS
# =============================================================================

__all__ = [
    # V7 — P1A
    "ANCHOR_LIBELLE_STD_RE",
    "ANCHOR_LIBELLE_LAX_RE",
    "STOP_EDF_ABSOLU_RE",
    "STOP_INLINE_EMAIL_RE",
    "STOP_INLINE_URL_RE",
    "STOP_INLINE_TEL_RE",
    "STOP_INLINE_DATE_RE",
    "STOP_CAS_A_SECTION_RE",
    # V7 — P1B
    "ANCHOR_DESCR_ECART_STD_RE",
    "ANCHOR_DESCR_ECART_LAX_RE",
    "CAS_B_FIN_1_RE",
    "CAS_B_FIN_2_RE",
    "CAS_B_FIN_3_RE",
    "REFS_ANNULEES_RE",
    # V7 — P1C
    "ANCHOR_CARTOUCHE_STD_RE",
    "ANCHOR_CARTOUCHE_LAX_RE",
    "STOP_CARTOUCHE_RE",
    "FORMAT_PARASITE_RE",
    "PURE_NOISE_RE",
    "OCR_CALIBRATION_RE",
    "HEADER_FORMAT_LIBELLE_RE",
    # CRS
    "CRS_MIN_LENGTH",
    "CRS_MIN_LETTERS",
    "CRS_MIN_LETTER_RATIO",
    # CLEANUP
    "CLEANUP_LIGATURES",
    "CLEANUP_UNICODE_INVISIBLE_RE",
    "CLEANUP_SPACES_RE",
    "CLEANUP_STRAY_SYMBOLS_RE",
    "CLEANUP_DOUBLE_PUNCT_RE",
    # V6 backward compat
    "ANCHOR_REGEX",
    "REGEX_LIBELLE_STD",
    "REGEX_DESCR_ECART",
    "REGEX_TITRE",
    "STOP_REGEX",
    "ALL_STOP_WORDS",
    "clean_libelle",
    "is_valid_libelle",
    "P1_CASES",
    "MIN_LIBELLE_LENGTH",
]
