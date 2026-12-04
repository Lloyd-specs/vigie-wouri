"""Tests de la mission 1 : ils tournent SANS le site (faux serveur + fausse horloge)."""
import httpx2
import pytest

from vigie.base import ouvrir_base
from vigie.collecte import AdresseInterdite, CollecteurWouri
from vigie.config import Config

ROBOTS = "User-agent: *\nDisallow: /recherche\nCrawl-delay: 1\n"


class FausseHorloge:
    """Une horloge qui n'avance que quand le code « dort » : pas de vraie attente."""

    def __init__(self):
        self.t = 1000.0

    def maintenant(self):
        return self.t

    def dormir(self, secondes):
        self.t += secondes


def fabriquer(reponses_prevues):
    """Crée un collecteur branché sur un faux site, et la liste des requêtes reçues."""
    horloge = FausseHorloge()
    recues = []                                   # liste de (chemin, instant)

    def faux_site(requete):
        chemin = requete.url.path
        recues.append((chemin, horloge.maintenant()))
        if chemin == "/robots.txt":
            return httpx2.Response(200, text=ROBOTS)
        if reponses_prevues.get(chemin):          # une réponse spéciale prévue ?
            return reponses_prevues[chemin].pop(0)
        return httpx2.Response(200, text="ok")    # sinon : tout va bien

    config = Config(groupe="G00", url_wouri="http://wouri.test",
                    mot_de_passe="x", contact="test@exemple.cm")
    collecteur = CollecteurWouri(config, ouvrir_base(":memory:"),
                                 transport=httpx2.MockTransport(faux_site),
                                 horloge=horloge.maintenant, dormir=horloge.dormir)
    return collecteur, recues


# ----- Test exigé n° 1 -----
def test_adresse_interdite_jamais_demandee():
    collecteur, recues = fabriquer({})
    with pytest.raises(AdresseInterdite):
        collecteur.get("/recherche?q=livre")
    chemins = [chemin for chemin, instant in recues]
    assert chemins == ["/robots.txt"]       # le site n'a reçu QUE robots.txt


# ----- Test exigé n° 2 -----
def test_429_retarde_la_requete_suivante_du_delai_indique():
    collecteur, recues = fabriquer({
        "/a": [httpx2.Response(429, headers={"Retry-After": "30"})],
    })
    collecteur.get("/a")
    # Le site a reçu : robots.txt, puis /a (réponse 429), puis /a de nouveau
    (_, t_robots), (_, t_429), (_, t_suivante) = recues
    assert t_suivante - t_429 >= 30


# ----- Tests en plus -----
def test_sans_retry_after_on_attend_au_moins_5_secondes():
    collecteur, recues = fabriquer({"/a": [httpx2.Response(429)]})
    collecteur.get("/a")
    (_, t_robots), (_, t_429), (_, t_suivante) = recues
    assert t_suivante - t_429 >= 5


def test_crawl_delay_d_une_seconde_entre_deux_pages():
    collecteur, recues = fabriquer({})
    collecteur.get("/page1")
    collecteur.get("/page2")
    instants = [instant for chemin, instant in recues]
    ecarts = [b - a for a, b in zip(instants, instants[1:])]
    assert all(ecart >= 1 for ecart in ecarts)