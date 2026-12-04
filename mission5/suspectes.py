import csv
import sqlite3
from pathlib import Path
from PIL import Image
import imagehash

dossier = Path("captures/dev")
SEUIL = 6                          # distance max pour « photo presque identique »
ZONE_PHOTO = (0.12, 0.05, 0.58, 0.55)   # grande photo de la fiche


def zone(img, z):
    w, h = img.size
    return img.crop((int(z[0] * w), int(z[1] * h), int(z[2] * w), int(z[3] * h)))


con = sqlite3.connect(dossier / "verif_dev.db")
statut = dict(con.execute("SELECT annonce, statut FROM verifications").fetchall())

empreintes = {}
for annonce in statut:
    img = Image.open(dossier / f"{annonce}.png").convert("RGB")
    empreintes[annonce] = imagehash.phash(zone(img, ZONE_PHOTO))

# Type 1 : prix lu différent du prix saisi
prix_suspect = {a for a, s in statut.items() if s == "suspect"}

# Type 2 : photo presque identique à celle d'une autre annonce
doublons = set()
ids = sorted(empreintes)
for i, a in enumerate(ids):
    for b in ids[i + 1:]:
        if empreintes[a] - empreintes[b] <= SEUIL:
            doublons.update([a, b])
            print(f"photo presque identique : {a} et {b}")

signalees = prix_suspect | doublons

# Vérité terrain
vraies = set()
with open("mission5/verite_dev.csv", newline="", encoding="utf-8-sig") as f:
    for ligne in csv.DictReader(f):
        if ligne["verite"] == "suspecte":
            vraies.add(ligne["annonce"])

tous = set(statut)
tp = len(signalees & vraies)
fp = len(signalees - vraies)
fn = len(vraies - signalees)
tn = len(tous - signalees - vraies)

print("\nMatrice de confusion")
print("| | Signalée suspecte | Signalée conforme |")
print("|---|---|---|")
print(f"| Vraiment suspecte | {tp} | {fn} |")
print(f"| Vraiment conforme | {fp} | {tn} |")
precision = tp / (tp + fp) if tp + fp else 0
rappel = tp / (tp + fn) if tp + fn else 0
print(f"\nPrécision = {precision:.2f}   Rappel = {rappel:.2f}")