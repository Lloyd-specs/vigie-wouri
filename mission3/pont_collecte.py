"""Pont entre la Mission 3 et le module de collecte de la Mission 1 (rôle A).

C'est le SEUL fichier de la Mission 3 qui connaît le module d'Yvan. Le reste du code
appelle seulement les 6 fonctions ci-dessous.

- MODE = "module"   : version finale. Chaque fonction appelle le module de A
                      (6 marques A_REMPLIR : nom du module + 5 noms de fonctions de A).
- MODE = "autonome" : développement, tant que le module de A n'est pas sur GitHub.
                      Mêmes règles (User-Agent, robots.txt, Crawl-delay, Retry-After,
                      table requetes), écrites ici. À ne PAS laisser à la livraison.
"""
from __future__ import annotations

import email.utils
import os
import sqlite3
import time
import urllib.robotparser
from datetime import datetime
from zoneinfo import ZoneInfo

from . import reglages as R

MODE = "module"   # "module" = version finale via le CollecteurWouri de A
NOM_MODULE_A = "vigie.collecte"   # module Python de la Mission 1 (Yvan)

SOURCE_WOURI = "wouri"   # valeur de la colonne source de requetes : à aligner avec A
DELAI_MIN_SANS_RETRY_AFTER = 5.0   # imposé : au moins 5 s si Retry-After est absent
ESSAIS_MAX = 4


# ---------------------------------------------------------------------------
# Règle commune : combien attendre après 429 ou 503 (testée dans tests/)
# ---------------------------------------------------------------------------
def attente_avant_reprise(retry_after: str | None, essai: int) -> float:
    """Secondes à attendre avant de réessayer.

    - Retry-After en secondes ("7") ou en date HTTP : on le respecte ;
    - absent ou illisible : 5 s, puis 10 s, puis 20 s (délai augmenté à chaque essai).
    """
    if retry_after:
        valeur = retry_after.strip()
        if valeur.isdigit():
            return float(valeur)
        try:
            quand = email.utils.parsedate_to_datetime(valeur)
            return max(0.0, quand.timestamp() - time.time())
        except (TypeError, ValueError):
            pass
    return DELAI_MIN_SANS_RETRY_AFTER * (2 ** (essai - 1))


# ---------------------------------------------------------------------------
# Les 6 fonctions utilisées par la Mission 3
# ---------------------------------------------------------------------------
def user_agent() -> str:
    """User-Agent imposé vers Wouri : VigieWouri/1.0 (+CODE_GROUPE; email)."""
    if MODE == "module":
        return _collecteur().user_agent
    code = _env_obligatoire("WOURI_GROUPE")
    email_contact = _env_obligatoire("VIGIE_CONTACT")
    return f"VigieWouri/1.0 (+{code}; {email_contact})"


def autorise(url: str) -> bool:
    """True si robots.txt autorise l'URL pour notre User-Agent (lu avant la 1re requête)."""
    if MODE == "module":
        c = _collecteur()
        return c.robots.can_fetch(c.user_agent, url)
    return _robots().can_fetch(user_agent(), url)


def delai_entre_requetes() -> float:
    """Pause entre deux requêtes vers Wouri (Crawl-delay du robots.txt, 1 s)."""
    if MODE == "module":
        return _collecteur().delai
    return float(_robots().crawl_delay(user_agent()) or 1.0)


def journaliser(url: str, statut: int, octets: int, duree_ms: int) -> None:
    """Une ligne dans la table requetes(source, url, statut, octets, duree_ms, date)."""
    if MODE == "module":
        mod = _module_a()
        c = _collecteur()
        mod.journaliser(c.base, SOURCE_WOURI, url, statut, octets, duree_ms)
        return
    R.CHEMIN_BASE.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(R.CHEMIN_BASE)
    try:
        db.execute("PRAGMA busy_timeout = 10000")
        db.execute(
            "CREATE TABLE IF NOT EXISTS requetes(source TEXT, url TEXT, statut INTEGER,"
            " octets INTEGER, duree_ms INTEGER, date TEXT)"
        )
        db.execute(
            "INSERT INTO requetes(source, url, statut, octets, duree_ms, date) VALUES (?, ?, ?, ?, ?, ?)",
            (SOURCE_WOURI, url, statut, octets, duree_ms, maintenant_iso()),
        )
        db.commit()
    finally:
        db.close()


