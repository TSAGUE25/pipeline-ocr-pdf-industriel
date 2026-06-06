# -*- coding: utf-8 -*-
"""
p7_extractor.py
===============
Extracteur P7 : DESCRIPTION DE LA NON-CONFORMITÉ
- même ligne si présente
- sinon 1 à 3 lignes suivantes
- première phrase utile
"""

from __future__ import annotations

import os
import re
import unicodedata
from typing import Dict, List, Optional, Tuple

from extractors.base_extractor import BaseExtractor, ExtractResult


P7_PRIORITY = "P7"
P7_METHOD = "P7_CDC_LIGNES"
P7_MAX_LINES_AFTER = 3
P7_SCAN_LIMIT_AFTER = 12
P7_MIN_USEFUL_LEN = 10
P7_MIN_LETTERS = 8
P7_MIN_LETTER_RATIO = 0.50
P7_MIN_SENTENCE_CUT_POS = 15

_TRANS_OCR = str.maketrans({"0":"o","1":"l","|":"l","!":"l","5":"s","3":"e","4":"a","7":"t","$":"s","§":"s"})

def strip_accents(text):
    text = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in text if unicodedata.category(ch) != "Mn")

def normalize_ocr(text):
    if not text: return ""
    text = text.replace("\u00A0"," ").replace("\r","\n")
    text = strip_accents(text)
    text = text.lower().translate(_TRANS_OCR)
    text = re.sub(r"[^a-z0-9]+"," ",text)
    return re.sub(r"\s+"," ",text).strip()

def normalize_basic(text):
    if not text: return ""
    text = text.replace("\u00A0"," ")
    text = "".join(ch for ch in text if ch.isprintable() or ch=="\n")
    text = unicodedata.normalize("NFKC",text)
    text = re.sub(r"[ \t]+"," ",text)
    text = re.sub(r"\s*\n\s*","\n",text)
    return text.strip()

OCR_SEP = r"[\s\._,'':\-\|\/\(\)\[\]\{\}\*\+\~]{0,3}"

RE_P7_HEADER_STRICT = re.compile(
    rf"""(?ix)^\s*
    D{OCR_SEP}[EÉ3]{OCR_SEP}S{OCR_SEP}C{OCR_SEP}R{OCR_SEP}[I1L!\|]{OCR_SEP}P{OCR_SEP}[T7]{OCR_SEP}[I1L!\|]{OCR_SEP}[O0Q]{OCR_SEP}N
    {OCR_SEP}D{OCR_SEP}[EÉ3]{OCR_SEP}L{OCR_SEP}A{OCR_SEP}N{OCR_SEP}[O0Q]{OCR_SEP}N
    {OCR_SEP}C{OCR_SEP}[O0Q]{OCR_SEP}N{OCR_SEP}F{OCR_SEP}[O0Q]{OCR_SEP}R{OCR_SEP}M{OCR_SEP}[I1L!\|]{OCR_SEP}[T7]{OCR_SEP}[EÉ3]\b""",
    re.IGNORECASE|re.VERBOSE)

RE_P7_HEADER_TOL = re.compile(r"(?ix)^\s*DESCR.*?NON.*?CONFORM",re.IGNORECASE|re.VERBOSE)

RE_P7_NOISE = re.compile(
    rf"""(?ix)^\s*(DOCUMENTS?.*CONCERN|PLAN{OCR_SEP}N|VOIR{OCR_SEP}ANNEXE|PAQ|PROCEDURE|PAGE\b)""",
    re.IGNORECASE|re.VERBOSE)

RE_P7_STOP = re.compile(
    rf"""(?ix)^\s*(EXECUTION|S{OCR_SEP}/?{OCR_SEP}TRAITANTS?|ENCADREMENT|MAITRISE{OCR_SEP}D[''` ]?{OCR_SEP}OEUVRE|DATE|SIGNATURES?)\b""",
    re.IGNORECASE|re.VERBOSE)

RE_P7_STOP_ADMIN = re.compile(r"(?ix)\b(REF|ENVOI|VERS|EDF|CANAUX|CANAL)\b",re.IGNORECASE|re.VERBOSE)

