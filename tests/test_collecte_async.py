"""Tests de la collecte asynchrone (étapes 8 et 10) : ils tournent SANS le site."""
import asyncio

import httpx2
import pytest

from vigie.base import ouvrir_base
from vigie.collecte import AdresseInterdite
from vigie.collecte_async import CollecteurAsync, sources_vigie
from vigie.config import Config

ROBOTS = "User-agent: *\nDisallow: /recherche\nCrawl-delay: 1\n"
CONFIG = Config(groupe="G00", url_wouri="http://wouri.test",
                mot_de_passe="x", contact="test@exemple.cm")


class FausseHorloge:
    """Le temps n'avance que quand le code « dort » : pas de vraie attente."""

    def __init__(self):
        self.t = 1000.0

    def maintenant(self):
        return self.t

    async def dormir(self, secondes):
        self.t += secondes
        await asyncio.sleep(0)       # laisse les autres tâches avancer


def fabriquer(faux_site, horloge):
    return CollecteurAsync(sources_vigie(CONFIG), ouvrir_base(":memory:"),
                           transport=httpx2.MockTransport(faux_site),
                           horloge=horloge.maintenant, dormir=horloge.dormir)


def test_adresse_interdite_jamais_demandee():
    horloge = FausseHorloge()
    recues = []

    def faux_site(requete):
        recues.append(requete.url.path)
        if requete.url.path == "/robots.txt":
            return httpx2.Response(200, text=ROBOTS)
        return httpx2.Response(200)

    async def scenario():
        collecteur = fabriquer(faux_site, horloge)
        with pytest.raises(AdresseInterdite):
            await collecteur.get("wouri", "/recherche?q=livre")
        await collecteur.fermer()

    asyncio.run(scenario())
    assert recues == ["/robots.txt"]


def test_429_retarde_la_requete_suivante_du_delai_indique():
    horloge = FausseHorloge()
    recues = []
    reponses_a = [httpx2.Response(429, headers={"Retry-After": "30"})]

    def faux_site(requete):
        recues.append((requete.url.path, horloge.maintenant()))
        if requete.url.path == "/robots.txt":
            return httpx2.Response(200, text=ROBOTS)
        if requete.url.path == "/a" and reponses_a:
            return reponses_a.pop(0)
        return httpx2.Response(200)

    async def scenario():
        collecteur = fabriquer(faux_site, horloge)
        await collecteur.get("wouri", "/a")
        await collecteur.fermer()

    asyncio.run(scenario())
    (_, t_robots), (_, t_429), (_, t_suivante) = recues
    assert t_suivante - t_429 >= 30


def test_commons_au_plus_trois_requetes_simultanees():
    horloge = FausseHorloge()
    en_cours = 0
    maximum = 0

    async def faux_site_lent(requete):
        nonlocal en_cours, maximum
        en_cours += 1
        maximum = max(maximum, en_cours)
        await asyncio.sleep(0.01)    # la réponse met un peu de temps à arriver
        en_cours -= 1
        return httpx2.Response(200, json={})

    async def scenario():
        collecteur = fabriquer(faux_site_lent, horloge)
        taches = []
        for numero in range(10):
            taches.append(collecteur.get("commons", f"/w/api.php?n={numero}"))
        await asyncio.gather(*taches)
        await collecteur.fermer()

    asyncio.run(scenario())
    assert maximum == 3


def test_user_agent_commons_conforme():
    user_agent = sources_vigie(CONFIG)["commons"].user_agent
    assert "VigieWouri/1.0" in user_agent      # nom de l'outil
    assert "test@exemple.cm" in user_agent     # moyen de contact
    assert "httpx2/" in user_agent             # bibliothèque utilisée