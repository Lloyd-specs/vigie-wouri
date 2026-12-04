import re
import cv2
import numpy as np
from PIL import Image
import pytesseract

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def charger(chemin):
    return Image.open(chemin).convert("RGB")


# --- Prétraitements (on les comparera sur le taux de prix bien lus) ---
def pretraitement_brut(img):
    return img


def pretraitement_agrandi(img, facteur=2):
    largeur, hauteur = img.size
    return img.resize((largeur * facteur, hauteur * facteur), Image.LANCZOS)


def pretraitement_binarise(img):
    gris = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)
    _, noir_blanc = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return Image.fromarray(noir_blanc)


def pretraitement_recadre(img, zone=(0.0, 0.0, 1.0, 1.0)):
    # zone = (gauche, haut, droite, bas) en fractions de l'image.
    # On ajustera ces valeurs quand on verra une vraie capture.
    largeur, hauteur = img.size
    x0, y0, x1, y1 = zone
    return img.crop((int(x0 * largeur), int(y0 * hauteur),
                     int(x1 * largeur), int(y1 * hauteur)))


PRETRAITEMENTS = {
    "brut": pretraitement_brut,
    "agrandi": pretraitement_agrandi,
    "binarise": pretraitement_binarise,
    "recadre": pretraitement_recadre,
}


# --- Lecture du prix ---
def extraire_prix(texte):
    """Renvoie le prix (entier) trouvé dans le texte, ou None."""
    m = re.search(r"(\d[\d\s.\u00a0]*)\s*(?:FCFA|F\s?CFA|XAF|CFA)", texte, re.IGNORECASE)
    if m:
        chiffres = re.sub(r"\D", "", m.group(1))
        if chiffres:
            return int(chiffres)
    # Plan B : premier nombre d'au moins 3 chiffres
    compact = texte.replace(" ", "").replace(".", "")
    m = re.search(r"\d{3,}", compact)
    return int(m.group()) if m else None


def lire_prix(img, methode="brut"):
    preparee = PRETRAITEMENTS[methode](img)
    texte = pytesseract.image_to_string(preparee, lang="fra", config="--psm 6")
    return texte.strip(), extraire_prix(texte)


if __name__ == "__main__":
    image = charger("captures/test_prix.png")
    for nom in PRETRAITEMENTS:
        texte, prix = lire_prix(image, nom)
        print(f"{nom:10s} -> prix = {prix}   (texte lu : {texte!r})")