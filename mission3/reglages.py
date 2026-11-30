"""Réglages de la Mission 3 (rôle C) : navigateur piloté et captures.

TOUTES les valeurs à relever sur la machine sont ici et valent A_REMPLIR.
Tant qu'il en reste une, `verifier_reglages()` arrête le programme et dit laquelle.
Aucun secret dans ce fichier : identifiants et mots de passe vont dans .env.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

RACINE = Path(__file__).resolve().parent.parent
load_dotenv(RACINE / ".env")


class _ARemplir:
    """Marqueur d'une valeur pas encore relevée sur le site."""

    def __repr__(self) -> str:
        return "A_REMPLIR"

    def __bool__(self) -> bool:
        return False


A_REMPLIR = _ARemplir()

# --------------------------------------------------------------------------
# 1. Site, base, dossiers
# --------------------------------------------------------------------------
BASE_URL = os.getenv("WOURI_URL", "http://127.0.0.1:8000").rstrip("/")
# Même fichier SQLite que le reste du groupe : aligné avec A (Mission 1).
CHEMIN_BASE = RACINE / os.getenv("VIGIE_BASE", "donnees/vigie.sqlite")
DOSSIER_CAPTURES = RACINE / "captures"            # jamais sur Git
DOSSIER_EXPLORATIONS = RACINE / "explorations"    # jamais sur Git
DOSSIER_JOURNAUX = RACINE / "journaux"            # jamais sur Git
FUSEAU = "Africa/Douala"

# Variables du .env (alignées avec A : WOURI_GROUPE et WOURI_MOT_DE_PASSE)
ENV_IDENTIFIANT_PARTENAIRE = "WOURI_GROUPE"
ENV_MOT_DE_PASSE_PARTENAIRE = "WOURI_MOT_DE_PASSE"

# --------------------------------------------------------------------------
# 2. Navigateur : valeurs FIXES pour des captures comparables d'un jour à l'autre
# --------------------------------------------------------------------------
LARGEUR_FENETRE = 1280
HAUTEUR_FENETRE = 900
FACTEUR_ECHELLE = 1          # 2 = texte plus net pour l'OCR, fichiers 4 fois plus lourds (voir avec E)
LANGUE = "fr-FR"
DELAI_MAX_PAGE_MS = 120_000  # une page peut attendre un Retry-After : on laisse de la marge
AUTORISER_HOTES_EXTERNES = False  # ressources hors du site Wouri (polices, CDN) : bloquées

# --------------------------------------------------------------------------
# 3. Fiche d'annonce (relevé dans F12 sur une fiche /annonce/...)
# --------------------------------------------------------------------------
SEL_BLOC_ANNONCE = "article.annonce"   # imposé par le sujet
SEL_PHOTOS_GALERIE = "article.annonce img"   # photo principale + galerie-suite
# Si la galerie défile dans sa propre zone (barre de défilement interne), son sélecteur ; sinon None.
SEL_CONTENEUR_DEFILEMENT: str | None = None
# Si la galerie est un carrousel avec un bouton « suivant », son sélecteur ; sinon None.
SEL_BOUTON_SUIVANT_GALERIE: str | None = None
# Si le site marque la fin du rendu (classe ou attribut), le sélecteur qui le prouve ; sinon None.
SEL_MARQUEUR_RENDU_FINI: str | None = None
# Éléments qui changent à chaque chargement (horloge, compteur...) à masquer sur la capture.
# NE JAMAIS y mettre le prix, le bandeau promo ou un canvas : E doit les lire.
SEL_A_MASQUER: list[str] = []

# Clé d'une annonce : la même que dans la table annonces de B.
# Où la lire sur la fiche, par ordre d'essai (laisser None ce qui n'existe pas) :
JSONLD_CHAMP_CLE: str | None = "sku"   # JSON-LD : {"sku": "A0001"}
ATTRIBUT_CLE_SUR_BLOC: str | None = "data-id"    # <article class="annonce" data-id="A0001">
# Sinon : le dernier morceau de l'URL (/annonce/abc-12.html -> abc-12).

