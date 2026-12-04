"""Recherche d'images sur Wikimedia Commons."""

import httpx

API_URL = "https://commons.wikimedia.org/w/api.php"

CATEGORIES = [
    "Category:Douala",
    "Category:Yaoundé",
    "Category:Bafoussam",
]

LICENCES_AUTORISEES = {
    "CC0",
    "CC BY",
    "CC BY-SA",
    "Public domain",
}


async def rechercher_images(categorie, limite=20):
    """Recherche les images d'une catégorie Wikimedia Commons."""
    images = []
    continuation = None

    async with httpx.AsyncClient(
        timeout=30,
        headers={"User-Agent": "VigieWouri/1.0 (projet académique)"}
    ) as client:

        while len(images) < limite:
            params = {
                "action": "query",
                "generator": "categorymembers",
                "gcmtitle": categorie,
                "gcmtype": "file",
                "gcmlimit": min(50, limite - len(images)),
                "prop": "imageinfo",
                "iiprop": "url|extmetadata",
                "iiurlwidth": 800,
                "format": "json",
            }

            if continuation:
                params.update(continuation)

            reponse = await client.get(API_URL, params=params)
            reponse.raise_for_status()
            donnees = reponse.json()

            for page in donnees.get("query", {}).get("pages", {}).values():
                infos = page.get("imageinfo", [{}])[0]
                meta = infos.get("extmetadata", {})

                licence = meta.get("LicenseShortName", {}).get("value", "")

                if not licence_autorisee(licence):
                    continue

                images.append({
                    "titre": page.get("title"),
                    "url": infos.get("thumburl", infos.get("url")),
                    "auteur": meta.get("Artist", {}).get("value", ""),
                    "licence": licence,
                    "page_licence": infos.get("descriptionurl"),
                })

            continuation = donnees.get("continue")

            if not continuation:
                break

    return images

def licence_autorisee(licence):
    """Accepte uniquement les licences autorisées par le TP."""
    licence = licence.strip().upper()

    if licence.startswith("PUBLIC DOMAIN"):
        return True

    if licence.startswith("CC0"):
        return True

    if licence.startswith("CC BY-SA"):
        return True

    if licence == "CC BY" or licence.startswith("CC BY "):
        return True

    return False

from pathlib import Path
import asyncio
import re


async def telecharger_image(client, image, dossier="images/wikimedia"):
    """Télécharge une miniature Wikimedia et conserve son crédit."""

    Path(dossier).mkdir(parents=True, exist_ok=True)

    nom = Path(image["titre"]).name
    nom = re.sub(r'[<>:"/\\|?*]', "_", nom)

    destination = Path(dossier) / nom

    if destination.exists():
        nom = f"{destination.stem}_{len(list(Path(dossier).iterdir()))}{destination.suffix}"
        destination = Path(dossier) / nom

    reponse = await client.get(image["url"])
    reponse.raise_for_status()

    if not reponse.headers.get("content-type", "").startswith("image/"):
        raise ValueError("Le fichier téléchargé n'est pas une image.")

    with destination.open("wb") as fichier:
        fichier.write(reponse.content)

    return {
        "chemin": str(destination),
        "auteur": image.get("auteur", ""),
        "licence": image.get("licence", ""),
        "page_licence": image.get("page_licence", ""),
    }

import csv


def enregistrer_credits(images, fichier="images/credits_wikimedia.csv"):
    """Enregistre les crédits des images dans un fichier CSV."""
    chemin = Path(fichier)
    chemin.parent.mkdir(parents=True, exist_ok=True)

    with chemin.open("w", newline="", encoding="utf-8-sig") as csvfile:
        champs = ["nom", "auteur", "licence", "page_licence"]

        writer = csv.DictWriter(csvfile, fieldnames=champs)
        writer.writeheader()

        for image in images:
            writer.writerow({
                "nom": image.get("titre", ""),
                "auteur": image.get("auteur", ""),
                "licence": image.get("licence", ""),
                "page_licence": image.get("page_licence", ""),
            })

    return str(chemin)