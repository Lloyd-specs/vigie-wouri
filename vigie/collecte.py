"""Module de collecte responsable (mission 1)."""
import time
from datetime import datetime, timezone
from urllib.robotparser import RobotFileParser

import httpx2

from vigie.base import ouvrir_base
from vigie.config import charger_config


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


class CollecteurWouri:
    """Envoie des requêtes au site Wouri en respectant son robots.txt."""

    def __init__(self, config, base):
        self.config = config
        self.base = base
        self.client = httpx2.Client()
        self.user_agent = f"VigieWouri/1.0 (+{config.groupe}; {config.contact})"
        self.robots = None             # pas encore lu
        self.delai = 0.0               # Crawl-delay, en secondes
        self.derniere_requete = 0.0    # heure de la dernière requête

    def get(self, chemin):
        """Demande une page, après avoir vérifié qu'elle est autorisée."""
        url = self.config.url_wouri + chemin
        if self.robots is None:        # 1re requête : on lit d'abord robots.txt
            self._charger_robots()
        if not self.robots.can_fetch(self.user_agent, url):
            raise AdresseInterdite(url)  # on s'arrête AVANT d'envoyer quoi que ce soit
        return self._envoyer(url)

    def _charger_robots(self):
        """Télécharge et lit robots.txt, puis retient le Crawl-delay."""
        reponse = self._envoyer(self.config.url_wouri + "/robots.txt")
        self.robots = RobotFileParser()
        if reponse.status_code == 200:
            self.robots.parse(reponse.text.splitlines())
        elif reponse.status_code in (401, 403):
            self.robots.disallow_all = True    # accès refusé : par prudence, rien
        else:
            self.robots.allow_all = True       # pas de robots.txt : pas de règle
        delai = self.robots.crawl_delay(self.user_agent)
        if delai:
            self.delai = float(delai)

    def _envoyer(self, url):
        """Attend le délai si besoin, envoie la requête et la journalise."""
        attente = self.derniere_requete + self.delai - time.monotonic()
        if attente > 0:
            time.sleep(attente)
        self.derniere_requete = time.monotonic()

        debut = time.perf_counter()
        reponse = self.client.get(url, headers={"User-Agent": self.user_agent})
        duree_ms = (time.perf_counter() - debut) * 1000
        journaliser(self.base, "wouri", url, reponse.status_code,
                    len(reponse.content), duree_ms)
        return reponse

    def fermer(self):
        self.client.close()


if __name__ == "__main__":
    config = charger_config()
    base = ouvrir_base("donnees/vigie.sqlite")
    collecteur = CollecteurWouri(config, base)

    # 1. Une adresse interdite : elle doit être refusée sans être demandée
    try:
        collecteur.get("/recherche?q=livre")
    except AdresseInterdite as erreur:
        print("Refusée par robots.txt :", erreur)

    # 2. Trois pages autorisées : elles doivent être espacées d'environ 1 seconde
    for numero in range(1, 4):
        reponse = collecteur.get(f"/annonces/?page={numero}")
        print(time.strftime("%H:%M:%S"), "page", numero, "statut", reponse.status_code)

    collecteur.fermer()
    print("Crawl-delay appliqué :", collecteur.delai, "s")