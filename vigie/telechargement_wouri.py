"""Téléchargement sécurisé des photos des annonces Wouri."""

from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

from vigie.photos import enregistrer_photo


class ExtracteurAnnonces(HTMLParser):
    """Extrait les identifiants et photos des annonces."""

    def __init__(self):
        super().__init__()
        self.annonces = []
        self.annonce_actuelle = None
        self.lire_titre = False

    def handle_starttag(self, tag, attrs):
        attributs = dict(attrs)

        if tag == "li" and "carte" in attributs.get("class", "").split():
            self.annonce_actuelle = {
                "id": attributs.get("data-id"),
                "titre": "",
                "photo": None,
            }

        elif self.annonce_actuelle is not None:
            if tag == "img":
                self.annonce_actuelle["photo"] = (
                    attributs.get("src")
                    or attributs.get("data-src")
                )

            elif tag == "a" and not self.annonce_actuelle["titre"]:
                self.lire_titre = True

    def handle_data(self, data):
        if self.annonce_actuelle is not None and self.lire_titre:
            self.annonce_actuelle["titre"] += data.strip()

    def handle_endtag(self, tag):
        if tag == "a":
            self.lire_titre = False

        elif tag == "li" and self.annonce_actuelle is not None:
            self.annonces.append(self.annonce_actuelle)
            self.annonce_actuelle = None


async def telecharger_photos_wouri(collecteur, connexion, url_page="/annonces/"):
    """Télécharge et enregistre les photos d'une page d'annonces."""

    dossier = Path("images/wouri")
    dossier.mkdir(parents=True, exist_ok=True)

    reponse = await collecteur.get("wouri", url_page)
    reponse.raise_for_status()

    extracteur = ExtracteurAnnonces()
    extracteur.feed(reponse.text)

    resultats = {
        "trouvees": len(extracteur.annonces),
        "telechargees": 0,
        "ignorees": 0,
        "erreurs": 0,
    }

    for annonce in extracteur.annonces:
        if not annonce["id"] or not annonce["photo"]:
            resultats["ignorees"] += 1
            continue

        url = urljoin(collecteur.sources["wouri"].racine, annonce["photo"])
        nom_fichier = f'{annonce["id"]}_{Path(annonce["photo"]).name}'
        destination = dossier / nom_fichier

        if destination.exists():
            resultats["ignorees"] += 1
            print(f'Photo déjà présente : {annonce["id"]}')
            continue

        fichier_temporaire = destination.with_suffix(
            destination.suffix + ".part"
        )

        try:
            async with collecteur.flux("wouri", url) as flux:
                flux.raise_for_status()

                type_contenu = flux.headers.get("content-type", "")
                if not type_contenu.lower().startswith("image/"):
                    raise ValueError(
                        f"Contenu non image : {type_contenu}"
                    )

                with fichier_temporaire.open("wb") as fichier:
                    async for morceau in flux.aiter_bytes():
                        fichier.write(morceau)

            # Analyser et enregistrer la photo.
            enregistrer_photo(
                connexion,
                fichier_temporaire,
                annonce_id=annonce["id"],
                url_source=url,
            )

            fichier_temporaire.replace(destination)

            # Mettre à jour le chemin définitif dans SQLite.
            connexion.execute(
                "UPDATE photos SET chemin_local = ? WHERE sha256 = ?",
                (str(destination), __import__(
                    "vigie.photos", fromlist=["analyser_photo"]
                ).analyser_photo(destination)["sha256"]),
            )
            connexion.commit()

            resultats["telechargees"] += 1
            print(f'Photo enregistrée : {annonce["id"]}')

        except Exception as erreur:
            fichier_temporaire.unlink(missing_ok=True)
            resultats["erreurs"] += 1
            print(f'Erreur {annonce["id"]} : {erreur}')

    return resultats