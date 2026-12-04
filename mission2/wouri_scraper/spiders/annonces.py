import os
from datetime import date
from urllib.parse import urldefrag, urlsplit

import scrapy
from scrapy.http import TextResponse

from wouri_scraper import parseur


def chemin_qs(url):
    """Chemin + parametres (/annonces/?page=2) : le jeton du site est calcule
    sur cette forme, donc c'est elle qu'on enregistre dans `controles`."""
    p = urlsplit(url)
    return p.path + (f"?{p.query}" if p.query else "")


class AnnoncesSpider(scrapy.Spider):
    """Parcourt /annonces/ (pagination), les fiches /annonce/... et les
    pages partenaires, et produit des items 'annonce' et 'controle'."""

    name = "annonces"

    def __init__(self, base_url=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        base = (base_url or os.environ.get("WOURI_URL") or "http://127.0.0.1:8000").rstrip("/")
        self.hote = urlsplit(base).netloc
        self.start_urls = [f"{base}/annonces/", f"{base}/partenaires/"]

    # ------------------------------------------------------------ pages HTML
    def parse(self, response):
        if not isinstance(response, TextResponse):
            return
        chemin = urlsplit(response.url).path
        page = parseur.analyser(response.text)

        # Jeton de controle : present sur chaque page HTML
        if page.jeton:
            yield self.controle(response.url, page.jeton)

        # Fiche d'annonce : donnees du JSON-LD (+ auteur dans le HTML) + photos du srcset
        if parseur.est_fiche(chemin):
            champs = parseur.extraire_annonce(page, response.url)
            if champs is None:
                self.logger.warning("Aucun JSON-LD exploitable sur %s", response.url)
            else:
                manquants = [k for k in ("titre", "auteur", "reference", "prix") if champs.get(k) is None]
                if manquants:
                    self.logger.warning(
                        "Champs manquants %s sur %s (cles JSON-LD : %s)",
                        manquants, response.url, parseur.cles_ld(page),
                    )
                champs["photos"] = parseur.photos_page(page, response.url)
                item = {"type": "annonce", "url": response.url, **champs}
                api = parseur.url_api_photos(page)
                if api:
                    # La suite de la galerie arrive par JavaScript : on appelle la meme API
                    yield response.follow(
                        api, callback=self.parse_api, errback=self.api_en_echec,
                        cb_kwargs={"item": item}, dont_filter=True,
                    )
                else:
                    yield item

        # Suite du parcours : pagination, fiches, partenaires (meme site, chemins autorises)
        for href, _texte, _rel in page.liens:
            url, _ = urldefrag(response.urljoin(href))
            parties = urlsplit(url)
            if parties.netloc == self.hote and parseur.chemin_autorise(parties.path):
                yield response.follow(url, callback=self.parse)

    # ------------------------------------------------------------ API des photos
    def parse_api(self, response, item):
        try:
            photos, jeton = parseur.photos_api(response.text, response.url)
        except ValueError:
            self.logger.warning("Reponse JSON invalide de %s", response.url)
            photos, jeton = [], None
        vues = {(p["url"], p["largeur"]) for p in item["photos"]}
        item["photos"] += [p for p in photos if (p["url"], p["largeur"]) not in vues]
        if jeton:
            yield self.controle(response.url, jeton)
        yield item

    def api_en_echec(self, failure):
        """L'API n'a pas repondu : on garde l'annonce avec ses photos de la page."""
        item = failure.request.cb_kwargs["item"]
        self.logger.warning("API photos en echec pour %s : %s", item.get("url"), failure.value)
        yield item

    # ------------------------------------------------------------ utilitaires
    def controle(self, url, jeton):
        return {
            "type": "controle",
            "chemin": chemin_qs(url),
            "jeton": jeton,
            "jour": date.today().isoformat(),
            "source": "scrapy",
        }
