import csv
import sqlite3
from pathlib import Path
from PIL import Image
import imagehash

DOSSIER = Path("captures/g13")
BASE = Path("mission5/verif_g13_test.db")
FICHIER_VERITE = Path("mission5/verite_g13_test.csv")

SEUIL = 6
ZONE_PHOTO = (0.12, 0.05, 0.58, 0.55)

# 1. Charger les rÃ©sultats de la vÃ©rification des prix
con = sqlite3.connect(BASE)
statuts = dict(con.execute(
    "SELECT annonce, statut FROM verifications"
).fetchall())
con.close()

# 2. DÃ©tecter les photos presque identiques
empreintes = {}

for annonce in statuts:
    chemin = DOSSIER / f"{annonce}.png"

    if chemin.exists():
        img = Image.open(chemin).convert("RGB")
        w, h = img.size

        zone = img.crop((
            int(ZONE_PHOTO[0] * w),
            int(ZONE_PHOTO[1] * h),
            int(ZONE_PHOTO[2] * w),
            int(ZONE_PHOTO[3] * h)
        ))

        empreintes[annonce] = imagehash.phash(zone)

doublons = set()

ids = sorted(empreintes)

for i, a in enumerate(ids):
    for b in ids[i + 1:]:
        distance = empreintes[a] - empreintes[b]

        if distance <= SEUIL:
            doublons.update([a, b])
            print(f"Photo similaire : {a} et {b}")

# 3. Combiner les deux types de dÃ©tection
signalees = {
    annonce for annonce, statut in statuts.items()
    if statut == "suspect"
} | doublons

# 4. Charger la vÃ©ritÃ© terrain
verites = {}

with open(FICHIER_VERITE, newline="", encoding="utf-8-sig") as f:
    for ligne in csv.DictReader(f):
        verites[ligne["annonce"]] = ligne["verite"]

# 5. Construire la matrice de confusion
tp = fp = fn = tn = 0
exclus = 0

print("\n=== RESULTATS PAR ANNONCE ===")

for annonce, verite in verites.items():

    if annonce not in statuts:
        print(f"{annonce} : rÃ©sultat absent")
        continue

    if annonce in signalees:
        prediction = "suspecte"
    elif statuts[annonce] == "illisible":
        prediction = "Ã  vÃ©rifier"
    else:
        prediction = "conforme"

    print(
        f"{annonce} : vÃ©ritÃ©={verite}, "
        f"prÃ©diction={prediction}"
    )

    # Les annonces illisibles sans autre signalement
    # sont exclues du calcul binaire.
    if prediction == "Ã  vÃ©rifier":
        exclus += 1
        continue

    if verite == "suspecte" and prediction == "suspecte":
        tp += 1
    elif verite == "conforme" and prediction == "suspecte":
        fp += 1
    elif verite == "suspecte" and prediction == "conforme":
        fn += 1
    elif verite == "conforme" and prediction == "conforme":
        tn += 1

# 6. Afficher la matrice et les indicateurs
print("\n=== MATRICE DE CONFUSION ===")
print("| | PrÃ©dite suspecte | PrÃ©dite conforme |")
print("|---|---:|---:|")
print(f"| RÃ©ellement suspecte | {tp} | {fn} |")
print(f"| RÃ©ellement conforme | {fp} | {tn} |")

precision = tp / (tp + fp) if tp + fp else 0
rappel = tp / (tp + fn) if tp + fn else 0

print(f"\nPrÃ©cision : {precision:.2f}")
print(f"Rappel : {rappel:.2f}")
print(f"Annonces exclues (OCR illisible) : {exclus}")
print("\nÃ‰valuation terminÃ©e.")
