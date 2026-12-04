"""Tests du parseur sur des pages REELLES du site (dossier fixtures/), sans Scrapy,
sans lxml et sans lancer le site : ils tournent partout, y compris sans reseau."""
import json
from pathlib import Path

from wouri_scraper import parseur

FIX = Path(__file__).parent / "fixtures"
URL_FICHE = "http://127.0.0.1:8000/annonce/le-fleuve-du-port-a0003"


def lire(nom):
    return (FIX / nom).read_text(encoding="utf-8")


def verite():
    return json.loads(lire("verite_fiche_3_photos.json"))


def test_jeton_de_controle():
    page = parseur.analyser(lire("fiche_3_photos.html"))
    assert page.jeton and len(page.jeton) == 16


def test_extraction_annonce_reelle():
    v = verite()
    a = v["annonce"]
    champs = parseur.extraire_annonce(parseur.analyser(lire("fiche_3_photos.html")), URL_FICHE)
    assert champs["titre"] == a["titre"]
    assert champs["auteur"] == a["auteur"]          # absent du JSON-LD : lu dans <p class="auteur">
    assert champs["isbn"] == a["isbn"]
    assert champs["partenaire"] == v["partenaire"]  # offers.seller.name
    assert int(champs["prix"]) == a["prix"]
    assert champs["etat"] == a["etat"]
    assert champs["reference"] == a["id"]


def test_photos_de_la_page_puis_de_l_api():
    v = verite()
    page = parseur.analyser(lire("fiche_3_photos.html"))
    sur_page = parseur.photos_page(page, URL_FICHE)
    assert [p["largeur"] for p in sur_page] == [400, 800, 1200]   # 1re photo seulement
    assert page.galerie_nb == 2
    assert parseur.url_api_photos(page) == f"/api/annonces/{v['annonce']['id']}/photos"
    de_l_api, jeton_api = parseur.photos_api(lire("api_photos_3.json"), "http://127.0.0.1:8000/api/x")
    assert len(de_l_api) == 6 and jeton_api            # 2 photos x 3 largeurs
    pids = {p["url"].rsplit("/", 1)[-1].rsplit("-", 1)[0] for p in sur_page + de_l_api}
    assert pids == set(v["photos"])


def test_liste_pagination_et_fiches():
    page = parseur.analyser(lire("liste_page_2.html"))
    textes = [t for _h, t, _r in page.liens]
    assert "Page suivante" in textes and "Page précédente" in textes
    fiches = [h for h, _t, _r in page.liens if parseur.est_fiche(h)]
    assert len(fiches) == 12                              # 12 annonces par page
    assert page.jeton


def test_chemins_autorises():
    assert parseur.chemin_autorise("/annonces/")
    assert parseur.chemin_autorise("/annonce/ref-001")
    assert parseur.chemin_autorise("/partenaire/librairie-des-peuples")
    assert not parseur.chemin_autorise("/recherche")
    assert not parseur.chemin_autorise("/images/originaux/pabc.jpg")
    assert not parseur.chemin_autorise("/espace/connexion")


def test_json_ld_invalide_ne_plante_pas():
    page = parseur.analyser('<script type="application/ld+json">{pas du json</script>')
    assert page.ld_json == []
    assert parseur.extraire_annonce(page, "http://x/annonce/1") is None


def test_reference_de_secours_depuis_l_url():
    html = ('<script type="application/ld+json">'
            '{"@type": "Product", "name": "Livre", "offers": {"price": 1000}}</script>')
    champs = parseur.extraire_annonce(parseur.analyser(html), "http://x/annonce/abc-9")
    assert champs["reference"] == "abc-9" and champs["prix"] == 1000
