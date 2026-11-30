"""Mission 3 : toutes les requêtes du navigateur passent par Politesse.traiter (page.route).
Testé sans navigateur ni site : fausse route, fausse horloge."""
from mission3 import reglages as R
from mission3.navigateur import Politesse
from mission3.pont_collecte import attente_avant_reprise

BASE = R.BASE_URL


class Horloge:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def dormir(self, secondes):
        self.t += secondes


class FauxPont:
    def __init__(self):
        self.journal = []

    def autorise(self, url):
        return "/recherche" not in url and "/images/originaux/" not in url

    def delai_entre_requetes(self):
        return 1.0

    def journaliser(self, url, statut, octets, duree_ms):
        self.journal.append((url, statut))


class Reponse:
    def __init__(self, status, headers=None, body=b"ok"):
        self.status, self.headers, self._body = status, headers or {}, body

    def body(self):
        return self._body


class Requete:
    def __init__(self, url, resource_type="document", method="GET"):
        self.url, self.resource_type, self.method = url, resource_type, method


class Route:
    def __init__(self, url, reponses, horloge, resource_type="document"):
        self.request = Requete(url, resource_type)
        self.reponses, self.horloge = list(reponses), horloge
        self.fetch_a = []          # instants des requêtes réellement envoyées
        self.fin = None

    def fetch(self, **_):
        self.fetch_a.append(self.horloge())
        return self.reponses.pop(0)

    def fulfill(self, status=None, headers=None, body=None, **_):
        self.fin = ("fulfill", status)

    def abort(self, raison=None):
        self.fin = ("abort", raison)

    def continue_(self):
        self.fin = ("continue", None)


def politesse():
    h = Horloge()
    return Politesse(pont_module=FauxPont(), horloge=h, dormir=h.dormir), h


def test_adresse_interdite_jamais_demandee():
    p, h = politesse()
    for chemin in ("/recherche?q=x", "/images/originaux/photo.jpg"):
        route = Route(BASE + chemin, [Reponse(200)], h, "image")
        p.traiter(route)
        assert route.fetch_a == [] and route.fin[0] == "abort"
    assert p.pont.journal == []          # rien n'est parti vers le site


def test_429_retarde_la_requete_suivante_du_delai_indique():
    p, h = politesse()
    route = Route(BASE + "/annonce/a.html", [Reponse(429, {"retry-after": "3"}), Reponse(200)], h)
    p.traiter(route)
    assert route.fin == ("fulfill", 200)
    assert route.fetch_a[1] - route.fetch_a[0] >= 3
    suivante = Route(BASE + "/annonce/b.html", [Reponse(200)], h)
    p.traiter(suivante)
    assert suivante.fetch_a[0] - route.fetch_a[1] >= 1   # puis Crawl-delay normal


def test_429_sans_retry_after_attend_au_moins_5_s_puis_plus():
    assert attente_avant_reprise(None, 1) >= 5
    assert attente_avant_reprise(None, 2) > attente_avant_reprise(None, 1)
    assert attente_avant_reprise("7", 1) == 7
    p, h = politesse()
    route = Route(BASE + "/x", [Reponse(503), Reponse(200)], h)
    p.traiter(route)
    assert route.fetch_a[1] - route.fetch_a[0] >= 5


def test_crawl_delay_entre_deux_requetes():
    p, h = politesse()
    instants = []
    for i in range(3):
        route = Route(BASE + f"/images/{i}.jpg", [Reponse(200)], h, "image")
        p.traiter(route)
        instants += route.fetch_a
    assert all(b - a >= 1 for a, b in zip(instants, instants[1:]))


def test_ressource_deja_recue_servie_depuis_la_memoire():
    p, h = politesse()
    r1 = Route(BASE + "/static/style.css", [Reponse(200)], h, "stylesheet")
    r2 = Route(BASE + "/static/style.css", [Reponse(200)], h, "stylesheet")
    p.traiter(r1)
    p.traiter(r2)
    assert len(r1.fetch_a) == 1 and r2.fetch_a == [] and r2.fin == ("fulfill", 200)


def test_hote_externe_bloque():
    p, h = politesse()
    route = Route("https://fonts.example.com/police.woff2", [Reponse(200)], h, "font")
    p.traiter(route)
    assert route.fin[0] == "abort" and route.fetch_a == []


def test_chaque_requete_envoyee_est_journalisee():
    p, h = politesse()
    p.traiter(Route(BASE + "/annonce/a.html", [Reponse(429, {"retry-after": "1"}), Reponse(200)], h))
    assert p.pont.journal == [(BASE + "/annonce/a.html", 429), (BASE + "/annonce/a.html", 200)]


def test_redirection_vers_adresse_interdite_abandonnee():
    p, h = politesse()
    route = Route(BASE + "/vieux", [Reponse(302, {"location": "/recherche?q=1"})], h)
    p.traiter(route)
    assert route.fin[0] == "abort"
