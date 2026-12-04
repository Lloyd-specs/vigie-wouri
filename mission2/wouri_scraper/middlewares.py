"""Regle 4 du sujet : toutes les requetes passent par le module de collecte de la
Mission 1 (vigie/collecte.py).

Ce middleware intercepte chaque requete de Scrapy et la confie a
CollecteurWouri.get(chemin) : c'est lui qui lit robots.txt, applique le
Crawl-delay, gere les 429/503 (Retry-After) et ecrit dans la table `requetes`.
Scrapy ne telecharge donc rien lui-meme : il recoit la reponse du module de Yvan.

Le collecteur est synchrone : un appel bloque jusqu'a la reponse (pauses
comprises). C'est voulu, on collecte une requete a la fois (CONCURRENT_REQUESTS = 1).
"""
import sys
from pathlib import Path
from urllib.parse import urlsplit

RACINE = Path(__file__).resolve().parents[2]      # racine du depot : contient vigie/
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

from scrapy import signals
from scrapy.exceptions import IgnoreRequest
from scrapy.http import Headers, HtmlResponse, Response, TextResponse

from vigie.base import ouvrir_base
from vigie.collecte import AdresseInterdite, CollecteurWouri
from vigie.config import charger_config

# httpx a deja decompresse le corps : on retire ces en-tetes pour que Scrapy
# ne tente pas de le decompresser une deuxieme fois.
ENTETES_A_RETIRER = {"content-encoding", "content-length", "transfer-encoding"}


def chemin_requete(url):
    """Chemin + parametres (/annonces/?page=2), ce que attend CollecteurWouri.get."""
    p = urlsplit(url)
    return p.path + (f"?{p.query}" if p.query else "")


def convertir_reponse(request, reponse):
    """Reponse httpx2 -> reponse Scrapy (HtmlResponse, TextResponse ou Response)."""
    entetes = {k: v for k, v in reponse.headers.items() if k.lower() not in ENTETES_A_RETIRER}
    type_contenu = next((v for k, v in entetes.items() if k.lower() == "content-type"), "").lower()
    if "html" in type_contenu:
        classe = HtmlResponse
    elif any(m in type_contenu for m in ("json", "text", "xml")):
        classe = TextResponse
    else:
        classe = Response
    return classe(
        url=request.url,
        status=reponse.status_code,
        headers=Headers(entetes),
        body=reponse.content,
        request=request,
    )


class CollecteMiddleware:
    def __init__(self, collecteur, hote):
        self.collecteur = collecteur
        self.hote = hote

    @classmethod
    def from_crawler(cls, crawler):
        config = charger_config()                              # .env commun
        base = ouvrir_base(crawler.settings.get("VIGIE_DB"))   # base commune (table requetes)
        collecteur = CollecteurWouri(config, base)
        middleware = cls(collecteur, urlsplit(config.url_wouri).netloc)
        crawler.signals.connect(middleware.spider_closed, signal=signals.spider_closed)
        return middleware

    def process_request(self, request, spider=None):
        if urlsplit(request.url).netloc != self.hote:
            raise IgnoreRequest(f"hors du site Wouri : {request.url}")
        try:
            reponse = self.collecteur.get(chemin_requete(request.url))
        except AdresseInterdite as exc:
            raise IgnoreRequest(f"interdit par robots.txt : {exc}")
        return convertir_reponse(request, reponse)   # court-circuite le telechargeur de Scrapy

    def spider_closed(self, spider=None):
        self.collecteur.fermer()
