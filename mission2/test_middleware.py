"""Tests du pont Scrapy -> module de collecte de la Mission 1 (regle 4).
Un faux collecteur remplace le vrai : aucun site, aucun reseau.
Necessite scrapy et httpx2 installes (comme le reste du projet)."""
import pytest
from scrapy.exceptions import IgnoreRequest
from scrapy.http import HtmlResponse, Request, TextResponse

from wouri_scraper.middlewares import CollecteMiddleware, chemin_requete, convertir_reponse
from vigie.collecte import AdresseInterdite


class FausseReponse:
    def __init__(self, status_code=200, contenu=b"", type_contenu="text/html; charset=utf-8", extra=None):
        self.status_code = status_code
        self.content = contenu
        self.headers = {"Content-Type": type_contenu, **(extra or {})}


class FauxCollecteur:
    def __init__(self, interdits=()):
        self.appels, self.interdits, self.ferme = [], set(interdits), False

    def get(self, chemin):
        self.appels.append(chemin)
        if chemin in self.interdits:
            raise AdresseInterdite(chemin)
        return FausseReponse(contenu="<html><body>Bonjour é</body></html>".encode("utf-8"))

    def fermer(self):
        self.ferme = True


def middleware(collecteur):
    return CollecteMiddleware(collecteur, "127.0.0.1:8000")


def test_chemin_garde_les_parametres():
    assert chemin_requete("http://127.0.0.1:8000/annonces/?page=2") == "/annonces/?page=2"
    assert chemin_requete("http://127.0.0.1:8000/annonce/x") == "/annonce/x"


def test_la_requete_passe_par_le_collecteur():
    faux = FauxCollecteur()
    requete = Request("http://127.0.0.1:8000/annonces/?page=3")
    reponse = middleware(faux).process_request(requete)
    assert faux.appels == ["/annonces/?page=3"]
    assert isinstance(reponse, HtmlResponse) and reponse.status == 200
    assert "Bonjour é" in reponse.text


def test_adresse_interdite_jamais_demandee_a_scrapy():
    faux = FauxCollecteur(interdits={"/recherche?q=x"})
    with pytest.raises(IgnoreRequest):
        middleware(faux).process_request(Request("http://127.0.0.1:8000/recherche?q=x"))


def test_autre_site_ignore_sans_appel():
    faux = FauxCollecteur()
    with pytest.raises(IgnoreRequest):
        middleware(faux).process_request(Request("http://exemple.org/"))
    assert faux.appels == []


def test_json_et_entetes_de_compression_retires():
    requete = Request("http://127.0.0.1:8000/api/annonces/A0001/photos")
    brute = FausseReponse(contenu=b'{"photos": []}', type_contenu="application/json",
                          extra={"Content-Encoding": "gzip", "Content-Length": "999"})
    reponse = convertir_reponse(requete, brute)
    assert isinstance(reponse, TextResponse) and not isinstance(reponse, HtmlResponse)
    assert reponse.json() == {"photos": []}
    assert b"content-encoding" not in {k.lower() for k in reponse.headers.keys()}


def test_le_collecteur_est_ferme_a_la_fin():
    faux = FauxCollecteur()
    middleware(faux).spider_closed()
    assert faux.ferme
