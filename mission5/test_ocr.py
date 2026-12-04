import os
from PIL import Image, ImageDraw, ImageFont
import pytesseract

# Si Python ne trouve pas Tesseract, cette ligne règle le problème
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# 1. Fabriquer une image qui contient un prix
img = Image.new("RGB", (500, 120), "white")
dessin = ImageDraw.Draw(img)
try:
    police = ImageFont.truetype("arial.ttf", 36)
except OSError:
    police = ImageFont.load_default()
dessin.text((20, 30), "Prix : 12500 FCFA", fill="black", font=police)

# 2. Sauvegarder (le dossier captures/ est ignoré par Git)
os.makedirs("captures", exist_ok=True)
img.save("captures/test_prix.png")

# 3. Lire le texte avec Tesseract
texte = pytesseract.image_to_string(img, lang="fra")
print("Texte lu :", texte.strip())