RE_EMAIL = re.compile(r"(?i)\b[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}\b")
RE_URL = re.compile(r"(?i)\b(?:https?:\/\/|www\.)\S+\b")
RE_PHONE = re.compile(r"""(?x)\b(?:t[eé]l|fax|portable|mobile)?[\s:.\-]*(?:\+?\d[\d\s.\-]{6,})\b""")
RE_DATE_ADMIN = re.compile(r"""(?ix)\bDATE\b[\s:.\-]*(?:\d{1,2}[\/\-.]\d{1,2}[\/\-.]\d{2,4}|\d{4}[\/\-.]\d{1,2}[\/\-.]\d{1,2})""")
RE_DATE_ALONE = re.compile(r"""(?ix)^\s*(?:\d{1,2}[\/\-.]\d{1,2}[\/\-.]\d{2,4}|\d{4}[\/\-.]\d{1,2}[\/\-.]\d{1,2})\s*$""")
RE_PURE_NOISE = re.compile(r"(?i)^(?:l{3,}|0{3,}|#+|[-–—_ ]{3,}|[/\\|]+)$")

def split_clean_lines(page_text):
    text = normalize_basic(page_text)
    if not text: return []
    lines = [ln.rstrip() for ln in text.splitlines()]
    return [ln for ln in lines if ln.strip()]

def useful_len(text):
    if not text: return 0
    return len(re.sub(r"[^A-Za-z0-9À-ÖØ-öø-ÿ]+","",text))

def is_noise_line(line):
    if not line: return True
    if RE_PURE_NOISE.search(line.strip()): return True
    stripped = re.sub(r"[\W_]+","",line,flags=re.UNICODE)
    return len(stripped) < 1

def clean_final(text):
    if not text: return ""
    text = text.replace("\u00ad","")
    text = re.sub(r"[\x00-\x1f]+"," ",text)
    return re.sub(r"\s+"," ",text).strip(" -;:|/\\")

def strip_header_same_line(line):
    if not line: return ""
    parts = re.split(r"[:;]",line,maxsplit=1)
    if len(parts)==2: return parts[1].strip()
    m = RE_P7_HEADER_STRICT.search(line)
    if m:
        rest = line[m.end():].strip()
        return re.sub(r"^[\s\-\|\/\)\]\}]+","",rest).strip()
    return ""

def find_p7_header(lines):
    for i,line in enumerate(lines):
        if RE_P7_HEADER_STRICT.search(line): return i,"STRICT_HEADER"
    for i,line in enumerate(lines):
        if RE_P7_HEADER_TOL.search(line):
            if len(line.strip())<=140 and i+1<len(lines): return i,"TOL_HEADER"
    return None,"NO_HEADER"

def is_stop_line(line):
    if not line: return False
    if RE_P7_STOP.search(line): return True
    if RE_P7_STOP_ADMIN.search(line): return True
    return False

def has_inline_stop(text):
    if not text: return False
    return any([bool(RE_EMAIL.search(text)),bool(RE_URL.search(text)),bool(RE_PHONE.search(text)),bool(RE_DATE_ADMIN.search(text))])

def cut_before_inline_stop(text):
    if not text: return ""
    matches = []
    for rx in (RE_EMAIL,RE_URL,RE_PHONE,RE_DATE_ADMIN):
        m = rx.search(text)
        if m: matches.append(m.start())
    if not matches: return text
    return text[:min(matches)].rstrip()

def first_sentence(text,max_len=400):
    text = normalize_basic(text)
    if not text: return ""
    flat = " ".join([ln.strip() for ln in text.splitlines() if ln.strip()]).strip()
    for m in re.finditer(r"[.!?]",flat):
        pos = m.start()
        if pos < P7_MIN_SENTENCE_CUT_POS: continue
        prev_char = flat[pos-1] if pos>0 else ""
        next_char = flat[pos+1] if pos+1<len(flat) else ""
        if prev_char.isdigit() and next_char.isdigit(): continue
        return flat[:pos+1].strip()[:max_len]
    return flat[:max_len].strip()

