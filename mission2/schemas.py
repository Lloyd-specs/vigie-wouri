from datetime import date, datetime, timezone
import logging
import re
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

logger = logging.getLogger("vigie_wouri.mission2")


class PhotoItem(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    url: str = Field(..., min_length=1)
    largeur: int = Field(..., ge=1)


class ControleItem(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    chemin: str = Field(..., min_length=1)
    jeton: str = Field(..., min_length=1)
    jour: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    source: str = Field(default="scrapy", min_length=1)


class AnnonceItem(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    titre: str = Field(..., min_length=1)
    auteur: str = Field(..., min_length=1)
    isbn: Optional[str] = None
    partenaire: str = Field(..., min_length=1)
    prix: float = Field(..., ge=0)
    etat: str = Field(..., min_length=1)
    reference: str = Field(..., min_length=1)
    date_collecte: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    )
    jour_collecte: str = Field(
        default_factory=lambda: date.today().isoformat()
    )
    photos: list[PhotoItem] = Field(default_factory=list)

    @field_validator("prix", mode="before")
    @classmethod
    def parse_prix(cls, value):
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            cleaned = re.sub(r"[^\d.,]", "", value).replace(",", ".")
            if not cleaned:
                raise ValueError("Prix vide ou invalide")
            return float(cleaned)
        raise ValueError("Type de prix non supporte")

    @field_validator("isbn", mode="before")
    @classmethod
    def clean_isbn(cls, value):
        if value is None:
            return None
        cleaned = re.sub(r"[-\s]", "", str(value)).strip()
        return cleaned or None


def parse_srcset_tailles(srcset: Optional[str], tailles_cibles: tuple[int, ...] = (400, 800, 1200)) -> list[PhotoItem]:
    """Extrait les URLs correspondant aux largeurs 400, 800 et 1200 dans un attribut srcset."""
    if not srcset:
        return []
    resultats: list[PhotoItem] = []
    for entree in srcset.split(","):
        morceaux = entree.strip().split()
        if len(morceaux) >= 2:
            url = morceaux[0].strip()
            largeur_str = morceaux[1].strip().rstrip("wW")
            if largeur_str.isdigit():
                largeur = int(largeur_str)
                if largeur in tailles_cibles and url:
                    resultats.append(PhotoItem(url=url, largeur=largeur))
    return resultats


def valider_annonce(raw_data: dict, rejet_log_path: str = "rejets_annonces.log") -> Optional[AnnonceItem]:
    """Valide une annonce avec Pydantic et journalise les rejets sans planter le crawl."""
    try:
        return AnnonceItem(**raw_data)
    except Exception as exc:
        msg = f"Annonce rejetee | ref={raw_data.get('reference')} | titre={raw_data.get('titre')} | raison={exc}"
        logger.warning(msg)
        with open(rejet_log_path, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
        return None
