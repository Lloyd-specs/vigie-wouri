import logging
from collections import Counter

from scrapy.exceptions import DropItem

from schemas import ControleItem, valider_annonce
from storage import VigieStorage

logger = logging.getLogger("vigie_wouri.mission2")


class SqlitePipeline:
    """Valide chaque item avec Pydantic puis l'enregistre dans SQLite.
    Les rejets sont journalises ; une 2e execution le meme jour ne cree
    aucun doublon (contraintes UNIQUE dans storage.py)."""

    def __init__(self, chemin_db, chemin_rejets):
        self.chemin_db = chemin_db
        self.chemin_rejets = chemin_rejets
        self.db = None
        self.stats = Counter()

    @classmethod
    def from_crawler(cls, crawler):
        return cls(
            crawler.settings.get("VIGIE_DB", "vigie.db"),
            crawler.settings.get("REJETS_LOG", "rejets_annonces.log"),
        )

    def open_spider(self, spider=None):
        self.db = VigieStorage(self.chemin_db)

    def process_item(self, item, spider=None):
        genre = item.get("type")

        if genre == "controle":
            try:
                controle = ControleItem(
                    chemin=item["chemin"], jeton=item["jeton"],
                    jour=item["jour"], source=item["source"],
                )
            except Exception as exc:
                self.stats["controles_rejetes"] += 1
                logger.warning("Controle rejete | %s | %s", item.get("chemin"), exc)
                raise DropItem("controle invalide")
            self.db.enregistrer_controle(controle)
            self.stats["controles"] += 1
            return item

        if genre == "annonce":
            brut = {k: v for k, v in item.items() if k not in ("type", "url")}
            annonce = valider_annonce(brut, rejet_log_path=self.chemin_rejets)
            if annonce is None:
                self.stats["annonces_rejetees"] += 1
                raise DropItem(f"annonce rejetee : {item.get('url')}")
            if self.db.enregistrer_annonce(annonce):
                self.stats["annonces_nouvelles"] += 1
            else:
                self.stats["annonces_deja_vues"] += 1
            return item

        raise DropItem(f"type d'item inconnu : {genre}")

    def close_spider(self, spider=None):
        logger.info("Mission 2 - bilan : %s", dict(self.stats))
        if self.db:
            self.db.close()
