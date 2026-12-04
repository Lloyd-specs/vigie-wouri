import sqlite3
from pathlib import Path
from PIL import Image
import imagehash

dossier = Path("captures/g13")
SEUIL = 6
ZONE_PHOTO = (0.12, 0.05, 0.58, 0.55)

con = sqlite3.connect("mission5/verif_g13.db")
statuts = dict(con.execute(
    "SELECT annonce, statut FROM verifications"
).fetchall())
con.close()

empreintes = {}

for annonce in statuts:
    chemin = dossier / f"{annonce}.png"
    if chemin.exists():
        img = Image.open(chemin).convert("RGB")
        w, h = img.size
        zone = img.crop((
            int(0.12 * w), int(0.05 * h),
            int(0.58 * w), int(0.55 * h)
        ))
        empreintes[annonce] = imagehash.phash(zone)

print("=== ANNONCES AVEC PRIX SUSPECTS ===")
for annonce, statut in statuts.items():
    if statut == "suspect":
        print(annonce)

print("\n=== ANNONCES AVEC PRIX ILLISIBLES ===")
for annonce, statut in statuts.items():
    if statut == "illisible":
        print(annonce)

print("\n=== PHOTOS PRESQUE IDENTIQUES ===")
trouve = False
ids = sorted(empreintes)

for i, a in enumerate(ids):
    for b in ids[i + 1:]:
        distance = empreintes[a] - empreintes[b]
        if distance <= SEUIL:
            print(f"{a} et {b} (distance : {distance})")
            trouve = True

if not trouve:
    print("Aucune paire détectée.")

print("\nAnalyse G13 terminée.")