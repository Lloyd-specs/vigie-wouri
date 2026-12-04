import re
import cv2
import numpy as np
from PIL import Image
import pytesseract

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# Zone du prix, en fractions de l'image : (gauche, haut, droite, bas)
ZONE_PRIX = (0.58, 0.13, 1.0, 0.22)


def charger(chemin):
    return Image.open(chemin).convert("RGB")


# --- Prétraitements ---
def pretraitement_brut(img):
    return img


def pretraitement_agrandi(img, facteur=2):
    return img.resize((img.width * facteur, img.height * facteur), Image.LANCZOS)


def pretraitement_binarise(img):
    gris = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)
    _, nb = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return Image.fromarray(nb)


def pretraitement_recadre(img, zone=ZONE_PRIX):
    w, h = img.size
    x0, y0, x1, y1 = zone
    return img.crop((int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h)))


def pretraitement_recadre_agrandi_binarise(img):
    return pretraitement_binarise(pretraitement_agrandi(pretraitement_recadre(img)))


# nom -> (fonction, mode de lecture de Tesseract)
# psm 6 = bloc de texte, psm 7 = une seule ligne (pour une zone recadrée)
PRETRAITEMENTS = {
    "brut": (pretraitement_brut, 6),
    "agrandi": (pretraitement_agrandi, 6),
    "binarise": (pretraitement_binarise, 6),
    "recadre": (pretraitement_recadre, 7),
    "recadre+agrandi+binarise": (pretraitement_recadre_agrandi_binarise, 7),
}


# --- Lecture du prix ---
def extraire_prix(texte):
    """Renvoie le prix (entier) trouvé dans le texte, ou None."""
    m = re.search(r"(\d[\d\s.\u00a0]*)\s*(?:FCFA|F\s?CFA|XAF|CFA)", texte, re.IGNORECASE)
    if m:
        chiffres = re.sub(r"\D", "", m.group(1))
        if chiffres:
            return int(chiffres)
    compact = texte.replace(" ", "").replace(".", "")
    m = re.search(r"\d{3,}", compact)
    return int(m.group()) if m else None


def lire_prix(img, methode="recadre"):
    fonction, psm = PRETRAITEMENTS[methode]
    texte = pytesseract.image_to_string(fonction(img), lang="fra", config=f"--psm {psm}")
    return texte.strip(), extraire_prix(texte)


if __name__ == "__main__":
    image = charger("captures/dev/A0001.png")
    for nom in PRETRAITEMENTS:
        texte, prix = lire_prix(image, nom)
        print(f"{nom:26s} -> prix = {prix}   (texte : {texte[:40]!r})")