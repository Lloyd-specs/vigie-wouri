"""Module de collecte asynchrone (mission 1, étapes 8 et 10).

Mêmes règles de politesse que CollecteurWouri, avec trois nouveautés :
  - plusieurs requêtes peuvent partir en parallèle (asyncio) ;
  - chaque source a sa propre limite de requêtes simultanées (sémaphore) ;
  - deux sources : le site Wouri et Wikimedia Commons.

Le téléchargeur d'images de la mission 4 passe par ce module.
"""
import asyncio
import time
from contextlib import asynccontextmanager
from urllib.robotparser import RobotFileParser

import httpx2

from vigie.base import ouvrir_base
from vigie.collecte import (ATTENTE_MIN, MAX_ESSAIS, STATUTS_A_REESSAYER,
                            AdresseInterdite, journaliser, lire_retry_after)
from vigie.config import charger_config


class Source:
    """Une source de données et ses règles de politesse."""

    def __init__(self, nom, racine, user_agent, max_simultanees,
                 delai=0.0, respecter_robots=False):
        self.nom = nom
        self.racine = racine
        self.user_agent = user_agent
        self.delai = delai                        # écart minimal entre deux départs (s)
        self.respecter_robots = respecter_robots
        self.semaphore = asyncio.Semaphore(max_simultanees)  # nombre de places
        self.verrou = asyncio.Lock()              # calcul de l'attente, une tâche à la fois
        self.verrou_robots = asyncio.Lock()       # robots.txt lu une seule fois
        self.robots = None
        self.derniere_requete = 0.0
        self.pause_jusqua = 0.0


def sources_vigie(config):
    """Les deux sources de la Vigie, réglées comme le demande le sujet."""
    return {
        "wouri": Source(
            "wouri", config.url_wouri,
            f"VigieWouri/1.0 (+{config.groupe}; {config.contact})",
            max_simultanees=2, respecter_robots=True,
        ),
        # Politique de Wikimedia : nom de l'outil, moyen de contact, bibliothèque.
        # Pas de robots.txt ici : il vise les robots d'indexation, pas l'API.
        "commons": Source(
            "commons", "https://commons.wikimedia.org",
            f"VigieWouri/1.0 (TP KEYCE, groupe {config.groupe}; {config.contact}) "
            f"httpx2/{httpx2.__version__}",
            max_simultanees=3, delai=0.2,     # au plus 3 requêtes simultanées
        ),
    }


