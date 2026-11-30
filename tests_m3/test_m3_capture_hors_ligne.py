"""Mission 3 : défilement, attente et capture, hors ligne (Chromium, sans le site).
Les pages sont servies par page.route depuis la mémoire : aucune requête ne sort."""
import hashlib
import struct
import zlib
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

from mission3 import galerie as G  # noqa: E402
from mission3 import reglages as R  # noqa: E402
from mission3.captures import lire_cle_annonce  # noqa: E402
from mission3.navigateur import options_contexte  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "fiche_rendue.html"
URL = "http://wouri.test/annonce/livre-test.html"


def png(largeur=40, hauteur=30):
    """Petite image PNG grise fabriquée ici : aucune image dans le dépôt Git."""
    ligne = b"\x00" + b"\x99\x99\x99" * largeur
    brut = zlib.compress(ligne * hauteur)

    def bloc(type_, data):
        return struct.pack(">I", len(data)) + type_ + data + struct.pack(">I", zlib.crc32(type_ + data))
    return (b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", largeur, hauteur, 8, 2, 0, 0, 0))
            + bloc(b"IDAT", brut) + bloc(b"IEND", b""))


PHOTOS = "".join(
    f'<img alt="p{i}" data-src="/images/p{i}-400.png" width="300" height="200" '
    f'data-srcset="/images/p{i}-400.png 400w, /images/p{i}-800.png 800w, /images/p{i}-1200.png 1200w">'
    for i in range(1, 7))
FICHE_PARESSEUSE = f"""<!doctype html><html><head><meta charset="utf-8">
<meta name="wouri-controle" content="TOK-TEST">
<script type="application/ld+json">{{"@type": "Book", "sku": "REF-TEST"}}</script>
<style>body{{margin:0;font-family:sans-serif}} header{{position:sticky;top:0;background:#eee;height:40px}}
article.annonce{{width:800px;margin:10px}} .galerie img{{display:block;margin:6px 0}}</style></head>
<body><header>Wouri</header><article class="annonce"><h1>Livre test</h1><p>4 500 FCFA</p>
<div style="height:1500px">description</div><div class="galerie">{PHOTOS}</div></article>
<script>const o = new IntersectionObserver(es => es.forEach(e => {{ if (e.isIntersecting) {{
  const i = e.target; setTimeout(() => {{ i.srcset = i.dataset.srcset; i.src = i.dataset.src; }}, 150);
  o.unobserve(i); }} }})); document.querySelectorAll('.galerie img').forEach(i => o.observe(i));</script>
</body></html>"""


@pytest.fixture(scope="module")
def navigateur():
    with sync_api.sync_playwright() as p:
        try:
            nav = p.chromium.launch()
        except Exception as err:
            pytest.skip(f"Chromium absent ({err}) : lancer « playwright install chromium »")
        yield nav
        nav.close()


@pytest.fixture
def ouvrir(navigateur):
    contextes = []

    def _ouvrir(html):
        contexte = navigateur.new_context(**options_contexte("VigieWouri/1.0 (+TEST; test@example.cm)"))
        contextes.append(contexte)

        def servir(route):
            if route.request.url == URL:
                route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
            elif route.request.resource_type == "image":
                route.fulfill(status=200, content_type="image/png", body=png())
            else:
                route.fulfill(status=200, body="")
        contexte.route("**/*", servir)
        page = contexte.new_page()
        page.goto(URL)
        return page
    yield _ouvrir
    for c in contextes:
        c.close()


def capturer(page):
    G.defiler_jusqu_a_tout_charger(page)
    G.attendre_fin_rendu(page)
    G.neutraliser_flottants(page)
    return page.locator(R.SEL_BLOC_ANNONCE).first.screenshot(type="png", animations="disabled",
                                                             caret="hide", scale="device")


def test_galerie_paresseuse_entierement_chargee(ouvrir, monkeypatch):
    monkeypatch.setattr(R, "SEL_PHOTOS_GALERIE", ".galerie img")
    page = ouvrir(FICHE_PARESSEUSE)
    etat = G.defiler_jusqu_a_tout_charger(page)
    assert etat["total"] == 6 and etat["chargees"] == 6 and etat["en_attente"] == 0
    photos = G.photos_de_la_page(page)
    assert len(photos) == 18 and {l for _, l in photos} == {400, 800, 1200}


def test_capture_identique_d_un_lancement_a_l_autre(ouvrir, monkeypatch):
    monkeypatch.setattr(R, "SEL_PHOTOS_GALERIE", ".galerie img")
    empreintes = set()
    for _ in range(2):
        page = ouvrir(FICHE_PARESSEUSE)
        octets = capturer(page)
        empreintes.add(hashlib.sha256(octets).hexdigest())
        largeur = struct.unpack(">I", octets[16:20])[0]
        assert largeur == 800 * R.FACTEUR_ECHELLE      # largeur du bloc, facteur d'échelle fixe
    assert len(empreintes) == 1                         # comparables d'un jour à l'autre


def test_cle_et_jeton_lus_dans_la_page(ouvrir, monkeypatch):
    monkeypatch.setattr(R, "JSONLD_CHAMP_CLE", "sku")
    page = ouvrir(FICHE_PARESSEUSE)
    assert lire_cle_annonce(page, URL) == "REF-TEST"
    assert page.locator(R.SEL_META_CONTROLE).get_attribute("content") == "TOK-TEST"


@pytest.mark.skipif(not FIXTURE.exists(), reason="copier explorations/fiche_rendue.html dans tests/fixtures/")
def test_fiche_reelle_enregistree(ouvrir):
    if R.SEL_PHOTOS_GALERIE is R.A_REMPLIR:
        pytest.skip("SEL_PHOTOS_GALERIE pas encore rempli")
    page = ouvrir(FIXTURE.read_text(encoding="utf-8"))
    assert page.locator(R.SEL_BLOC_ANNONCE).count() == 1
    assert lire_cle_annonce(page, URL)
    assert G.photos_de_la_page(page), "aucune photo trouvée avec SEL_PHOTOS_GALERIE"
    assert capturer(page)[:8] == b"\x89PNG\r\n\x1a\n"
