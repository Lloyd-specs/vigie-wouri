"""Galerie d'une fiche : défilement jusqu'au chargement de toutes les photos, fin du rendu, srcset."""
from __future__ import annotations

import logging
import re
from urllib.parse import urljoin

from . import reglages as R

log = logging.getLogger("vigie.mission3")

# Une photo est « en attente » tant que son vrai fichier n'est pas arrivé : pas encore de src
# (chargement paresseux pas déclenché), src posée mais téléchargement en cours, ou src d'attente
# (petite image grise) alors que data-src / data-srcset annoncent la vraie photo.
# Une photo en erreur (par exemple bloquée par robots.txt) n'est plus en attente : elle est « en échec ».
JS_FONCTIONS = """
  const attendues = (img) => {
    const urls = [];
    if (img.dataset.src) urls.push(new URL(img.dataset.src, document.baseURI).href);
    (img.dataset.srcset || '').split(/,\\s+/).forEach(m => { const u = m.trim().split(/\\s+/)[0];
      if (u) urls.push(new URL(u, document.baseURI).href); });
    return urls;
  };
  const enAttente = (img) => {
    if (!img.getAttribute('src') || !img.complete) return true;
    const a = attendues(img);
    return a.length > 0 && !a.includes(img.currentSrc);
  };
  const chargee = (img) => !enAttente(img) && img.naturalWidth > 1 && !img.currentSrc.startsWith('data:');
"""

JS_ETAT_GALERIE = """(sel) => {""" + JS_FONCTIONS + """
  const imgs = Array.from(document.querySelectorAll(sel));
  const nom = (i) => i.getAttribute('src') || i.dataset.src || '';
  const el = document.scrollingElement;
  return {total: imgs.length,
          chargees: imgs.filter(chargee).length,
          en_attente: imgs.filter(enAttente).length,
          pas_chargees: imgs.filter(i => !chargee(i)).map(nom),
          en_bas: Math.ceil(window.scrollY + window.innerHeight) >= el.scrollHeight - 2};
}"""

JS_VISIBLES_PRETES = """(sel) => {""" + JS_FONCTIONS + """
  return Array.from(document.querySelectorAll(sel)).every(img => {
    const r = img.getBoundingClientRect();
    const visible = r.bottom > 0 && r.top < window.innerHeight && r.width > 0;
    return !visible || !enAttente(img);
  });
}"""

JS_CONTENEUR_EN_BAS = """(el) => Math.ceil(el.scrollTop + el.clientHeight) >= el.scrollHeight - 2"""

# Pour chaque photo de la galerie : srcset (img et <source> du même <picture>) et src réellement affichée.
JS_PHOTOS = """(sel) => Array.from(document.querySelectorAll(sel)).map(img => {
  const pic = img.closest('picture');
  const sources = pic ? Array.from(pic.querySelectorAll('source'))
                         .map(s => s.getAttribute('srcset') || s.dataset.srcset || '') : [];
  return {srcset: [img.getAttribute('srcset') || img.dataset.srcset || '', ...sources].filter(Boolean),
          src: img.currentSrc || img.getAttribute('src') || img.dataset.src || '',
          largeur: img.naturalWidth || null};
})"""

# Fin du rendu : polices chargées + deux images de l'écran dessinées par le navigateur.
JS_RENDU_STABLE = """() => document.fonts.ready.then(() => new Promise(ok =>
  requestAnimationFrame(() => requestAnimationFrame(() => ok(true)))))"""


def parser_srcset(srcset: str, base: str) -> list[tuple[str, int | None]]:
    """'a-400.jpg 400w, a-800.jpg 800w' -> [(url absolue, 400), (url absolue, 800)].

    Descripteur en x (1x, 2x) ou absent : largeur None.
    """
    resultat = []
    for morceau in re.split(r",\s+(?=\S)", srcset.strip()):
        morceau = morceau.strip().rstrip(",")
        if not morceau:
            continue
        parties = morceau.split()
        url = urljoin(base, parties[0])
        largeur = None
        if len(parties) > 1 and parties[1].endswith("w") and parties[1][:-1].isdigit():
            largeur = int(parties[1][:-1])
        resultat.append((url, largeur))
    return resultat


def photos_de_la_page(page) -> list[tuple[str, int | None]]:
    """Toutes les tailles de toutes les photos de la galerie, sans doublon, URL absolues."""
    base = page.url
    vues: dict[str, int | None] = {}
    for photo in page.evaluate(JS_PHOTOS, R.SEL_PHOTOS_GALERIE):
        for srcset in photo["srcset"]:
            for url, largeur in parser_srcset(srcset, base):
                vues.setdefault(url, largeur)
        if photo["src"] and not photo["src"].startswith("data:"):
            url = urljoin(base, photo["src"])
            if url not in vues:
                vues[url] = photo["largeur"]
    return list(vues.items())


