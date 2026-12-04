"""Analyse du HTML du site Wouri avec la bibliotheque standard uniquement.

Ce module ne depend ni de Scrapy ni de lxml : il se teste partout
(voir test_parseur.py). Le spider ne fait qu'appeler ces fonctions.
"""
import json
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

TAILLES = (400, 800, 1200)
# On ne suit que ces parties du site (le reste, dont /recherche,
# /images/originaux/ et /espace/, n'est jamais demande).
PREFIXES_AUTORISES = ("/annonces/", "/annonce/", "/partenaires/", "/partenaire/")
TYPES_ANNONCE = {"product", "book", "offer", "creativework", "listing"}
ETATS_SCHEMA = {
    "newcondition": "Neuf",
    "usedcondition": "Occasion",
    "refurbishedcondition": "Reconditionne",
    "damagedcondition": "Endommage",
}


class Page:
    def __init__(self):
        self.ld_json = []          # objets JSON-LD decodes
        self.jeton = None          # <meta name="wouri-controle" content="...">
        self.srcsets_article = []  # srcset des <img> dans article.annonce
        self.srcsets_tous = []     # srcset de toutes les <img> de la page
        self.liens = []            # (href, texte, rel)
        self.html_auteur = None    # <p class="auteur"> (absent du JSON-LD)
        self.html_etat = None      # <p class="etat"> : "Etat : bon etat"
        self.galerie_id = None     # <div class="galerie-suite" data-annonce=...>
        self.galerie_nb = 0        # data-nb : photos chargees par l'API


