import csv
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

os.makedirs("captures/test", exist_ok=True)


def police(taille):
    try:
        return ImageFont.truetype("arial.ttf", taille)
    except OSError:
        return ImageFont.load_default()


with open("reference.csv", newline="", encoding="utf-8") as f:
    for ligne in csv.DictReader(f):
        annonce = ligne["annonce"]
        prix = int(ligne["prix_affiche"])
        img = Image.new("RGB", (700, 400), (245, 245, 245))
        d = ImageDraw.Draw(img)
        d.text((20, 20), f"Annonce {annonce}", fill="black", font=police(28))
        d.text((20, 80), "Titre de l'annonce (exemple)", fill=(90, 90, 90), font=police(22))
        if "bandeau_promo" in (ligne.get("remarque") or ""):
            d.rectangle((20, 150, 680, 230), fill=(200, 30, 30))
            d.text((40, 165), f"{prix} FCFA", fill="white", font=police(44))
        else:
            d.text((20, 160), f"{prix} FCFA", fill="black", font=police(44))
        img = img.filter(ImageFilter.GaussianBlur(0.8))
        img.save(f"captures/test/{annonce}.png")
        print("créé :", annonce, prix)