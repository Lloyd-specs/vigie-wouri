"""Lecture de la configuration de la Vigie dans le fichier .env (mission 1)."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass
class Config:
    """Toute la configuration de la Vigie, rangée dans une seule boîte."""
    groupe: str
    url_wouri: str
    mot_de_passe: str
    contact: str


def obligatoire(nom):
    """Renvoie la valeur de la variable `nom`, ou arrête le programme si elle manque."""
    valeur = os.getenv(nom)
    if not valeur:
        raise RuntimeError(f"Variable {nom} absente : complétez votre fichier .env")
    return valeur


def charger_config():
    """Lit le fichier .env et renvoie toute la configuration."""
    load_dotenv()
    return Config(
        groupe=obligatoire("WOURI_GROUPE"),
        url_wouri=os.getenv("WOURI_URL", "http://127.0.0.1:8000"),
        mot_de_passe=obligatoire("WOURI_MOT_DE_PASSE"),
        contact=obligatoire("VIGIE_CONTACT"),
    )


if __name__ == "__main__":
    config = charger_config()
    print("Groupe :", config.groupe)
    print("Site :", config.url_wouri)
    print("Contact :", config.contact)