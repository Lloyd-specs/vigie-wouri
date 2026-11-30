# Vigie Wouri Marketplace

TP de groupe, Master 1 IABD, KEYCE, 2026-2027.

## Installation (Windows)

1. Cloner le dépôt, puis entrer dans le dossier.
2. Créer et activer l'environnement virtuel :

       python -m venv .venv
       .venv\Scripts\activate

3. Installer les bibliothèques :

       pip install -r requirements.txt

4. Copier `.env.example` en `.env`, puis y mettre vos vraies valeurs (code du groupe, mot de passe, VOTRE email).

## Lancer

Le site Wouri doit tourner sur http://127.0.0.1:8000 (dans un autre dossier, hors de ce dépôt).

    python -m vigie.collecte

## Organisation du code

- `vigie/config.py` : lecture du fichier .env
- `vigie/base.py` : base SQLite (table requetes)
- `vigie/collecte.py` : module de collecte (mission 1)