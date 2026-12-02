import time

from storage import VigieStorage


class RequetesLogMiddleware:
    """Ecrit chaque requete (source, url, statut, octets, duree_ms, date)
    dans la table `requetes` de la base commune."""

    def __init__(self, chemin_db):
        self.db = VigieStorage(chemin_db)

    @classmethod
    def from_crawler(cls, crawler):
        return cls(crawler.settings.get("VIGIE_DB", "vigie.db"))

    def process_request(self, request, spider=None):
        request.meta["_t0"] = time.monotonic()
        return None

    def process_response(self, request, response, spider=None):
        t0 = request.meta.get("_t0")
        duree_ms = (time.monotonic() - t0) * 1000 if t0 else 0.0
        self.db.enregistrer_requete(
            "scrapy", response.url, response.status, len(response.body), round(duree_ms, 1)
        )
        return response
