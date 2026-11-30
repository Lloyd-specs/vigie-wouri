"""Mission 3 : tables captures, photos, controles, statistiques ; pas de doublon le même jour."""
import sqlite3

import pytest

from mission3 import base as B
from mission3 import reglages as R


@pytest.fixture
def db(tmp_path):
    connexion = B.ouvrir(tmp_path / "vigie.db")
    yield connexion
    connexion.close()


def test_colonnes_imposees(db):
    colonnes = [l[1] for l in db.execute("PRAGMA table_info(captures)")]
    assert colonnes == ["annonce", "chemin", "sha256", "date", "url", "navigateur"]


def test_deux_executions_le_meme_jour_une_seule_capture(db):
    for heure, sha in (("06:30:00", "aaa"), ("14:05:00", "bbb")):
        B.enregistrer_capture(db, "REF-1", "captures/2026-11-30/REF-1.png", sha,
                              f"2026-11-30T{heure}+01:00", "http://x/annonce/1", "chromium")
    B.enregistrer_capture(db, "REF-1", "captures/2026-12-01/REF-1.png", "ccc",
                          "2026-12-01T06:30:00+01:00", "http://x/annonce/1", "chromium")
    lignes = db.execute("SELECT substr(date,1,10), sha256 FROM captures ORDER BY date").fetchall()
    assert lignes == [("2026-11-30", "bbb"), ("2026-12-01", "ccc")]


def test_photos_sans_doublon(db):
    photos = [("http://x/i-400.jpg", 400), ("http://x/i-800.jpg", 800)]
    assert B.ajouter_photos(db, "REF-1", photos) == 2
    assert B.ajouter_photos(db, "REF-1", photos + [("http://x/i-1200.jpg", 1200)]) == 1
    assert db.execute("SELECT COUNT(*) FROM photos").fetchone()[0] == 3


def test_controles_sans_doublon(db):
    assert B.ajouter_controle(db, "/annonce/1", "TOK", "2026-11-30", "rendu")
    assert not B.ajouter_controle(db, "/annonce/1", "TOK", "2026-11-30", "rendu")
    assert B.ajouter_controle(db, "/annonce/1", "TOK", "2026-11-30", "html")   # autre source : gardé


def test_statistiques_remplacees_le_meme_jour(db):
    donnees = {"annonces": [{"ref": "A", "vues": 3}], "total": 3}
    B.enregistrer_statistiques(db, "2026-11-30", donnees, "2026-11-30T06:31:00+01:00")
    B.enregistrer_statistiques(db, "2026-11-30", donnees, "2026-11-30T14:00:00+01:00")
    lignes = dict(db.execute("SELECT chemin, valeur FROM statistiques"))
    assert lignes["annonces[0].vues"] == "3" and lignes["total"] == "3" and "$json" in lignes
    assert db.execute("SELECT COUNT(*) FROM statistiques").fetchone()[0] == 4


def test_aplatir():
    assert B.aplatir({"a": {"b": [1, "x"]}, "c": None}) == [("a.b[0]", "1"), ("a.b[1]", "x"), ("c", "null")]


def test_schema_incompatible_signale(tmp_path):
    chemin = tmp_path / "autre.db"
    with sqlite3.connect(chemin) as c:
        c.execute("CREATE TABLE captures(annonce TEXT, fichier TEXT)")
    with pytest.raises(RuntimeError, match="colonnes imposées"):
        B.ouvrir(chemin)


def test_fiches_de_la_derniere_collecte_de_b(db, monkeypatch):
    monkeypatch.setattr(R, "COL_ANNONCE_CLE", "reference")
    monkeypatch.setattr(R, "COL_ANNONCE_URL", "url")
    monkeypatch.setattr(R, "COL_ANNONCE_DATE", "date_collecte")
    db.execute("CREATE TABLE annonces(reference TEXT, url TEXT, date_collecte TEXT)")
    db.executemany("INSERT INTO annonces VALUES (?, ?, ?)", [
        ("A", "/annonce/a.html", "2026-11-30T06:30:00"), ("B", "/annonce/b.html", "2026-11-30T06:31:00"),
        ("VIEILLE", "/annonce/v.html", "2026-11-29T06:30:00")])
    assert B.lister_fiches_depuis_annonces(db) == [("A", "/annonce/a.html"), ("B", "/annonce/b.html")]