def collect_after_header(lines,start_idx):
    collected = []
    mode = "NO_CONTENT"
    end = min(len(lines),start_idx+1+P7_SCAN_LIMIT_AFTER)
    for j in range(start_idx+1,end):
        line = (lines[j] or "").strip()
        if not line: continue
        if is_stop_line(line): mode="STOP_LINE"; break
        if RE_P7_NOISE.search(line): continue
        if is_noise_line(line): continue
        collected.append(line)
        if len(collected)>=P7_MAX_LINES_AFTER: mode="MAX_LINES"; break
    if collected and mode=="NO_CONTENT": mode="LINES_COLLECTED"
    return "\n".join(collected),mode,collected

def validate_crs(text):
    if not text: return False,"EMPTY"
    cleaned = clean_final(text)
    if useful_len(cleaned)<P7_MIN_USEFUL_LEN: return False,"TOO_SHORT"
    letters = len(re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ]",cleaned))
    if letters<P7_MIN_LETTERS: return False,"NOT_ENOUGH_LETTERS"
    symbols = len(re.findall(r"[^A-Za-zÀ-ÖØ-öø-ÿ0-9\s]",cleaned))
    ratio = letters/max(1,letters+symbols)
    if ratio<P7_MIN_LETTER_RATIO: return False,"LETTER_RATIO_LOW"
    if RE_DATE_ALONE.match(cleaned): return False,"DATE_ONLY"
    if has_inline_stop(cleaned): return False,"INLINE_STOP_RESIDUAL"
    if RE_P7_STOP_ADMIN.search(cleaned): return False,"ADMIN_STOP_RESIDUAL"
    return True,"CRS_OK"

def detect_p7(page_text,document_id=""):
    result={"document_id":document_id,"priority":P7_PRIORITY,"found":False,"libelle":"","status":"ABSENT","reason":"P7_NOT_FOUND","debug":{}}
    if not page_text or not page_text.strip():
        result["status"]="OCR_INEXPLOITABLE"; result["reason"]="EMPTY_TEXT"; return result
    lines = split_clean_lines(page_text)
    if not lines:
        result["status"]="OCR_INEXPLOITABLE"; result["reason"]="NO_LINES"; return result
    header_idx,header_mode = find_p7_header(lines)
    if header_idx is None:
        result["reason"]="NO_HEADER"; result["debug"]={"header_mode":header_mode}; return result
    header_line = lines[header_idx]
    same_line_rest = strip_header_same_line(header_line)
    if same_line_rest:
        same_line_rest = cut_before_inline_stop(same_line_rest)
        candidate = clean_final(first_sentence(same_line_rest))
        valid,crs_reason = validate_crs(candidate)
        if valid:
            result.update({"found":True,"libelle":candidate,"status":"OK","reason":"HEADER_SAME_LINE"})
            return result
    block_text,collect_mode,kept_lines = collect_after_header(lines,header_idx)
    if not block_text.strip():
        result["reason"]="EMPTY_BLOCK"; return result
    block_text = cut_before_inline_stop(block_text)
    candidate = clean_final(first_sentence(block_text))
    valid,crs_reason = validate_crs(candidate)
    if valid:
        result.update({"found":True,"libelle":candidate,"status":"OK","reason":"HEADER_FOUND"})
        return result
    result["reason"]="CRS_INVALID"; return result


class P7Extractor(BaseExtractor):
    name = "P7"

    def extract(self,*,lines,full_text,pdf_path,logger=None) -> ExtractResult:
        file_name = os.path.basename(pdf_path)
        source_text = "\n".join(lines) if lines else full_text
        result = detect_p7(source_text,document_id=file_name)
        return ExtractResult(
            pdf_path=pdf_path, file_name=file_name, priority="P7",
            label=result.get("libelle",""), ok=result.get("status")=="OK",
            reason=result.get("reason"),
            anchor_hit=result.get("debug",{}).get("header_mode"),
            stop_hit=result.get("debug",{}).get("collect_mode"),
            debug=result.get("debug"),
        )
