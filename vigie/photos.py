"""Outils d'analyse et de vérification des photos."""

import hashlib
from pathlib import Path

import imagehash
from PIL import Image


def calculer_sha256(chemin: str | Path) -> str:
    """Calcule le SHA-256 d'un fichier par blocs."""
    empreinte = hashlib.sha256()

    with open(chemin, "rb") as fichier:
        for bloc in iter(lambda: fichier.read(1024 * 1024), b""):
            empreinte.update(bloc)

    return empreinte.hexdigest()


def analyser_photo(chemin: str | Path) -> dict:
    """Vérifie une image et retourne ses informations principales."""
    chemin = Path(chemin)

    if not chemin.is_file():
        raise FileNotFoundError(f"Fichier introuvable : {chemin}")

    # Vérifier que le fichier est une image valide.
    with Image.open(chemin) as image:
        image.verify()

    # Réouvrir l'image après verify() pour analyser ses pixels.
    with Image.open(chemin) as image:
        image.load()

        return {
            "nom": chemin.name,
            "format": image.format,
            "largeur": image.width,
            "hauteur": image.height,
            "sha256": calculer_sha256(chemin),
            "phash": str(imagehash.phash(image)),
        }

from PIL.ExifTags import TAGS, GPSTAGS


def lire_exif(chemin: str | Path) -> dict:
    """Extrait les informations EXIF et les coordonnées GPS."""
    with Image.open(chemin) as image:
        exif = image.getexif()

        donnees = {TAGS.get(k, k): v for k, v in exif.items()}

        appareil = donnees.get("Model")
        date = donnees.get("DateTimeOriginal") or donnees.get("DateTime")

        gps = exif.get_ifd(0x8825)
        gps = {GPSTAGS.get(k, k): v for k, v in gps.items()}

        def convertir_dms(valeurs):
            degres, minutes, secondes = [
                float(v) for v in valeurs
            ]
            return degres + minutes / 60 + secondes / 3600

        latitude = longitude = None

        if "GPSLatitude" in gps and "GPSLatitudeRef" in gps:
            latitude = convertir_dms(gps["GPSLatitude"])
            if gps["GPSLatitudeRef"] == "S":
                latitude = -latitude

        if "GPSLongitude" in gps and "GPSLongitudeRef" in gps:
            longitude = convertir_dms(gps["GPSLongitude"])
            if gps["GPSLongitudeRef"] == "W":
                longitude = -longitude

        return {
            "appareil": appareil,
            "date_prise_vue": date,
            "latitude": latitude,
            "longitude": longitude,
        }

def supprimer_metadonnees(source: str | Path, destination: str | Path):
    """Recrée l'image sans conserver ses métadonnées EXIF."""
    with Image.open(source) as image:
        image.load()

        # Appliquer l'orientation avant de supprimer les EXIF.
        from PIL import ImageOps
        image = ImageOps.exif_transpose(image)

        # Recréer une image à partir des pixels uniquement.
        image_sans_exif = Image.new(image.mode, image.size)
        image_sans_exif.putdata(image.get_flattened_data())

        image_sans_exif.save(destination, format=image.format or "JPEG")

    return str(destination)


def creer_table_photos(connexion):
    """Crée la table photos si elle n'existe pas."""
    curseur = connexion.execute("""
        CREATE TABLE IF NOT EXISTS photos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            annonce_id TEXT,
            url_source TEXT,
            chemin_local TEXT,
            format TEXT,
            largeur INTEGER,
            hauteur INTEGER,
            sha256 TEXT,
            phash TEXT,
            appareil TEXT,
            date_prise_vue TEXT,
            latitude REAL,
            longitude REAL,
            etag TEXT,
            auteur TEXT,
            licence TEXT,
            page_licence TEXT
        )
    """)
    connexion.commit()
    return curseur.lastrowid

def enregistrer_photo(connexion, chemin, annonce_id=None,
                      url_source=None, etag=None, credits=None):
    """Analyse une image et enregistre ses informations dans SQLite."""
    informations = analyser_photo(chemin)
    doublon = connexion.execute(
        "SELECT id FROM photos WHERE sha256 = ?",
        (informations["sha256"],)
    ).fetchone()

    if doublon:
        return doublon[0]
    exif = lire_exif(chemin)

    credits = credits or {}

    connexion.execute("""
        INSERT INTO photos (
            annonce_id, url_source, chemin_local,
            format, largeur, hauteur, sha256, phash,
            appareil, date_prise_vue, latitude, longitude,
            etag, auteur, licence, page_licence
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        annonce_id, url_source, str(chemin),
        informations["format"], informations["largeur"],
        informations["hauteur"], informations["sha256"],
        informations["phash"], exif["appareil"],
        exif["date_prise_vue"], exif["latitude"],
        exif["longitude"], etag, credits.get("auteur"),
        credits.get("licence"), credits.get("page_licence")
    ))

    connexion.commit()

def lister_photos_gps(connexion):
    """Liste les photos contenant des coordonnées GPS."""
    curseur = connexion.execute("""
        SELECT id, annonce_id, appareil, latitude, longitude
        FROM photos
        WHERE latitude IS NOT NULL
           OR longitude IS NOT NULL
    """)

    return curseur.fetchall()