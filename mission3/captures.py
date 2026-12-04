"""Mission 3, étapes 2 à 6 : ouvrir chaque fiche, faire défiler la galerie, attendre la fin
du rendu, capturer article.annonce, remplir captures, photos et controles."""
from __future__ import annotations

import hashlib
import json
import logging
import re
from collections import Counter
from urllib.parse import urljoin, urlparse

from . import base as B
from . import galerie as G
from . import pont_collecte as pont
from . import reglages as R
from .navigateur import navigateur_poli, nom_navigateur

log = logging.getLogger("vigie.mission3")


class ErreurFiche(Exception):
    pass


def lister_fiches(db, dev: bool) -> list[tuple[str | None, str]]:
    """(clé ou None, URL absolue) des fiches à capturer : table annonces de B, sinon fichier de dev."""
    if dev:
        if not R.FICHIER_FICHES_DEV.exists():
            raise SystemExit(f"Mode dev : crée {R.FICHIER_FICHES_DEV} avec une URL de fiche par ligne")
        lignes = [l.strip() for l in R.FICHIER_FICHES_DEV.read_text(encoding="utf-8").splitlines()]
        return [(None, urljoin(R.BASE_URL + "/", l)) for l in lignes if l and not l.startswith("#")]
    fiches = B.lister_fiches_depuis_annonces(db)
    if not fiches:
        raise SystemExit("Table annonces vide ou absente : lancer d'abord la collecte de B (ou --dev)")
    return [(cle, urljoin(R.BASE_URL + "/", url)) for cle, url in fiches]


def lire_cle_annonce(page, url: str) -> str:
    """Clé de l'annonce lue sur la fiche : JSON-LD, sinon attribut du bloc, sinon fin de l'URL."""
    if R.JSONLD_CHAMP_CLE:
        for texte in page.locator('script[type="application/ld+json"]').all_text_contents():
            try:
                valeur = _champ_pointe(json.loads(texte), R.JSONLD_CHAMP_CLE)
            except ValueError:
                continue
            if valeur not in (None, ""):
                return str(valeur)
    if R.ATTRIBUT_CLE_SUR_BLOC:
        valeur = page.locator(R.SEL_BLOC_ANNONCE).first.get_attribute(R.ATTRIBUT_CLE_SUR_BLOC)
        if valeur:
            return valeur
    return re.sub(r"\.html?$", "", urlparse(url).path.rstrip("/").rsplit("/", 1)[-1])


def _champ_pointe(objet, chemin: str):
    """_champ_pointe({"offers": {"sku": 3}}, "offers.sku") -> 3 ; gère aussi une liste ou un @graph."""
    if isinstance(objet, list):
        for element in objet:
            valeur = _champ_pointe(element, chemin)
            if valeur is not None:
                return valeur
        return None
    if isinstance(objet, dict) and "@graph" in objet:
        return _champ_pointe(objet["@graph"], chemin)
    for morceau in chemin.split("."):
        if not isinstance(objet, dict) or morceau not in objet:
            return None
        objet = objet[morceau]
    return objet


def nom_de_fichier(cle: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", cle)[:120] or "sans_cle"


def jetons_rendus(page) -> list[str]:
    """Jetons de contrôle présents dans le DOM après exécution du JavaScript."""
    return [j for j in page.locator(R.SEL_META_CONTROLE).evaluate_all(
        "els => els.map(e => e.getAttribute('content'))") if j]


def capturer_une(page, db, cle: str | None, url: str, jour: str, navigateur: str) -> dict:
    reponse = page.goto(url, wait_until="domcontentloaded")
    if reponse is None or reponse.status >= 400:
        raise ErreurFiche(f"HTTP {reponse.status if reponse else 'sans réponse'} sur {url}")
    bloc = page.locator(R.SEL_BLOC_ANNONCE).first
    bloc.wait_for(state="visible")

    cle_page = lire_cle_annonce(page, url)
    if cle is None:
        cle = cle_page
    elif cle_page and cle_page != cle:
        log.warning("clé différente entre annonces (%s) et la fiche (%s) : %s", cle, cle_page, url)

    etat = G.defiler_jusqu_a_tout_charger(page)
    G.attendre_fin_rendu(page)
    G.neutraliser_flottants(page)

    masques = [page.locator(s) for s in R.SEL_A_MASQUER]
    png = bloc.screenshot(type="png", animations="disabled", caret="hide", scale="device",
                          mask=masques or None)
    empreinte = hashlib.sha256(png).hexdigest()
    dossier = R.DOSSIER_CAPTURES / jour
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / f"{nom_de_fichier(cle)}.png"
    fichier.write_bytes(png)
    chemin_relatif = fichier.relative_to(R.RACINE).as_posix()

    B.enregistrer_capture(db, cle, chemin_relatif, empreinte, pont.maintenant_iso(), page.url, navigateur)
    nouvelles = B.ajouter_photos(db, cle, G.photos_de_la_page(page))
    chemin_page = urlparse(page.url).path
    jetons = sum(B.ajouter_controle(db, chemin_page, j, jour, R.SOURCE_JETON_FICHE)
                 for j in jetons_rendus(page))
    db.commit()
    return {"annonce": cle, "fichier": chemin_relatif, "sha256": empreinte, "photos_galerie": etat.get("total"),
            "photos_non_chargees": len(etat.get("pas_chargees", [])), "photos_nouvelles": nouvelles,
            "jetons_nouveaux": jetons}


def capturer_toutes(dev: bool = False, limite: int | None = None) -> Counter:
    R.verifier_reglages(R.REGLAGES_CAPTURES if dev else R.REGLAGES_CAPTURES_AVEC_B)
    db = B.ouvrir()
    fiches = lister_fiches(db, dev)[:limite]
    jour = pont.jour_douala()
    bilan: Counter = Counter()
    log.info("captures : %d fiche(s) à traiter le %s", len(fiches), jour)
    with navigateur_poli() as (navigateur, contexte, politesse):
        version = nom_navigateur(navigateur)
        page = contexte.new_page()
        for numero, (cle, url) in enumerate(fiches, 1):
            try:
                resultat = capturer_une(page, db, cle, url, jour, version)
                bilan["captures"] += 1
                bilan["photos_nouvelles"] += resultat["photos_nouvelles"]
                bilan["photos_non_chargees"] += resultat["photos_non_chargees"]
                log.info("[%d/%d] %s", numero, len(fiches), json.dumps(resultat, ensure_ascii=False))
            except Exception as err:  # une fiche en échec n'arrête pas les autres
                bilan["erreurs"] += 1
                log.error("[%d/%d] échec sur %s : %s", numero, len(fiches), url, err)
                db.rollback()
                if page.is_closed():
                    page = contexte.new_page()
        bilan.update({f"reseau_{k}": v for k, v in politesse.compteurs.items()})
    db.close()
    log.info("bilan captures : %s", dict(bilan))
    return bilan