def get_json(url: str, params: dict | None, entetes: dict, cookies: dict) -> tuple[int, object, int]:
    """GET par le client HTTP de la Mission 1. Renvoie (statut, json ou None, octets).

    Les reprises sur 429/503 sont faites ici (mode autonome) ou par le module de A.
    """
    if MODE == "module":
        mod = _module_a()
        c = _collecteur()
        all_headers = {"User-Agent": c.user_agent, **entetes}
        dernier = None
        for essai in range(1, ESSAIS_MAX + 1):
            if not autorise(url):
                raise PermissionError(f"robots.txt interdit {url}")
            c._attendre_son_tour()
            debut = time.perf_counter()
            rep = c.client.get(url, params=params, headers=all_headers, cookies=cookies)
            duree = int((time.perf_counter() - debut) * 1000)
            mod.journaliser(c.base, SOURCE_WOURI, str(rep.url), rep.status_code,
                            len(rep.content), duree)
            dernier = rep
            if rep.status_code in (429, 503) and essai < ESSAIS_MAX:
                pause = mod.lire_retry_after(rep)
                if pause is None:
                    pause = DELAI_MIN_SANS_RETRY_AFTER * (2 ** (essai - 1))
                c.pause_jusqua = time.monotonic() + pause
                continue
            break
        return dernier.status_code, _json_ou_none(dernier), len(dernier.content)
    import httpx2  # même API que httpx

    dernier = None
    for essai in range(1, ESSAIS_MAX + 1):
        if not autorise(url):
            raise PermissionError(f"robots.txt interdit {url}")
        time.sleep(delai_entre_requetes())
        debut = time.perf_counter()
        with httpx2.Client(timeout=30, follow_redirects=False, cookies=cookies,
                           headers={"User-Agent": user_agent()}) as client:
            rep = client.get(url, params=params, headers=entetes)
        duree = int((time.perf_counter() - debut) * 1000)
        journaliser(str(rep.url), rep.status_code, len(rep.content), duree)
        dernier = rep
        if rep.status_code in (429, 503) and essai < ESSAIS_MAX:
            time.sleep(attente_avant_reprise(rep.headers.get("Retry-After"), essai))
            continue
        break
    return dernier.status_code, _json_ou_none(dernier), len(dernier.content)


# ---------------------------------------------------------------------------
# Outils internes – mode module (singleton CollecteurWouri de A)
# ---------------------------------------------------------------------------
_collecteur_cache = None


def _collecteur():
    """Crée une seule fois le CollecteurWouri d'Yvan, avec robots.txt pré-chargé."""
    global _collecteur_cache
    if _collecteur_cache is None:
        mod = _module_a()
        from vigie.config import charger_config
        from vigie.base import ouvrir_base
        config = charger_config()
        base = ouvrir_base(R.CHEMIN_BASE)
        c = mod.CollecteurWouri(config, base)
        c._charger_robots()   # charge robots.txt + Crawl-delay sans requête inutile
        _collecteur_cache = c
    return _collecteur_cache


def _module_a():
    import importlib
    return importlib.import_module(NOM_MODULE_A)


# ---------------------------------------------------------------------------
# Mode autonome
# ---------------------------------------------------------------------------
_robots_cache: urllib.robotparser.RobotFileParser | None = None


def _robots() -> urllib.robotparser.RobotFileParser:
    """Lit robots.txt une seule fois, avant toute autre requête, avec notre User-Agent."""
    global _robots_cache
    if _robots_cache is None:
        import urllib.request
        url = R.BASE_URL + "/robots.txt"
        debut = time.perf_counter()
        req = urllib.request.Request(url, headers={"User-Agent": user_agent()})
        with urllib.request.urlopen(req, timeout=15) as rep:
            texte = rep.read()
            statut = rep.status
        journaliser(url, statut, len(texte), int((time.perf_counter() - debut) * 1000))
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(texte.decode("utf-8", "replace").splitlines())
        _robots_cache = rp
    return _robots_cache


def _env_obligatoire(nom: str) -> str:
    valeur = os.getenv(nom)
    if not valeur:
        raise SystemExit(f"Variable {nom} absente du fichier .env")
    return valeur


def _json_ou_none(rep):
    try:
        return rep.json()
    except ValueError:
        return None


def maintenant_iso() -> str:
    return datetime.now(ZoneInfo(R.FUSEAU)).isoformat(timespec="seconds")


def jour_douala() -> str:
    return datetime.now(ZoneInfo(R.FUSEAU)).date().isoformat()
