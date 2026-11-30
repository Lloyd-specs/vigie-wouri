"""Mission 3, étapes 7 et 8 : connexion à l'espace partenaire avec Playwright (champ caché csrf),
puis rejeu de l'API interne /espace/api/statistiques avec le client HTTP de la Mission 1."""
from __future__ import annotations

import json
import logging
import os
import re
from urllib.parse import urlparse

from . import base as B
from . import pont_collecte as pont
from . import reglages as R
from .navigateur import navigateur_poli

log = logging.getLogger("vigie.mission3")


class ErreurConnexion(Exception):
    pass


def identifiants() -> tuple[str, str]:
    ident = os.getenv(R.ENV_IDENTIFIANT_PARTENAIRE)
    mdp = os.getenv(R.ENV_MOT_DE_PASSE_PARTENAIRE)
    if not ident or not mdp:
        raise SystemExit(f"{R.ENV_IDENTIFIANT_PARTENAIRE} et {R.ENV_MOT_DE_PASSE_PARTENAIRE} absents du .env"
                         " (les recopier à la main depuis le LISEZMOI du site)")
    return ident, mdp


def _champ(page, libelle, selecteur):
    return page.get_by_label(libelle, exact=True) if libelle else page.locator(selecteur)


def se_connecter(page, ident: str, mdp: str) -> None:
    """Un seul essai : en cas de refus on s'arrête (pas de boucle sur un formulaire de connexion)."""
    page.goto(R.BASE_URL + R.CHEMIN_CONNEXION, wait_until="domcontentloaded")
    csrf = page.locator(R.SEL_CHAMP_CSRF)
    if csrf.count() == 0:
        log.warning("champ caché csrf introuvable (%s) : vérifier SEL_CHAMP_CSRF", R.SEL_CHAMP_CSRF)
    else:
        log.info("champ csrf présent (%d caractères) : le navigateur l'envoie avec le formulaire",
                 len(csrf.first.get_attribute("value") or ""))
    _champ(page, R.LIBELLE_IDENTIFIANT, R.SEL_IDENTIFIANT).fill(ident)
    _champ(page, R.LIBELLE_MOT_DE_PASSE, R.SEL_MOT_DE_PASSE).fill(mdp)
    page.get_by_role("button", name=R.NOM_BOUTON_CONNEXION).click()
    try:
        page.wait_for_url(re.compile(R.MOTIF_URL_APRES_CONNEXION), timeout=30_000)
    except Exception:
        message = ""
        if R.SEL_MESSAGE_ERREUR_CONNEXION and page.locator(R.SEL_MESSAGE_ERREUR_CONNEXION).count():
            message = page.locator(R.SEL_MESSAGE_ERREUR_CONNEXION).first.inner_text()
        raise ErreurConnexion(f"connexion refusée ou URL inattendue ({page.url}) {message}".strip())
    log.info("connecté, page : %s", page.url)


def _est_api_stats(url: str) -> bool:
    return urlparse(url).path == R.CHEMIN_API_STATS