class _Collecteur(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.page = Page()
        self._ld = None        # morceaux du <script ld+json> en cours
        self._lien = None      # [href, texte, rel] du <a> en cours
        self._article = 0      # profondeur dans <article class="annonce">
        self._champ = None     # [nom, morceaux] pour <p class="auteur|etat">

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "script" and a.get("type", "").lower() == "application/ld+json":
            self._ld = []
        elif tag == "meta" and a.get("name") == "wouri-controle":
            self.page.jeton = a.get("content", "").strip() or None
        elif tag == "img":
            srcset = a.get("srcset") or a.get("data-srcset")
            if srcset:
                self.page.srcsets_tous.append(srcset)
                if self._article:
                    self.page.srcsets_article.append(srcset)
        elif tag == "a":
            self._lien = [a.get("href", ""), "", a.get("rel", "")]
        elif tag == "article":
            if self._article or "annonce" in a.get("class", "").split():
                self._article += 1
        elif tag == "p" and self._article:
            for nom in ("auteur", "etat"):
                if nom in a.get("class", "").split():
                    self._champ = [nom, []]
        elif tag == "div" and "galerie-suite" in a.get("class", "").split():
            self.page.galerie_id = a.get("data-annonce") or None
            nb = a.get("data-nb", "")
            self.page.galerie_nb = int(nb) if nb.isdigit() else 0

    def handle_data(self, data):
        if self._ld is not None:
            self._ld.append(data)
        if self._champ is not None:
            self._champ[1].append(data)
        if self._lien is not None:
            self._lien[1] += data

    def handle_endtag(self, tag):
        if tag == "script" and self._ld is not None:
            try:
                self.page.ld_json.append(json.loads("".join(self._ld)))
            except ValueError:
                pass  # JSON-LD invalide : on l'ignore, le spider le signalera
            self._ld = None
        elif tag == "a" and self._lien is not None:
            href, texte, rel = self._lien
            if href:
                self.page.liens.append((href, texte.strip(), rel))
            self._lien = None
        elif tag == "p" and self._champ is not None:
            nom, morceaux = self._champ
            texte = " ".join("".join(morceaux).split()) or None
            setattr(self.page, "html_" + nom, texte)
            self._champ = None
        elif tag == "article" and self._article:
            self._article -= 1


def analyser(html):
    collecteur = _Collecteur()
    collecteur.feed(html)
    collecteur.close()
    return collecteur.page


# ---------- liens ----------

def chemin_autorise(chemin):
    return chemin.startswith(PREFIXES_AUTORISES)


def est_fiche(chemin):
    return chemin.startswith("/annonce/")


# ---------- photos ----------

def parse_srcset(srcset, tailles=TAILLES):
    """'url 400w, url 800w' -> [(url, 400), (url, 800)] (tailles voulues)."""
    resultat = []
    for entree in (srcset or "").split(","):
        morceaux = entree.split()
        if len(morceaux) >= 2 and morceaux[-1][:-1].isdigit() and morceaux[-1][-1] in "wW":
            largeur = int(morceaux[-1][:-1])
            if largeur in tailles:
                resultat.append((morceaux[0], largeur))
    return resultat


def photos_page(page, url_page):
    """Photos de l'annonce : celles de article.annonce, sinon de toute la page."""
    sources = page.srcsets_article or page.srcsets_tous
    vues, photos = set(), []
    for srcset in sources:
        for url, largeur in parse_srcset(srcset):
            absolue = urljoin(url_page, url)
            if (absolue, largeur) not in vues:
                vues.add((absolue, largeur))
                photos.append({"url": absolue, "largeur": largeur})
    return photos


# ---------- JSON-LD ----------

def _noeuds(obj):
    if isinstance(obj, list):
        for o in obj:
            yield from _noeuds(o)
    elif isinstance(obj, dict):
        if "@graph" in obj:
            yield from _noeuds(obj["@graph"])
        yield obj


def trouver_noeud(ld_json):
    """Choisit l'objet JSON-LD qui decrit l'annonce."""
    candidats = list(_noeuds(ld_json))
    for n in candidats:
        t = n.get("@type")
        types = {x.lower() for x in (t if isinstance(t, list) else [t]) if isinstance(x, str)}
        if types & TYPES_ANNONCE:
            return n
    for n in candidats:
        if "name" in n or "titre" in n:
            return n
    return None


def _texte(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, str):
        return v.strip() or None
    if isinstance(v, list):
        morceaux = [m for m in (_texte(x) for x in v) if m]
        return ", ".join(morceaux) or None
    if isinstance(v, dict):
        return _texte(v.get("name") or v.get("nom"))
    return None


def _premier(noeud, *cles):
    for cle in cles:
        t = _texte(noeud.get(cle))
        if t:
            return t
    return None


def _etat(v):
    t = _texte(v)
    if t and t.startswith("http"):
        fin = t.rstrip("/").rsplit("/", 1)[-1]
        return ETATS_SCHEMA.get(fin.lower(), fin)
    return t


def extraire_annonce(page, url):
    """Champs de l'annonce a partir du JSON-LD (None si aucun JSON-LD utilisable).

    A ADAPTER si les noms des cles du site different : voir `cles_ld`.
    """
    n = trouver_noeud(page.ld_json)
    if n is None:
        return None
    offres = n.get("offers")
    if isinstance(offres, list):
        offres = offres[0] if offres else {}
    if not isinstance(offres, dict):
        offres = {}
    prix = next((p for p in (offres.get("price"), n.get("price"), n.get("prix")) if p is not None), None)
    reference = _premier(n, "sku", "productID", "reference", "identifier", "mpn")
    if not reference:
        reference = urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1] or None
    etat_html = (page.html_etat or "").split(":", 1)[-1].strip() or None
    return {
        "titre": _premier(n, "name", "titre", "headline"),
        # l'auteur n'est pas dans le JSON-LD du site : on le lit dans <p class="auteur">
        "auteur": _premier(n, "author", "auteur", "creator") or page.html_auteur,
        "isbn": _premier(n, "isbn", "gtin13", "gtin"),
        "partenaire": _premier(n, "partenaire", "seller", "publisher", "brand")
        or _premier(offres, "seller"),
        "prix": prix,
        "etat": _etat(offres.get("itemCondition") or n.get("itemCondition") or n.get("etat")) or etat_html,
        "reference": reference,
    }


def cles_ld(page):
    """Cles du JSON-LD trouve (pour diagnostiquer un champ manquant)."""
    n = trouver_noeud(page.ld_json)
    return sorted(n.keys()) if n else []


# ---------- API /api/annonces/{id}/photos (photos chargees par JavaScript) ----------

def url_api_photos(page):
    """Chemin de l'API qui fournit la suite de la galerie, ou None."""
    if page.galerie_id and page.galerie_nb > 0:
        return f"/api/annonces/{page.galerie_id}/photos"
    return None


def photos_api(texte_json, url_page):
    """(photos, jeton) a partir de la reponse JSON de l'API."""
    from urllib.parse import urljoin as _urljoin
    donnees = json.loads(texte_json)
    vues, photos = set(), []
    for p in donnees.get("photos", []):
        for url, largeur in parse_srcset(p.get("srcset", "")):
            absolue = _urljoin(url_page, url)
            if (absolue, largeur) not in vues:
                vues.add((absolue, largeur))
                photos.append({"url": absolue, "largeur": largeur})
    return photos, (donnees.get("controle") or None)