def defiler_jusqu_a_tout_charger(page, tours_max: int = 80) -> dict:
    """Descend par pas de 80 % de la fenêtre, en attendant à chaque pas les photos visibles.
    S'arrête quand : bas atteint + nombre de photos stable + plus aucune photo en attente, deux fois
    de suite ; ou quand plus rien ne bouge en bas de page pendant 3 tours (photos signalées).
    Renvoie le dernier état (total, chargees, en_attente, pas_chargees)."""
    sel = R.SEL_PHOTOS_GALERIE
    pas = int(R.HAUTEUR_FENETRE * 0.8)
    precedent, stable, immobile, etat = None, 0, 0, {}
    for _ in range(tours_max):
        _attendre_photos_visibles(page, sel)
        etat = page.evaluate(JS_ETAT_GALERIE, sel)
        en_bas = etat["en_bas"]
        if R.SEL_CONTENEUR_DEFILEMENT:
            en_bas = en_bas and page.locator(R.SEL_CONTENEUR_DEFILEMENT).first.evaluate(JS_CONTENEUR_EN_BAS)
        signature = (etat["total"], etat["en_attente"])
        if en_bas and signature == precedent:
            if etat["en_attente"] == 0:
                stable += 1
                if stable >= 2:
                    break
            else:
                immobile += 1
                if immobile >= 3:
                    log.warning("%d photo(s) toujours en attente en bas de page : %s", etat["en_attente"], page.url)
                    break
        else:
            stable, immobile = 0, 0
        precedent = signature
        if R.SEL_BOUTON_SUIVANT_GALERIE:
            bouton = page.locator(R.SEL_BOUTON_SUIVANT_GALERIE).first
            if bouton.count() and bouton.is_visible() and bouton.is_enabled():
                bouton.click()
        if R.SEL_CONTENEUR_DEFILEMENT:
            page.locator(R.SEL_CONTENEUR_DEFILEMENT).first.evaluate(f"el => el.scrollBy(0, {pas})")
        else:
            page.mouse.wheel(0, pas)
    else:
        log.warning("galerie pas stabilisée après %d tours : %s", tours_max, page.url)
    if etat.get("pas_chargees"):
        log.warning("%d photo(s) non chargée(s) sur %s : %s", len(etat["pas_chargees"]), page.url,
                    etat["pas_chargees"][:5])
    page.evaluate("() => window.scrollTo(0, 0)")
    return etat


def _attendre_photos_visibles(page, sel: str, delai_ms: int = 5_000) -> None:
    """Attend (événement, pas durée fixe) que les photos visibles dans la fenêtre soient arrivées."""
    try:
        page.wait_for_function(JS_VISIBLES_PRETES, arg=sel, timeout=delai_ms, polling=100)
    except Exception:
        log.debug("photos visibles encore en attente après %d ms sur %s", delai_ms, page.url)


def attendre_fin_rendu(page) -> None:
    """Réseau calme, marqueur du site s'il existe, polices prêtes, deux images dessinées."""
    try:
        page.wait_for_load_state("networkidle", timeout=30_000)
    except Exception:
        log.info("réseau encore actif après 30 s sur %s", page.url)
    if R.SEL_MARQUEUR_RENDU_FINI:
        page.locator(R.SEL_MARQUEUR_RENDU_FINI).first.wait_for(state="attached", timeout=30_000)
    page.evaluate(JS_RENDU_STABLE)


# En-têtes collants (sticky) et bandeaux fixes HORS du bloc : sur une capture d'un bloc plus haut que
# la fenêtre, ils se posent par-dessus le titre ou le prix. On les remet dans le flux (sticky) ou on
# les cache (fixed). Rien n'est modifié DANS article.annonce.
JS_NEUTRALISER_FLOTTANTS = """(selBloc) => {
  const bloc = document.querySelector(selBloc); let n = 0;
  for (const e of document.querySelectorAll('body *')) {
    if (bloc.contains(e) || e.contains(bloc)) continue;
    const pos = getComputedStyle(e).position;
    if (pos === 'sticky') { e.style.setProperty('position', 'static', 'important'); n++; }
    else if (pos === 'fixed') { e.style.setProperty('visibility', 'hidden', 'important'); n++; }
  }
  return n;
}"""


def neutraliser_flottants(page) -> int:
    n = page.evaluate(JS_NEUTRALISER_FLOTTANTS, R.SEL_BLOC_ANNONCE)
    if n:
        log.debug("%d élément(s) collant(s) ou fixe(s) hors du bloc neutralisé(s) sur %s", n, page.url)
    return n