def collecter_statistiques(preuves: bool = False) -> dict:
    R.verifier_reglages(R.REGLAGES_ESPACE)
    ident, mdp = identifiants()
    db = B.ouvrir()
    jour = pont.jour_douala()
    vu_par_la_page: dict = {}

    def noter(reponse):
        """Ce que le tableau de bord envoie lui-même à l'API (méthode, URL, en-têtes, JSON)."""
        if _est_api_stats(reponse.url) and not vu_par_la_page:
            entetes = reponse.request.all_headers()
            vu_par_la_page.update({
                "methode": reponse.request.method, "url": reponse.url, "statut": reponse.status,
                "entetes": {k: v for k, v in entetes.items() if k.lower() != "cookie"},
            })
            try:
                vu_par_la_page["json"] = reponse.json()
            except Exception:
                vu_par_la_page["json"] = None

    with navigateur_poli() as (_navigateur, contexte, _politesse):
        page = contexte.new_page()
        page.on("response", noter)
        se_connecter(page, ident, mdp)
        page.wait_for_load_state("networkidle")
        for jeton in page.locator(R.SEL_META_CONTROLE).evaluate_all(
                "els => els.map(e => e.getAttribute('content'))"):
            if jeton:
                B.ajouter_controle(db, urlparse(page.url).path, jeton, jour, R.SOURCE_JETON_ESPACE)
        db.commit()   # libère la base avant toute nouvelle requête (la table requetes est dans le même fichier)
        cookies = {c["name"]: c["value"] for c in contexte.cookies(R.BASE_URL)}
    # Le navigateur est fermé : la suite ne passe plus que par le client HTTP.

    if vu_par_la_page:
        log.info("appel vu dans le tableau de bord : %s %s (statut %s), en-têtes : %s",
                 vu_par_la_page["methode"], vu_par_la_page["url"], vu_par_la_page["statut"],
                 json.dumps(vu_par_la_page["entetes"], ensure_ascii=False))
    else:
        log.warning("le tableau de bord n'a pas appelé %s : vérifier CHEMIN_API_STATS", R.CHEMIN_API_STATS)

    donnees = rejouer_api(cookies)
    if vu_par_la_page.get("json") is not None:
        identique = vu_par_la_page["json"] == donnees
        log.info("rejeu HTTP %s à la réponse vue par le navigateur", "identique" if identique else "DIFFÉRENT")
    nb = B.enregistrer_statistiques(db, jour, donnees, pont.maintenant_iso())
    if R.CHAMP_JETON_API:
        jeton = _cherche_cle(donnees, R.CHAMP_JETON_API)
        if jeton:
            B.ajouter_controle(db, R.CHEMIN_API_STATS, str(jeton), jour, R.SOURCE_JETON_API)
    db.commit()

    resultat = {"jour": jour, "valeurs": nb, "appel_vu": {k: v for k, v in vu_par_la_page.items() if k != "json"}}
    if preuves:
        resultat["preuves"] = prouver_les_conditions(cookies)
    db.close()
    log.info("statistiques : %s", json.dumps(resultat, ensure_ascii=False))
    return resultat


def rejouer_api(cookies: dict) -> object:
    """GET /espace/api/statistiques : cookies de connexion + X-Requested-With: fetch (+ pagination)."""
    url = R.BASE_URL + R.CHEMIN_API_STATS
    if not R.PARAM_PAGE_API:
        statut, donnees, _ = pont.get_json(url, R.PARAMS_API_STATS or None, R.ENTETES_API_STATS, cookies)
        _verifier(statut, donnees)
        return donnees
    pages, numero = [], 1
    while True:
        params = {**R.PARAMS_API_STATS, R.PARAM_PAGE_API: str(numero)}
        statut, donnees, _ = pont.get_json(url, params, R.ENTETES_API_STATS, cookies)
        _verifier(statut, donnees)
        pages.append(donnees)
        if not (isinstance(donnees, dict) and donnees.get(R.CHAMP_PAGE_SUIVANTE)):
            return pages
        numero += 1


def _verifier(statut: int, donnees) -> None:
    if statut != 200 or donnees is None:
        raise RuntimeError(f"API statistiques : statut {statut}, JSON {'absent' if donnees is None else 'reçu'}")


def prouver_les_conditions(cookies: dict) -> dict:
    """Pour resultats.md : la même requête sans l'en-tête, puis sans les cookies (2 requêtes de plus)."""
    url = R.BASE_URL + R.CHEMIN_API_STATS
    params = R.PARAMS_API_STATS or None
    sans_entete = {k: v for k, v in R.ENTETES_API_STATS.items() if k.lower() != "x-requested-with"}
    return {
        "sans_X-Requested-With": pont.get_json(url, params, sans_entete, cookies)[0],
        "sans_cookies": pont.get_json(url, params, R.ENTETES_API_STATS, {})[0],
    }


def _cherche_cle(objet, cle: str):
    if isinstance(objet, dict):
        if cle in objet:
            return objet[cle]
        objet = list(objet.values())
    if isinstance(objet, list):
        for element in objet:
            trouve = _cherche_cle(element, cle)
            if trouve is not None:
                return trouve
    return None
