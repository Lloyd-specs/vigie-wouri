import asyncio

from vigie.config import charger_config
from vigie.base import ouvrir_base
from vigie.collecte_async import CollecteurAsync, sources_vigie
from vigie.photos import creer_table_photos
from vigie.telechargement_wouri import telecharger_photos_wouri


async def main():
    config = charger_config()
    db = ouvrir_base("data/vigie.db")
    creer_table_photos(db)

    collecteur = CollecteurAsync(sources_vigie(config), db)

    try:
        resultats = await telecharger_photos_wouri(
            collecteur,
            db
        )

        print("\n--- BILAN DU TÉLÉCHARGEMENT ---")
        print("Annonces trouvées :", resultats["trouvees"])
        print("Photos téléchargées :", resultats["telechargees"])
        print("Photos ignorées :", resultats["ignorees"])
        print("Erreurs :", resultats["erreurs"])

    finally:
        await collecteur.fermer()
        db.close()


if __name__ == "__main__":
    asyncio.run(main())