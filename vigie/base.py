"""Base de données SQLite de la Vigie (mission 1 : table requetes)."""
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

# La commande SQL qui crée la table (si elle n'existe pas déjà)
SCHEMA = """
CREATE TABLE IF NOT EXISTS requetes (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    source    TEXT    NOT NULL,
    url       TEXT    NOT NULL,
    statut    INTEGER,
    octets    INTEGER NOT NULL,
    duree_ms  REAL    NOT NULL,
    date      TEXT    NOT NULL
);
"""


def ouvrir_base(chemin):
    """Ouvre (ou crée) la base et s'assure que la table existe."""
    if str(chemin) != ":memory:":
        Path(chemin).parent.mkdir(parents=True, exist_ok=True)  # crée le dossier si besoin
    connexion = sqlite3.connect(chemin)
    connexion.executescript(SCHEMA)
    return connexion


if __name__ == "__main__":
    # Petit essai : on ajoute une fausse requête, puis on relit toute la table
    base = ouvrir_base("donnees/vigie.sqlite")
    maintenant = datetime.now(timezone.utc).isoformat(timespec="seconds")
    base.execute(
        "INSERT INTO requetes (source, url, statut, octets, duree_ms, date) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        ("essai", "http://exemple.test/page", 200, 1234, 12.5, maintenant),
    )
    base.commit()

    for ligne in base.execute("SELECT * FROM requetes"):
        print(ligne)