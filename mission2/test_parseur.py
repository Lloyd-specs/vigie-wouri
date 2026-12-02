"""Tests de l'analyse du HTML (sans Scrapy ni lxml).

ATTENTION : FICHE_HTML est un exemple que j'ai imagine d'apres le sujet.
Remplace-le par le vrai HTML d'une fiche (F12 > copier le outerHTML) pour
verifier que le parseur lit bien le vrai site.
"""
from wouri_scraper import parseur

FICHE_HTML = """
<html><head>
<meta name="wouri-controle" content="jeton-abc-123">
<script type="application/ld+json">
{"@context": "https://schema.org", "@type": "Book",
 "name": "Economie du developpement",
 "author": {"@type": "Person", "name": "A. Mbarga"},
 "isbn": "978-2-7068-1234-5", "sku": "REF-001",
 "publisher": {"@type": "Organization", "name": "Librairie du Wouri"},
 "offers": {"@type": "Offer", "price": "8500", "priceCurrency": "XAF",
            "itemCondition": "https://schema.org/UsedCondition"}}
</script></head><body>
<nav><img srcset="/logo-100.png 100w, /logo-200.png 200w"></nav>
<article class="annonce">
  <img srcset="/media/a-400.jpg 400w, /media/a-600.jpg 600w, /media/a-800.jpg 800w, /media/a-1200.jpg 1200w">
</article>
<a href="/annonces/?page=2">Page suivante</a>
<a href="/annonce/ref-001/">Fiche</a>
<a href="/partenaires/">Partenaires</a>
<a href="/recherche?q=x">Recherche</a>
<a href="/images/originaux/a.jpg">Original</a>
</body></html>
"""


def test_jeton_de_controle():
    assert parseur.analyser(FICHE_HTML).jeton == "jeton-abc-123"


def test_extraction_annonce():
    page = parseur.analyser(FICHE_HTML)
    champs = parseur.extraire_annonce(page, "http://127.0.0.1:8000/annonce/ref-001/")
    assert champs == {
        "titre": "Economie du developpement",
        "auteur": "A. Mbarga",
        "isbn": "978-2-7068-1234-5",
        "partenaire": "Librairie du Wouri",
        "prix": "8500",
        "etat": "Occasion",
        "reference": "REF-001",
    }


def test_photos_seulement_400_800_1200_de_l_annonce():
    page = parseur.analyser(FICHE_HTML)
    photos = parseur.photos_page(page, "http://127.0.0.1:8000/annonce/ref-001/")
    assert [p["largeur"] for p in photos] == [400, 800, 1200]
    assert photos[0]["url"] == "http://127.0.0.1:8000/media/a-400.jpg"


def test_liens_et_chemins_autorises():
    page = parseur.analyser(FICHE_HTML)
    textes = [t for _h, t, _r in page.liens]
    assert "Page suivante" in textes
    assert parseur.chemin_autorise("/annonces/")
    assert parseur.chemin_autorise("/annonce/ref-001/")
    assert not parseur.chemin_autorise("/recherche")
    assert not parseur.chemin_autorise("/images/originaux/a.jpg")
    assert parseur.est_fiche("/annonce/ref-001/")
    assert not parseur.est_fiche("/annonces/")


def test_json_ld_invalide_ne_plante_pas():
    html = '<script type="application/ld+json">{pas du json</script>'
    page = parseur.analyser(html)
    assert page.ld_json == []
    assert parseur.extraire_annonce(page, "http://x/annonce/1/") is None


def test_reference_de_secours_depuis_l_url():
    html = ('<script type="application/ld+json">'
            '{"@type": "Product", "name": "Livre", "offers": {"price": 1000}}</script>')
    champs = parseur.extraire_annonce(parseur.analyser(html), "http://x/annonce/abc-9/")
    assert champs["reference"] == "abc-9"
    assert champs["prix"] == 1000