class CollecteurAsync:
    """Envoie des requêtes asynchrones aux sources, en respectant leurs règles."""

    def __init__(self, sources, base, transport=None,
                 horloge=time.monotonic, dormir=asyncio.sleep):
        self.sources = sources
        self.base = base
        self.client = httpx2.AsyncClient(transport=transport, timeout=30,
                                         follow_redirects=True)
        self.horloge = horloge
        self.dormir = dormir

    async def get(self, nom_source, url, headers=None):
        """Requête complète : le contenu est lu en entier (pages, JSON)."""
        async with self.flux(nom_source, url, headers) as reponse:
            await reponse.aread()
        return reponse

    @asynccontextmanager
    async def flux(self, nom_source, url, headers=None):
        """Requête en flux : le contenu arrive par morceaux (images, mission 4).

            async with collecteur.flux("wouri", url) as reponse:
                async for morceau in reponse.aiter_bytes():
                    fichier.write(morceau)
        """
        source = self.sources[nom_source]
        if url.startswith("/"):
            url = source.racine + url
        if source.respecter_robots:
            await self._verifier_robots(source, url)     # lève AdresseInterdite
        async with self._envoyer(source, url, headers) as reponse:
            yield reponse

    async def fermer(self):
        await self.client.aclose()

    # ---------- robots.txt ----------
    async def _verifier_robots(self, source, url):
        async with source.verrou_robots:
            if source.robots is None:
                await self._charger_robots(source)
        if not source.robots.can_fetch(source.user_agent, url):
            raise AdresseInterdite(url)

    async def _charger_robots(self, source):
        async with self._envoyer(source, source.racine + "/robots.txt") as reponse:
            texte = (await reponse.aread()).decode("utf-8", errors="replace")
        robots = RobotFileParser()
        if reponse.status_code == 200:
            robots.parse(texte.splitlines())
        elif reponse.status_code in (401, 403):
            robots.disallow_all = True
        else:
            robots.allow_all = True
        delai = robots.crawl_delay(source.user_agent)
        if delai:
            source.delai = max(source.delai, float(delai))
        source.robots = robots

    # ---------- envoi, limite de simultanéité, 429/503 ----------
    @asynccontextmanager
    async def _envoyer(self, source, url, headers=None):
        entetes = {"User-Agent": source.user_agent, **(headers or {})}
        for essai in range(1, MAX_ESSAIS + 1):
            async with source.semaphore:              # attend une place libre
                await self._attendre_son_tour(source)
                debut = time.perf_counter()
                requete = self.client.build_request("GET", url, headers=entetes)
                reponse = await self.client.send(requete, stream=True)

                if reponse.status_code in STATUTS_A_REESSAYER:
                    pause = lire_retry_after(reponse)
                    if pause is None:
                        pause = ATTENTE_MIN * 2 ** (essai - 1)
                    print(f"  {reponse.status_code} sur {url} : pause de {pause:.0f} s "
                          f"(essai {essai})")
                    source.pause_jusqua = self.horloge() + pause   # toute la source
                    if essai < MAX_ESSAIS:
                        await reponse.aread()
                        await reponse.aclose()
                        self._journaliser(source, url, reponse, debut)
                        continue

                try:
                    yield reponse
                finally:
                    await reponse.aclose()
                    self._journaliser(source, url, reponse, debut)
                return

    async def _attendre_son_tour(self, source):
        """Crawl-delay et pause, comme avant, mais une tâche à la fois (verrou)."""
        async with source.verrou:
            prochain = max(source.derniere_requete + source.delai, source.pause_jusqua)
            attente = prochain - self.horloge()
            if attente > 0:
                await self.dormir(attente)
            source.derniere_requete = self.horloge()

    def _journaliser(self, source, url, reponse, debut):
        try:
            octets = len(reponse.content)            # contenu lu en entier
        except httpx2.ResponseNotRead:
            octets = reponse.num_bytes_downloaded    # contenu lu par morceaux
        duree_ms = (time.perf_counter() - debut) * 1000
        journaliser(self.base, source.nom, url, reponse.status_code, octets, duree_ms)


async def demonstration():
    config = charger_config()
    base = ouvrir_base("donnees/vigie.sqlite")
    collecteur = CollecteurAsync(sources_vigie(config), base)

    # 1. Wouri : 13 pages lancées EN MÊME TEMPS. Le module les espace tout seul.
    debut = time.monotonic()

    async def une_page(numero):
        reponse = await collecteur.get("wouri", f"/annonces/?page={numero}")
        print(f"  +{time.monotonic() - debut:4.1f} s  page {numero:2}  statut {reponse.status_code}")

    print("Wouri : 13 pages lancées en parallèle")
    await asyncio.gather(*(une_page(n) for n in range(1, 14)))

    # 2. Commons : une vraie requête à l'API, avec le User-Agent conforme.
    print("\nCommons : 5 fichiers de la catégorie Douala")
    try:
        reponse = await collecteur.get(
            "commons",
            "/w/api.php?action=query&list=categorymembers&cmtitle=Category:Douala"
            "&cmtype=file&cmlimit=5&format=json",
        )
        if reponse.status_code != 200:
            print("  Commons a répondu", reponse.status_code)
        else:
            for membre in reponse.json()["query"]["categorymembers"]:
                print("  ", membre["title"])
    except (httpx2.HTTPError, ValueError, KeyError) as erreur:
        print("  Commons injoignable :", erreur)

    await collecteur.fermer()


if __name__ == "__main__":
    asyncio.run(demonstration())