"""Point d'entrée de la Mission 3.

  python -m mission3 reglages                 liste les réglages encore à remplir
  python -m mission3 explorer URL_FICHE       étape 1 : relevé d'une fiche (avant de remplir)
  python -m mission3 explorer-connexion /espace/   étape 1 : relevé du formulaire de connexion
  python -m mission3 captures --dev --limite 3     étapes 2 à 6 sur mission3/fiches_dev.txt
  python -m mission3 captures                 étapes 2 à 6 sur toutes les annonces de B
  python -m mission3 espace [--preuves]       étapes 7 et 8

Code de sortie 0 = succès, 1 = au moins une erreur (pour la Mission 6 de A).
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time

from . import reglages as R


class FormatJSON(logging.Formatter):
    def format(self, record):
        evt = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "niveau": record.levelname,
               "module": "mission3", "msg": record.getMessage()}
        return json.dumps(evt, ensure_ascii=False)


def configurer_journaux() -> None:
    R.DOSSIER_JOURNAUX.mkdir(parents=True, exist_ok=True)
    fichier = logging.FileHandler(R.DOSSIER_JOURNAUX / "mission3.jsonl", encoding="utf-8")
    fichier.setFormatter(FormatJSON())
    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    log = logging.getLogger("vigie")
    log.setLevel(logging.INFO)
    log.addHandler(fichier)
    log.addHandler(console)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m mission3")
    sous = parser.add_subparsers(dest="commande", required=True)
    sous.add_parser("reglages")
    p = sous.add_parser("explorer"); p.add_argument("url")
    p = sous.add_parser("explorer-connexion"); p.add_argument("chemin", nargs="?", default="/espace/")
    p = sous.add_parser("captures")
    p.add_argument("--dev", action="store_true", help="fiches de mission3/fiches_dev.txt au lieu de la table annonces")
    p.add_argument("--limite", type=int, default=None)
    p = sous.add_parser("espace"); p.add_argument("--preuves", action="store_true")
    args = parser.parse_args(argv)

    if args.commande == "reglages":
        restants = R.valeurs_a_remplir()
        print("Réglages encore à remplir :", ", ".join(restants) if restants else "aucun")
        return 0

    configurer_journaux()
    if args.commande == "explorer":
        from .explorer import explorer_fiche
        explorer_fiche(args.url)
        return 0
    if args.commande == "explorer-connexion":
        from .explorer import explorer_connexion
        explorer_connexion(args.chemin)
        return 0
    if args.commande == "captures":
        from .captures import capturer_toutes
        bilan = capturer_toutes(dev=args.dev, limite=args.limite)
        return 1 if bilan["erreurs"] or not bilan["captures"] else 0
    if args.commande == "espace":
        from .espace import collecter_statistiques
        collecter_statistiques(preuves=args.preuves)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
