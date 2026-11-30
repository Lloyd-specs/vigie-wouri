"""Module de collecte responsable (mission 1)."""
import email.utils
import time
from datetime import datetime, timezone
from urllib.robotparser import RobotFileParser

import httpx2

from vigie.base import ouvrir_base
from vigie.config import charger_config

# NOUVEAU : les réglages de la reprise après un refus
STATUTS_A_REESSAYER = (429, 503)   # « trop de requêtes » et « service indisponible »
ATTENTE_MIN = 5.0                  # exigence du sujet : au moins 5 s sans Retry-After
MAX_ESSAIS = 4                     # on abandonne après 4 tentatives


class AdresseInterdite(Exception):
    """L'adresse est interdite par le robots.txt : elle n'est jamais demandée."""


def journaliser(base, source, url, statut, octets, duree_ms):
    """Enregistre une requête dans la table requetes."""
    base.execute(
        "INSERT INTO requetes (source, url, statut, octets, duree_ms, date) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (source, url, statut, octets, round(duree_ms, 1),
         datetime.now(timezone.utc).isoformat(timespec="seconds")),
    )
    base.commit()


def lire_retry_after(reponse):
    """NOUVEAU : renvoie l'attente demandée par Retry-After (en secondes), ou None."""
    valeur = reponse.headers.get("Retry-After")
    if not valeur:
        return None
    valeur = valeur.strip()
    if valeur.isdigit():                       # forme 1 : un nombre de secondes
        return float(valeur)
    try:                                       # forme 2 : une date HTTP
        date = email.utils.parsedate_to_datetime(valeur)
    except (TypeError, ValueError):
        return None
    return max(0.0, (date - datetime.now(timezone.utc)).total_seconds())


class CollecteurWouri:
    """Envoie des requêtes au site Wouri en respectant son robots.txt et ses limites."""

    def __init__(self, config, base):
        self.config = config
        self.base = base
        self.client = httpx2.Client()
        self.user_agent = f"VigieWouri/1.0 (+{config.groupe}; {config.contact})"
        self.robots = None             # pas encore lu
        self.delai = 0.0               # Crawl-delay, en secondes
        self.derniere_requete = 0.0    # heure de la dernière requête
        self.pause_jusqua = 0.0        # NOUVEAU : aucune requête avant cette heure

    def get(self, chemin):
        """Demande une page, après avoir vérifié qu'elle est autorisée."""
        url = self.config.url_wouri + chemin
        if self.robots is None:
            self._charger_robots()
        if not self.robots.can_fetch(self.user_agent, url):
            raise AdresseInterdite(url)
        return self._envoyer(url)

    def _charger_robots(self):
        """Télécharge et lit robots.txt, puis retient le Crawl-delay."""
        reponse = self._envoyer(self.config.url_wouri + "/robots.txt")
        self.robots = RobotFileParser()
        if reponse.status_code == 200:
            self.robots.parse(reponse.text.splitlines())
        elif reponse.status_code in (401, 403):
            self.robots.disallow_all = True
        else:
            self.robots.allow_all = True
        delai = self.robots.crawl_delay(self.user_agent)
        if delai:
            self.delai = float(delai)

    def _envoyer(self, url):
        """NOUVEAU : en cas de 429/503, met le site en pause puis réessaie."""
        for essai in range(1, MAX_ESSAIS + 1):
            self._attendre_son_tour()
            debut = time.perf_counter()
            reponse = self.client.get(url, headers={"User-Agent": self.user_agent})
            duree_ms = (time.perf_counter() - debut) * 1000
            journaliser(self.base, "wouri", url, reponse.status_code,
                        len(reponse.content), duree_ms)

            if reponse.status_code not in STATUTS_A_REESSAYER:
                return reponse                        # cas normal

            pause = lire_retry_after(reponse)
            if pause is None:
                pause = ATTENTE_MIN * 2 ** (essai - 1)   # 5 s, puis 10, puis 20...
            print(f"  {reponse.status_code} sur {url} : pause de {pause:.0f} s (essai {essai})")
            self.pause_jusqua = time.monotonic() + pause  # TOUT le site est en pause
        return reponse   # après MAX_ESSAIS refus, on rend la dernière réponse

    def _attendre_son_tour(self):
        """NOUVEAU : attend à la fois le Crawl-delay et la fin d'une pause."""
        prochain = max(self.derniere_requete + self.delai, self.pause_jusqua)
        attente = prochain - time.monotonic()
        if attente > 0:
            time.sleep(attente)
        self.derniere_requete = time.monotonic()

    def fermer(self):
        self.client.close()


if __name__ == "__main__":
    config = charger_config()
    base = ouvrir_base("donnees/vigie.sqlite")
    collecteur = CollecteurWouri(config, base)
    collecteur.get("/")            # lit robots.txt (Crawl-delay = 1 s)

    # EXPÉRIENCE : on supprime le Crawl-delay pour imiter un robot trop rapide,
    # et provoquer volontairement des 429. Le module doit les gérer tout seul.
    collecteur.delai = 0
    for numero in range(1, 14):
        reponse = collecteur.get(f"/annonces/?page={numero}")
        print(time.strftime("%H:%M:%S"), "page", numero, "statut", reponse.status_code)
    collecteur.fermer()