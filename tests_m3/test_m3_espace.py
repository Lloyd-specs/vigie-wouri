"""Mission 3 : outils de l'espace partenaire et de la lecture des fiches, sans réseau."""
import json
from pathlib import Path

import pytest

from mission3 import base as B
from mission3.captures import _champ_pointe, nom_de_fichier
from mission3.espace import _cherche_cle, _est_api_stats

FIXTURE_STATS = Path(__file__).parent / "fixtures" / "statistiques.json"


def test_cle_dans_le_jsonld_sous_toutes_ses_formes():
    assert _champ_pointe({"@type": "Book", "sku": "R1"}, "sku") == "R1"
    assert _champ_pointe({"offers": {"sku": 7}}, "offers.sku") == 7
    assert _champ_pointe([{"@type": "BreadcrumbList"}, {"sku": "R2"}], "sku") == "R2"
    assert _champ_pointe({"@graph": [{"name": "x"}, {"sku": "R3"}]}, "sku") == "R3"
    assert _champ_pointe({"name": "x"}, "sku") is None


def test_nom_de_fichier_sans_caractere_dangereux():
    assert nom_de_fichier("REF/12 ../x") == "REF_12_.._x"
    assert nom_de_fichier("") == "sans_cle"


def test_jeton_trouve_ou_qu_il_soit():
    assert _cherche_cle({"meta": {"jeton": "T1"}, "data": []}, "jeton") == "T1"
    assert _cherche_cle([{"a": 1}, {"jeton": "T2"}], "jeton") == "T2"
    assert _cherche_cle({"a": 1}, "jeton") is None


def test_reconnait_l_url_de_l_api():
    assert _est_api_stats("http://127.0.0.1:8000/espace/api/statistiques?periode=30j")
    assert not _est_api_stats("http://127.0.0.1:8000/espace/api/statistiques-old")


@pytest.mark.skipif(not FIXTURE_STATS.exists(), reason="enregistrer une réponse réelle dans tests/fixtures/statistiques.json")
def test_reponse_reelle_enregistree(tmp_path):
    donnees = json.loads(FIXTURE_STATS.read_text(encoding="utf-8"))
    db = B.ouvrir(tmp_path / "v.db")
    n = B.enregistrer_statistiques(db, "2026-11-30", donnees, "2026-11-30T06:31:00+01:00")
    assert n > 0
    assert B.enregistrer_statistiques(db, "2026-11-30", donnees, "2026-11-30T07:00:00+01:00") == n
    assert db.execute("SELECT COUNT(*) FROM statistiques").fetchone()[0] == n + 1
