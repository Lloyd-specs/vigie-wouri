"""Aide à l'étape 1 : ouvre une fiche ou la page de connexion et écrit dans explorations/
tout ce qu'il faut pour remplir reglages.py (rien n'est deviné : on relève ce que le site montre).
Fonctionne AVANT d'avoir rempli les réglages."""
from __future__ import annotations

import json
import logging

from . import reglages as R
from .navigateur import navigateur_poli

log = logging.getLogger("vigie.mission3")

JS_RAPPORT_FICHE = """(selBloc) => {
  const bloc = document.querySelector(selBloc);
  const chemin = (el) => { const p = []; for (let e = el; e && e !== document.body && p.length < 6;
      e = e.parentElement) { p.unshift(e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') +
      (e.classList.length ? '.' + Array.from(e.classList).join('.') : '')); } return p.join(' > '); };
  const attrs = (el) => Object.fromEntries(Array.from(el.attributes).map(a => [a.name, a.value.slice(0, 200)]));
  const zonesDefilantes = Array.from(document.querySelectorAll('*')).filter(e => {
      const s = getComputedStyle(e); return /(auto|scroll)/.test(s.overflowY + s.overflowX)
        && (e.scrollHeight > e.clientHeight + 2 || e.scrollWidth > e.clientWidth + 2); }).map(chemin);
  return {
    url: location.href,
    bloc_trouve: !!bloc,
    bloc_attributs: bloc ? attrs(bloc) : null,
    bloc_taille: bloc ? bloc.getBoundingClientRect().toJSON() : null,
    images_dans_bloc: bloc ? Array.from(bloc.querySelectorAll('img')).map(i => ({
        chemin: chemin(i), attributs: attrs(i), chargee: i.complete && i.naturalWidth > 1,
        largeur_naturelle: i.naturalWidth, src_affichee: i.currentSrc})) : [],
    sources_picture: bloc ? Array.from(bloc.querySelectorAll('picture source')).map(attrs) : [],
    canvas: Array.from(document.querySelectorAll('canvas')).map(c => ({chemin: chemin(c),
        attributs: attrs(c), largeur: c.width, hauteur: c.height})),
    jsonld: Array.from(document.querySelectorAll('script[type="application/ld+json"]')).map(s => s.textContent),
    metas: Array.from(document.querySelectorAll('meta[name]')).map(attrs),
    boutons_dans_bloc: bloc ? Array.from(bloc.querySelectorAll('button, [role=button]')).map(b => ({
        chemin: chemin(b), texte: b.innerText.trim().slice(0, 60)})) : [],
    zones_defilantes: zonesDefilantes,
    elements_data: bloc ? Array.from(bloc.querySelectorAll('*')).filter(e => Object.keys(e.dataset).length)
        .slice(0, 40).map(e => ({chemin: chemin(e), data: {...e.dataset}})) : [],
    hauteur_page: document.scrollingElement.scrollHeight,
  };
}"""

JS_RAPPORT_FORMULAIRES = """() => Array.from(document.forms).map(f => ({
  action: f.getAttribute('action'), methode: f.getAttribute('method'),
  champs: Array.from(f.elements).map(e => ({balise: e.tagName.toLowerCase(), type: e.type, name: e.name, id: e.id,
      libelle: e.labels && e.labels.length ? e.labels[0].innerText.trim() : null,
      cache: e.type === 'hidden', longueur_valeur: (e.value || '').length,
      texte_bouton: (e.tagName === 'BUTTON' || e.type === 'submit') ? (e.innerText || e.value).trim() : null})),
}))"""


def _dossier():
    R.DOSSIER_EXPLORATIONS.mkdir(parents=True, exist_ok=True)
    return R.DOSSIER_EXPLORATIONS


def explorer_fiche(url: str) -> None:
    dossier = _dossier()
    reseau = []
    with navigateur_poli() as (navigateur, contexte, politesse):
        page = contexte.new_page()
        page.on("requestfinished", lambda r: reseau.append(
            f"{r.method:<4} {r.resource_type:<10} {r.url}"))
        page.on("requestfailed", lambda r: reseau.append(
            f"{r.method:<4} {r.resource_type:<10} {r.url}  ÉCHEC {r.failure}"))
        reponse = page.goto(url, wait_until="domcontentloaded")
        (dossier / "fiche_brute.html").write_bytes(reponse.body())     # HTML reçu (ce que voit Scrapy)
        page.wait_for_load_state("load")
        avant = _rapport(page)
        # Défilement générique, par pas, jusqu'en bas et jusqu'à stabilité de la hauteur
        hauteur = -1
        for _ in range(40):
            page.mouse.wheel(0, int(R.HAUTEUR_FENETRE * 0.8))
            page.wait_for_timeout(1500)   # exploration seulement : en production on attend des événements
            h = page.evaluate("() => document.scrollingElement.scrollHeight")
            en_bas = page.evaluate("() => Math.ceil(scrollY + innerHeight) >= document.scrollingElement.scrollHeight - 2")
            if en_bas and h == hauteur:
                break
            hauteur = h
        page.wait_for_timeout(3000)   # laisse finir les dernières photos demandées au défilement
        page.wait_for_load_state("networkidle")
        apres = _rapport(page)
        (dossier / "fiche_rendue.html").write_text(page.content(), encoding="utf-8")  # DOM après JavaScript
        page.screenshot(path=dossier / "fiche_page_entiere.png", full_page=True)
        if page.locator(R.SEL_BLOC_ANNONCE).count():
            page.locator(R.SEL_BLOC_ANNONCE).first.screenshot(path=dossier / "fiche_bloc.png")
        rapport = {"avant_defilement": avant, "apres_defilement": apres,
                   "navigateur": navigateur.version, "requetes_bloquees_robots": politesse.bloquees,
                   "compteurs": dict(politesse.compteurs)}
    (dossier / "rapport_fiche.json").write_text(json.dumps(rapport, ensure_ascii=False, indent=2), encoding="utf-8")
    (dossier / "reseau_fiche.txt").write_text("\n".join(reseau), encoding="utf-8")
    log.info("exploration écrite dans %s : rapport_fiche.json, reseau_fiche.txt, fiche_brute.html,"
             " fiche_rendue.html, fiche_bloc.png, fiche_page_entiere.png", dossier)
    print(f"Images dans le bloc : {len(avant['images_dans_bloc'])} avant défilement,"
          f" {len(apres['images_dans_bloc'])} après ; canvas : {len(apres['canvas'])} ;"
          f" bloquées par robots.txt : {len(politesse.bloquees)}")


def _rapport(page) -> dict:
    return page.evaluate(JS_RAPPORT_FICHE, R.SEL_BLOC_ANNONCE)


def explorer_connexion(chemin: str) -> None:
    """Ouvre une page de l'espace (sans se connecter) et relève ses formulaires."""
    dossier = _dossier()
    with navigateur_poli() as (_n, contexte, _p):
        page = contexte.new_page()
        page.goto(R.BASE_URL + chemin, wait_until="domcontentloaded")
        rapport = {"url_demandee": R.BASE_URL + chemin, "url_finale": page.url,
                   "formulaires": page.evaluate(JS_RAPPORT_FORMULAIRES)}
        (dossier / "connexion.html").write_text(page.content(), encoding="utf-8")
        page.screenshot(path=dossier / "connexion.png", full_page=True)
    (dossier / "rapport_connexion.json").write_text(json.dumps(rapport, ensure_ascii=False, indent=2),
                                                     encoding="utf-8")
    print(json.dumps(rapport, ensure_ascii=False, indent=2))
