"""Navigateur piloté et poli.

Toutes les requêtes du navigateur passent par Politesse.traiter (page.route) :
- robots.txt : une adresse interdite (/recherche, /images/originaux/...) n'est jamais demandée ;
- Crawl-delay : une requête à la fois, espacées du délai du robots.txt ;
- 429 / 503 : Retry-After respecté (au moins 5 s s'il est absent, délai croissant) ;
- chaque requête envoyée est enregistrée dans la table requetes (via le pont vers la Mission 1) ;
- les ressources déjà reçues (CSS, JS, polices, logo) sont resservies depuis la mémoire.
"""
from __future__ import annotations

import logging
import time
from collections import Counter
from contextlib import contextmanager
from urllib.parse import urljoin

from . import pont_collecte as pont
from . import reglages as R

log = logging.getLogger("vigie.mission3")

TYPES_EN_CACHE = {"stylesheet", "script", "font", "image"}
ENTETES_A_RETIRER = {"content-encoding", "content-length", "transfer-encoding"}


class Politesse:
    def __init__(self, pont_module=pont, horloge=time.monotonic, dormir=time.sleep):
        self.pont = pont_module
        self.horloge = horloge
        self.dormir = dormir
        self.prochain_creneau = 0.0
        self.cache: dict[str, tuple[int, dict, bytes]] = {}
        self.bloquees: list[str] = []
        self.compteurs: Counter = Counter()

    # -- créneaux -----------------------------------------------------------
    def attendre_son_tour(self) -> None:
        """Bloque jusqu'au prochain créneau libre, puis réserve le suivant."""
        attente = self.prochain_creneau - self.horloge()
        if attente > 0:
            self.dormir(attente)
        self.prochain_creneau = self.horloge() + self.pont.delai_entre_requetes()

    def repousser(self, secondes: float) -> None:
        """Après 429/503 : la requête suivante, quelle qu'elle soit, attend `secondes`."""
        self.prochain_creneau = max(self.prochain_creneau, self.horloge() + secondes)

    # -- requêtes que page.route ne voit pas : les redirections suivies -------
    def noter_redirection(self, requete) -> None:
        """contexte.on("requestfinished") : journalise une étape de redirection dans requetes."""
        if requete.redirected_from is None:
            return   # les autres requêtes sont déjà journalisées par traiter()
        reponse = requete.response()
        tailles = requete.sizes()
        t = requete.timing
        duree = int(max(0.0, t["responseEnd"] - t["requestStart"])) if t["responseEnd"] > 0 else 0
        self.pont.journaliser(requete.url, reponse.status if reponse else 0,
                              tailles.get("responseBodySize", 0), duree)
        self.compteurs["redirections_suivies"] += 1

    # -- gestionnaire de page.route ------------------------------------------
    def traiter(self, route) -> None:
        requete = route.request
        url = requete.url
        if not (url == R.BASE_URL or url.startswith(R.BASE_URL + "/")):
            self.compteurs["externes"] += 1
            if R.AUTORISER_HOTES_EXTERNES:
                route.continue_()
            else:
                log.info("ressource externe bloquée : %s", url)
                route.abort("blockedbyclient")
            return

        if not self.pont.autorise(url):
            self.bloquees.append(url)
            self.compteurs["interdites_robots"] += 1
            log.warning("robots.txt interdit %s : requête non envoyée", url)
            route.abort("blockedbyclient")
            return

        cle_cache = url if requete.method == "GET" and requete.resource_type in TYPES_EN_CACHE else None
        if cle_cache in self.cache:
            statut, entetes, corps = self.cache[cle_cache]
            self.compteurs["servies_cache"] += 1
            route.fulfill(status=statut, headers=entetes, body=corps)
            return

        for essai in range(1, pont.ESSAIS_MAX + 1):
            self.attendre_son_tour()
            debut = time.perf_counter()
            try:
                # max_redirects=0 : le navigateur suit lui-même les redirections (URL juste après connexion)
                reponse = route.fetch(max_redirects=0, timeout=60_000)
                corps = reponse.body()
            except Exception as err:  # erreur réseau : délai croissant, puis abandon
                duree = int((time.perf_counter() - debut) * 1000)
                self.pont.journaliser(url, 0, 0, duree)
                log.warning("erreur réseau sur %s (essai %d) : %s", url, essai, err)
                if essai < pont.ESSAIS_MAX:
                    self.repousser(pont.attente_avant_reprise(None, essai))
                    continue
                route.abort("failed")
                return
            duree = int((time.perf_counter() - debut) * 1000)
            self.pont.journaliser(url, reponse.status, len(corps), duree)
            self.compteurs[f"http_{reponse.status}"] += 1

            if reponse.status in (429, 503) and essai < pont.ESSAIS_MAX:
                attente = pont.attente_avant_reprise(reponse.headers.get("retry-after"), essai)
                log.warning("%d sur %s : pause de %.0f s (essai %d)", reponse.status, url, attente, essai)
                self.repousser(attente)
                continue

            entetes = {k: v for k, v in reponse.headers.items() if k.lower() not in ENTETES_A_RETIRER}
            if 300 <= reponse.status < 400 and "location" in entetes:
                # Le navigateur suivra la redirection lui-même, SANS repasser par page.route
                # (limite de Playwright). On contrôle donc ici la cible, puis on attend le délai.
                cible = urljoin(url, entetes["location"])
                if not self.pont.autorise(cible):
                    self.bloquees.append(cible)
                    log.warning("redirection vers une adresse interdite (%s) : abandon", cible)
                    route.abort("blockedbyclient")
                    return
                self.attendre_son_tour()   # la requête suivie part au moins 1 s après
            if cle_cache and reponse.status == 200:
                self.cache[cle_cache] = (reponse.status, entetes, corps)
            route.fulfill(status=reponse.status, headers=entetes, body=corps)
            return


