"""Mission 3 : lecture de l'attribut srcset (toutes les tailles de chaque photo)."""
from mission3.galerie import parser_srcset

BASE = "http://127.0.0.1:8000/annonce/livre-12.html"


def test_trois_tailles_en_largeur():
    srcset = "/images/a-400.jpg 400w, /images/a-800.jpg 800w, /images/a-1200.jpg 1200w"
    assert parser_srcset(srcset, BASE) == [
        ("http://127.0.0.1:8000/images/a-400.jpg", 400),
        ("http://127.0.0.1:8000/images/a-800.jpg", 800),
        ("http://127.0.0.1:8000/images/a-1200.jpg", 1200),
    ]


def test_url_relative_a_la_page_et_espaces_irreguliers():
    assert parser_srcset("  ../images/b.jpg   400w ,  ../images/c.jpg 800w ", BASE) == [
        ("http://127.0.0.1:8000/images/b.jpg", 400),
        ("http://127.0.0.1:8000/images/c.jpg", 800),
    ]


def test_descripteur_x_ou_absent_donne_largeur_inconnue():
    assert parser_srcset("/i/a.jpg 1x, /i/b.jpg 2x", BASE) == [
        ("http://127.0.0.1:8000/i/a.jpg", None), ("http://127.0.0.1:8000/i/b.jpg", None)]
    assert parser_srcset("/i/seule.jpg", BASE) == [("http://127.0.0.1:8000/i/seule.jpg", None)]


def test_virgule_dans_une_url_ne_coupe_pas():
    assert parser_srcset("/img/a,b.jpg 400w, /img/c.jpg 800w", BASE)[0] == (
        "http://127.0.0.1:8000/img/a,b.jpg", 400)


def test_vide():
    assert parser_srcset("", BASE) == []
