# -*- coding: utf-8 -*-
import sys, io, openpyxl, re
import fitz as _fitz

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

import argparse as _argparse
_ap = _argparse.ArgumentParser(description="Inspecte les cas END_NOT_FOUND dans l'Excel P1B.")
_ap.add_argument("xlsx", help="Chemin vers cas_P1b.xlsx")
_ap.add_argument("pdf_base", help="Dossier racine des PDFs source")
_args, _ = _ap.parse_known_args()

wb = openpyxl.load_workbook(_args.xlsx)
ws = wb.active

BASE = _args.pdf_base

RE_START = re.compile(
    r"D[EE3]S?C?R[I1L]PT[I1L][O0]N\s{0,8}DE\s{0,8}L.{0,3}[EE3]C[A4]RT",
    re.IGNORECASE
)

end_nf = []
for row in ws.iter_rows(min_row=2, values_only=True):
    if row[4] is False and row[11] == 'END_NOT_FOUND' and len(end_nf) < 10:
        end_nf.append(row)

print('=== Texte apres ancre START dans cas END_NOT_FOUND ===\n')
for row in end_nf:
    fname, annee = row[1], str(row[3])
    path = fr'{BASE}\{annee}\{fname}'
    try:
        doc = _fitz.open(path)
        txt = ''.join(doc[i].get_text() for i in range(min(2, len(doc))))
        doc.close()
        m = RE_START.search(txt)
        if m:
            after = txt[m.end():m.end() + 500]
            lines = [l.strip() for l in after.splitlines() if l.strip()][:12]
            print(f'{fname} ({annee}):')
            for l in lines:
                print(f'  {l}')
            print()
        else:
            # Afficher les 15 premières lignes pour voir la structure
            lines = [l.strip() for l in txt.splitlines() if l.strip()][:15]
            print(f'{fname} ({annee}) - START non trouve:')
            for l in lines:
                print(f'  {l}')
            print()
    except Exception as e:
        print(f'{fname}: ERREUR {e}')
