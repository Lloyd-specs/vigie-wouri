import csv
import sys
from pathlib import Path
from PIL import Image
from ocr_prix import lire_prix, PRETRAITEMENTS

dossier = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("captures/dev")
fichier_ref = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("mission5/reference_dev.csv")

reference = {}
with open(fichier_ref, newline="", encoding="utf-8-sig") as f:
    for ligne in csv.DictReader(f):
        reference[ligne["annonce"]] = int(ligne["prix_affiche"])

print("| Prétraitement | Bien lus | Total | Taux |")
print("|---|---|---|---|")
for nom in PRETRAITEMENTS:
    ok = total = 0
    for annonce, attendu in reference.items():
        chemin = dossier / f"{annonce}.png"
        if not chemin.exists():
            continue
        _, prix = lire_prix(Image.open(chemin).convert("RGB"), nom)
        total += 1
        ok += (prix == attendu)
    taux = f"{100 * ok / total:.0f} %" if total else "-"
    print(f"| {nom} | {ok} | {total} | {taux} |")