"""Module de collecte responsable (mission 1)."""
import time
from datetime import datetime, timezone

import httpx2

from vigie.base import ouvrir_base
from vigie.config import charger_config


def journaliser(base, source, url, statut, octets, duree_ms):
    """Enregistre une requête dans la table requetes."""
    base.execute(
        "INSERT INTO requetes (source, url, statut, octets, duree_ms, date) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (source, url, statut, octets, round(duree_ms, 1),
         datetime.now(timezone.utc).isoformat(timespec="seconds")),
    )
    base.commit()


def get_wouri(client, base, config, chemin):
    """Demande une page au site Wouri avec le bon User-Agent, et journalise la requête."""
    url = config.url_wouri + chemin
    user_agent = f"VigieWouri/1.0 (+{config.groupe}; {config.contact})"

    debut = time.perf_counter()                     # on déclenche le chronomètre
    reponse = client.get(url, headers={"User-Agent": user_agent})
    duree_ms = (time.perf_counter() - debut) * 1000  # durée en millisecondes

    journaliser(base, "wouri", url, reponse.status_code, len(reponse.content), duree_ms)
    return reponse


if __name__ == "__main__":
    config = charger_config()
    base = ouvrir_base("donnees/vigie.sqlite")

    with httpx2.Client() as client:
        reponse = get_wouri(client, base, config, "/")

    print("Statut :", reponse.status_code)
    print("Taille :", len(reponse.content), "octets")
    print("User-Agent envoyé :", reponse.request.headers["User-Agent"])
    print("Dernière ligne de la table requetes :")
    print(base.execute("SELECT * FROM requetes ORDER BY id DESC LIMIT 1").fetchone())