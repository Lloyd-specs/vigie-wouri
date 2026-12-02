import sqlite3
from datetime import datetime, timezone


class VigieStorage:
    """Acces a la base SQLite de la Vigie (tables imposees : requetes, photos,
    controles, captures, verifications + annonces)."""

    def __init__(self, chemin_db: str = "vigie.db"):
        self.conn = sqlite3.connect(chemin_db)
        self._creer_tables()

    def _creer_tables(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS requetes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT,
                url TEXT,
                statut INTEGER,
                octets INTEGER,
                duree_ms REAL,
                date TEXT
            );

            CREATE TABLE IF NOT EXISTS annonces (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reference TEXT NOT NULL,
                titre TEXT NOT NULL,
                auteur TEXT NOT NULL,
                isbn TEXT,
                partenaire TEXT NOT NULL,
                prix REAL NOT NULL,
                etat TEXT NOT NULL,
                date_collecte TEXT NOT NULL,
                jour_collecte TEXT NOT NULL,
                UNIQUE (reference, jour_collecte)
            );

            CREATE TABLE IF NOT EXISTS photos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                annonce TEXT,
                url TEXT,
                largeur INTEGER,
                UNIQUE (annonce, url, largeur)
            );

            CREATE TABLE IF NOT EXISTS controles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chemin TEXT,
                jeton TEXT,
                jour TEXT,
                source TEXT,
                UNIQUE (chemin, jour, source)
            );
            """
        )
        self.conn.commit()

    def enregistrer_annonce(self, annonce) -> bool:
        """Insere l'annonce et ses photos. Retourne True si c'est une nouvelle
        ligne, False si (reference, jour) existait deja (pas de doublon)."""
        cur = self.conn.execute(
            """INSERT OR IGNORE INTO annonces
               (reference, titre, auteur, isbn, partenaire, prix, etat,
                date_collecte, jour_collecte)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                annonce.reference, annonce.titre, annonce.auteur, annonce.isbn,
                annonce.partenaire, annonce.prix, annonce.etat,
                annonce.date_collecte, annonce.jour_collecte,
            ),
        )
        nouvelle = cur.rowcount == 1
        for p in annonce.photos:
            self.conn.execute(
                "INSERT OR IGNORE INTO photos (annonce, url, largeur) VALUES (?, ?, ?)",
                (annonce.reference, p.url, p.largeur),
            )
        self.conn.commit()
        return nouvelle

    def enregistrer_controle(self, controle) -> None:
        self.conn.execute(
            "INSERT OR IGNORE INTO controles (chemin, jeton, jour, source) VALUES (?, ?, ?, ?)",
            (controle.chemin, controle.jeton, controle.jour, controle.source),
        )
        self.conn.commit()

    def enregistrer_requete(self, source, url, statut, octets, duree_ms) -> None:
        self.conn.execute(
            "INSERT INTO requetes (source, url, statut, octets, duree_ms, date) VALUES (?, ?, ?, ?, ?, ?)",
            (source, url, statut, octets, duree_ms,
             datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")),
        )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()
