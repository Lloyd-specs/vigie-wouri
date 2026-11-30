"""Accès SQLite de la Mission 3 : tables captures, photos, controles, statistiques.

Règles :
- noms et colonnes des tables imposées respectés à la lettre ;
- CREATE TABLE IF NOT EXISTS : le programme repart d'une base vide (soutenance) ;
- une 2e exécution le même jour ne crée aucun doublon.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from . import reglages as R

SCHEMA = {
    # Imposé : captures(annonce, chemin, sha256, date, url, navigateur)
    "captures": "CREATE TABLE IF NOT EXISTS captures(annonce TEXT NOT NULL, chemin TEXT NOT NULL,"
                " sha256 TEXT NOT NULL, date TEXT NOT NULL, url TEXT NOT NULL, navigateur TEXT NOT NULL)",
    # Imposé (créée par B) : photos(annonce, url, largeur)
    "photos": "CREATE TABLE IF NOT EXISTS photos(annonce TEXT, url TEXT, largeur INTEGER)",
    # Imposé (créée par B) : controles(chemin, jeton, jour, source)
    "controles": "CREATE TABLE IF NOT EXISTS controles(chemin TEXT, jeton TEXT, jour TEXT, source TEXT)",
    # Ajoutée par C (à annoncer au groupe) : statistiques de l'espace partenaire, JSON aplati
    "statistiques": "CREATE TABLE IF NOT EXISTS statistiques(jour TEXT NOT NULL, chemin TEXT NOT NULL,"
                    " valeur TEXT, collecte_le TEXT NOT NULL, PRIMARY KEY (jour, chemin))",
}
COLONNES_IMPOSEES = {
    "captures": {"annonce", "chemin", "sha256", "date", "url", "navigateur"},
    "photos": {"annonce", "url", "largeur"},
    "controles": {"chemin", "jeton", "jour", "source"},
}


def ouvrir(chemin: Path | str | None = None) -> sqlite3.Connection:
    chemin = Path(chemin or R.CHEMIN_BASE)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(chemin)
    db.execute("PRAGMA busy_timeout = 10000")  # B, D ou A peuvent écrire en même temps
    creer_tables(db)
    return db


def creer_tables(db: sqlite3.Connection) -> None:
    for sql in SCHEMA.values():
        db.execute(sql)
    db.execute("CREATE INDEX IF NOT EXISTS ix_captures_annonce ON captures(annonce)")
    for table, attendues in COLONNES_IMPOSEES.items():
        presentes = {ligne[1] for ligne in db.execute(f"PRAGMA table_info({table})")}
        manquantes = attendues - presentes
        if manquantes:
            raise RuntimeError(f"Table {table} sans les colonnes imposées {sorted(manquantes)}"
                               " : schéma à revoir avec le groupe")
    db.commit()


def enregistrer_capture(db, annonce: str, chemin: str, sha256: str, date_iso: str,
                        url: str, navigateur: str) -> None:
    """Une seule ligne par annonce et par jour : la dernière capture du jour remplace l'autre."""
    jour = date_iso[:10]
    db.execute("DELETE FROM captures WHERE annonce = ? AND substr(date, 1, 10) = ?", (annonce, jour))
    db.execute("INSERT INTO captures(annonce, chemin, sha256, date, url, navigateur)"
               " VALUES (?, ?, ?, ?, ?, ?)", (annonce, chemin, sha256, date_iso, url, navigateur))


def ajouter_photos(db, annonce: str, photos: list[tuple[str, int | None]]) -> int:
    """Ajoute les photos absentes de la table (celles que B a déjà vues ne sont pas doublées)."""
    ajoutees = 0
    for url, largeur in photos:
        cur = db.execute(
            "INSERT INTO photos(annonce, url, largeur) SELECT ?, ?, ?"
            " WHERE NOT EXISTS (SELECT 1 FROM photos WHERE annonce = ? AND url = ?)",
            (annonce, url, largeur, annonce, url))
        ajoutees += cur.rowcount
    return ajoutees


def ajouter_controle(db, chemin: str, jeton: str, jour: str, source: str) -> bool:
    cur = db.execute(
        "INSERT INTO controles(chemin, jeton, jour, source) SELECT ?, ?, ?, ?"
        " WHERE NOT EXISTS (SELECT 1 FROM controles WHERE chemin = ? AND jeton = ? AND jour = ? AND source = ?)",
        (chemin, jeton, jour, source, chemin, jeton, jour, source))
    return cur.rowcount == 1


def aplatir(donnees, prefixe: str = "") -> list[tuple[str, str]]:
    """{"a": {"b": [1, 2]}} -> [("a.b[0]", "1"), ("a.b[1]", "2")] : marche quelle que soit la forme du JSON."""
    lignes: list[tuple[str, str]] = []
    if isinstance(donnees, dict):
        for cle, val in donnees.items():
            lignes += aplatir(val, f"{prefixe}.{cle}" if prefixe else str(cle))
    elif isinstance(donnees, list):
        for i, val in enumerate(donnees):
            lignes += aplatir(val, f"{prefixe}[{i}]")
    else:
        lignes.append((prefixe or "$", json.dumps(donnees, ensure_ascii=False)
                       if not isinstance(donnees, str) else donnees))
    return lignes


def enregistrer_statistiques(db, jour: str, donnees, collecte_le: str) -> int:
    """Remplace les statistiques du jour : la réponse brute (chemin "$json") + une ligne par valeur."""
    db.execute("DELETE FROM statistiques WHERE jour = ?", (jour,))
    lignes = [("$json", json.dumps(donnees, ensure_ascii=False))] + aplatir(donnees)
    db.executemany("INSERT INTO statistiques(jour, chemin, valeur, collecte_le) VALUES (?, ?, ?, ?)",
                   [(jour, c, v, collecte_le) for c, v in lignes])
    return len(lignes) - 1


def lister_fiches_depuis_annonces(db) -> list[tuple[str, str]]:
    """(clé, url) de chaque annonce de la dernière collecte de B."""
    table, cle, url, date = R.TABLE_ANNONCES, R.COL_ANNONCE_CLE, R.COL_ANNONCE_URL, R.COL_ANNONCE_DATE
    existe = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
    if not existe:
        return []
    if date:
        sql = (f"SELECT DISTINCT {cle}, {url} FROM {table}"
               f" WHERE substr({date}, 1, 10) = (SELECT substr(MAX({date}), 1, 10) FROM {table})"
               f" ORDER BY {cle}")
    else:
        sql = f"SELECT DISTINCT {cle}, {url} FROM {table} ORDER BY {cle}"
    return [(str(k), u) for k, u in db.execute(sql)]
