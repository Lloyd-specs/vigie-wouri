import csv
import sqlite3
import sys
from pathlib import Path
from PIL import Image
from ocr_prix import lire_prix

METHODE = "recadre+agrandi+binarise"   # on mettra la meilleure après le tableau des taux

dossier = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("captures/dev")
fichier_saisis = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("mission5/saisis_dev.csv")
base = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("captures/dev/verif_dev.db")

con = sqlite3.connect(base)
con.execute("""CREATE TABLE IF NOT EXISTS verifications(
    annonce TEXT PRIMARY KEY, prix_saisi INTEGER, prix_lu INTEGER,
    ecart INTEGER, statut TEXT)""")

with open(fichier_saisis, newline="", encoding="utf-8-sig") as f:
    for ligne in csv.DictReader(f):
        annonce = ligne["annonce"]
        saisi = int(ligne["prix_saisi"])
        chemin = dossier / f"{annonce}.png"
        if not chemin.exists():
            continue
        _, lu = lire_prix(Image.open(chemin).convert("RGB"), METHODE)
        if lu is None:
            ecart, statut = None, "illisible"
        else:
            ecart = lu - saisi
            statut = "conforme" if ecart == 0 else "suspect"
        con.execute("INSERT OR REPLACE INTO verifications VALUES (?,?,?,?,?)",
                    (annonce, saisi, lu, ecart, statut))
        print(f"{annonce}: saisi={saisi} lu={lu} ecart={ecart} -> {statut}")

con.commit()
con.close()