# Jetons de contrôle visibles dans le DOM rendu
SEL_META_CONTROLE = 'meta[name="wouri-controle"]'
SOURCE_JETON_FICHE = "rendu"     # valeur de la colonne source : à aligner avec B
SOURCE_JETON_ESPACE = "espace"
SOURCE_JETON_API = "api"

# --------------------------------------------------------------------------
# 4. Table annonces de B (liste des fiches à capturer)
# --------------------------------------------------------------------------
TABLE_ANNONCES = "annonces"
COL_ANNONCE_CLE = "reference"      # clé de l'annonce (sku du JSON-LD, ex. "A0001") — à confirmer avec B
COL_ANNONCE_URL = "url"            # URL de la fiche — à confirmer avec B
COL_ANNONCE_DATE: str | None = "date_collecte"  # date de collecte — à confirmer avec B
# En développement, avant que la table de B existe : une URL de fiche par ligne.
FICHIER_FICHES_DEV = RACINE / "mission3" / "fiches_dev.txt"

# --------------------------------------------------------------------------
# 5. Espace partenaire (relevé dans F12 sur la page de connexion)
# --------------------------------------------------------------------------
CHEMIN_CONNEXION = "/espace/connexion"
# Repérage des champs : par libellé (relevé dans le HTML du formulaire)
LIBELLE_IDENTIFIANT: str | None = "Identifiant"    # <label>Identifiant <input name="identifiant">
LIBELLE_MOT_DE_PASSE: str | None = "Mot de passe"  # <label>Mot de passe <input name="mot_de_passe">
SEL_IDENTIFIANT: str | None = None
SEL_MOT_DE_PASSE: str | None = None
NOM_BOUTON_CONNEXION = "Se connecter"       # <button type="submit">Se connecter</button>
SEL_CHAMP_CSRF = 'input[name="csrf"]'       # <input type="hidden" name="csrf" value="...">
MOTIF_URL_APRES_CONNEXION = r"/espace/?$"   # redirigé vers /espace/ après connexion
SEL_MESSAGE_ERREUR_CONNEXION: str | None = ".erreur"  # <p class="erreur"> si identifiants refusés

CHEMIN_API_STATS = "/espace/api/statistiques"   # imposé par le sujet
PARAMS_API_STATS: dict[str, str] = {}            # paramètres vus dans F12, ex. {"periode": "30j"}
ENTETES_API_STATS = {"X-Requested-With": "fetch", "Accept": "application/json"}
# Pagination de l'API : nom du paramètre de page et du champ qui dit s'il y a une suite.
PARAM_PAGE_API: str | None = None       # ex. "page"
CHAMP_PAGE_SUIVANTE: str | None = None  # ex. "has_next"
CHAMP_JETON_API: str | None = "controle"  # la réponse JSON contient {"controle": "..."}


def valeurs_a_remplir() -> list[str]:
    """Noms des réglages encore à A_REMPLIR."""
    return [nom for nom, val in globals().items()
            if nom.isupper() and nom != "A_REMPLIR" and val is A_REMPLIR]


def verifier_reglages(noms: list[str]) -> None:
    """Arrête net si un des réglages nécessaires n'est pas rempli."""
    manquants = [n for n in noms if globals().get(n) is A_REMPLIR]
    if manquants:
        raise SystemExit(
            "Réglages à remplir dans mission3/reglages.py avant de lancer : "
            + ", ".join(manquants)
        )


REGLAGES_CAPTURES = ["SEL_PHOTOS_GALERIE", "JSONLD_CHAMP_CLE"]
REGLAGES_CAPTURES_AVEC_B = REGLAGES_CAPTURES + ["COL_ANNONCE_CLE", "COL_ANNONCE_URL", "COL_ANNONCE_DATE"]
REGLAGES_ESPACE = [
    "CHEMIN_CONNEXION", "LIBELLE_IDENTIFIANT", "LIBELLE_MOT_DE_PASSE",
    "NOM_BOUTON_CONNEXION", "MOTIF_URL_APRES_CONNEXION",
]
