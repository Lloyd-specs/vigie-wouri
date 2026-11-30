# Mission 3 (rôle C) : navigateur piloté et captures

Le guide pas à pas est dans le document « Vigie Wouri, Role C (Mission 3) step-by-step guide ».

## Commandes (depuis la racine du dépôt, venv activé)

```
python -m mission3 reglages                          # réglages encore à remplir
python -m mission3 explorer http://127.0.0.1:8000/annonce/XXX   # étape 1 : relevé d'une fiche
python -m mission3 explorer-connexion /espace/       # étape 1 : relevé du formulaire de connexion
python -m mission3 captures --dev --limite 3         # étapes 2 à 6 sur mission3/fiches_dev.txt
python -m mission3 captures                          # étapes 2 à 6 sur toute la table annonces de B
python -m mission3 espace --preuves                  # étapes 7 et 8 (+ 2 requêtes de preuve)
python -m pytest -q tests                            # tests sans le site
```

## Fichiers

| Fichier | Rôle |
| --- | --- |
| `reglages.py` | toutes les valeurs relevées sur le site (`A_REMPLIR`) |
| `pont_collecte.py` | seul lien avec le module de la Mission 1 (A) |
| `navigateur.py` | Chromium aux réglages fixes ; robots.txt, Crawl-delay, 429/503, table requetes |
| `galerie.py` | défilement, fin du rendu, srcset, en-têtes collants |
| `captures.py` | boucle sur les fiches, capture de `article.annonce`, tables captures / photos / controles |
| `espace.py` | connexion (champ csrf), rejeu de `/espace/api/statistiques`, table statistiques |
| `explorer.py` | relevés de l'étape 1 dans `explorations/` |

## À ajouter au dépôt commun (avec A)

`.gitignore` :
```
.env
captures/
explorations/
journaux/
```

`.env.example` :
```
VIGIE_CODE_GROUPE=G00
VIGIE_EMAIL=prenom.nom@exemple.cm
WOURI_PARTENAIRE_IDENTIFIANT=
WOURI_PARTENAIRE_MOT_DE_PASSE=
```

`requirements.txt` :
```
playwright>=1.65
python-dotenv
httpx2
pytest
tzdata
```
(`tzdata` : indispensable sous Windows pour le fuseau Africa/Douala.)
