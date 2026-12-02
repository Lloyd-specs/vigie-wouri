import os
from datetime import date
from urllib.parse import urldefrag, urlsplit

import scrapy
from scrapy.http import TextResponse

from wouri_scraper import parseur


class AnnoncesSpider(scrapy.Spider):
    """Parcourt /annonces/ (pagination), les fiches /annonce/... et les
    pages partenaires, et produit des items 'annonce' et 'controle'."""

    name = "annonces"

    def __init__(self, base_url=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        base = (base_url or os.environ.get("WOURI_URL") or "http://127.0.0.1:8000").rstrip("/")
        self.hote = urlsplit(base).netloc
        self.start_urls = [f"{base}/annonces/", f"{base}/partenaires/"]

    def parse(self, response):
        if not isinstance(response, TextResponse):
            return
        chemin = urlsplit(response.url).path
        page = parseur.analyser(response.text)

        # Jeton de controle : present sur chaque page
        if page.jeton:
            yield {
                "type": "controle",
                "chemin": chemin,
                "jeton": page.jeton,
                "jour": date.today().isoformat(),
                "source": "scrapy",
            }

        # Fiche d'annonce : donnees du bloc JSON-LD + photos du srcset
        if parseur.est_fiche(chemin):
            champs = parseur.extraire_annonce(page, response.url)
            if champs is None:
                self.logger.warning("Aucun JSON-LD exploitable sur %s", response.url)
            else:
                manquants = [k for k in ("titre", "reference", "prix") if champs.get(k) is None]
                if manquants:
                    self.logger.warning(
                        "Champs manquants %s sur %s (cles JSON-LD : %s)",
                        manquants, response.url, parseur.cles_ld(page),
                    )
                champs["photos"] = parseur.photos_page(page, response.url)
                yield {"type": "annonce", "url": response.url, **champs}

        # Suite du parcours : pagination, fiches, partenaires (memes site, chemins autorises)
        for href, _texte, _rel in page.liens:
            url, _ = urldefrag(response.urljoin(href))
            parties = urlsplit(url)
            if parties.netloc == self.hote and parseur.chemin_autorise(parties.path):
                yield response.follow(url, callback=self.parse)