def options_contexte(user_agent: str) -> dict:
    """Réglages FIXES du contexte (aussi utilisés par les tests hors ligne)."""
    return dict(
        viewport={"width": R.LARGEUR_FENETRE, "height": R.HAUTEUR_FENETRE},
        device_scale_factor=R.FACTEUR_ECHELLE,
        user_agent=user_agent,
        locale=R.LANGUE,
        timezone_id=R.FUSEAU,
        color_scheme="light",
        reduced_motion="reduce",
        service_workers="block",   # sinon certaines requêtes échapperaient à page.route
    )


@contextmanager
def navigateur_poli(politesse: Politesse | None = None):
    """Chromium + un contexte aux réglages FIXES ; toutes ses requêtes passent par Politesse."""
    from playwright.sync_api import sync_playwright

    politesse = politesse or Politesse()
    pont.autorise(R.BASE_URL + "/")   # robots.txt lu AVANT la première requête du navigateur
    politesse.attendre_son_tour()     # la lecture de robots.txt compte : 1re requête du navigateur 1 s après
    with sync_playwright() as p:
        navigateur = p.chromium.launch(headless=True)
        contexte = navigateur.new_context(**options_contexte(pont.user_agent()))
        contexte.set_default_timeout(60_000)
        contexte.set_default_navigation_timeout(R.DELAI_MAX_PAGE_MS)
        contexte.route("**/*", politesse.traiter)
        contexte.on("requestfinished", politesse.noter_redirection)
        try:
            yield navigateur, contexte, politesse
        finally:
            contexte.close()
            navigateur.close()


def nom_navigateur(navigateur) -> str:
    """Valeur de la colonne navigateur : moteur, version et réglages qui font la capture."""
    return (f"{navigateur.browser_type.name} {navigateur.version}"
            f" {R.LARGEUR_FENETRE}x{R.HAUTEUR_FENETRE} x{R.FACTEUR_ECHELLE}")
