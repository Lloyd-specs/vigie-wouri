#!/bin/bash
# ============================================================
# VIGIE WOURI — Mission 3 (Rôle C) — Groupe G13 — creator_8
# Script de lancement pour la soutenance
# ============================================================

set -e
cd "$(dirname "$0")"

# Couleurs
VERT='\033[0;32m'
JAUNE='\033[1;33m'
CYAN='\033[0;36m'
RESET='\033[0m'

echo -e "${CYAN}========================================${RESET}"
echo -e "${CYAN}  VIGIE WOURI — Mission 3 (Rôle C)${RESET}"
echo -e "${CYAN}  Groupe G13 — creator_8 (Lloyd-specs)${RESET}"
echo -e "${CYAN}========================================${RESET}"
echo ""

# --- Vérifier les dépendances Chromium ---
if [ ! -f /tmp/chromium_deps/usr/lib/x86_64-linux-gnu/libnspr4.so ]; then
    echo -e "${JAUNE}Installation des dépendances Chromium...${RESET}"
    mkdir -p /tmp/chromium_deps && cd /tmp/chromium_deps
    apt-get download libnspr4 libnss3=2:3.98-1build1 libasound2t64=1.2.11-1build2 2>/dev/null
    for f in *.deb; do dpkg -x "$f" .; done
    cd - > /dev/null
    echo -e "${VERT}OK${RESET}"
fi
export LD_LIBRARY_PATH="/tmp/chromium_deps/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"

# --- Menu ---
echo "Que veux-tu lancer ?"
echo ""
echo "  1) Lancer le site Wouri (serveur local)"
echo "  2) Captures des 153 annonces"
echo "  3) Espace partenaire + API statistiques"
echo "  4) Tests (30/30)"
echo "  5) Demo rapide (3 captures seulement)"
echo "  6) TOUT (site + captures + espace + tests)"
echo "  7) Voir les résultats (base SQLite)"
echo "  0) Quitter"
echo ""
read -p "Choix [1-7, 0] : " choix

case $choix in
1)
    echo -e "\n${CYAN}Lancement du serveur Wouri sur http://127.0.0.1:8000 ...${RESET}"
    python3 ../TP_Groupe_site_etudiants/wouri_marketplace/serveur.py
    ;;
2)
    echo -e "\n${CYAN}Captures des 153 annonces...${RESET}"
    python3 -m mission3 captures --dev
    ;;
3)
    echo -e "\n${CYAN}Connexion espace partenaire + rejeu API...${RESET}"
    python3 -m mission3 espace --preuves
    ;;
4)
    echo -e "\n${CYAN}Lancement des 30 tests...${RESET}"
    python3 -m pytest tests_m3/ -v
    ;;
5)
    echo -e "\n${CYAN}Demo rapide : 3 captures...${RESET}"
    python3 -m mission3 captures --dev --limite 3
    ;;
6)
    echo -e "\n${CYAN}=== EXÉCUTION COMPLÈTE ===${RESET}"

    # Vérifier si le site tourne
    if ! curl -s -o /dev/null http://127.0.0.1:8000/ 2>/dev/null; then
        echo -e "${JAUNE}Lancement du serveur Wouri en arrière-plan...${RESET}"
        python3 ../TP_Groupe_site_etudiants/wouri_marketplace/serveur.py &
        SERVEUR_PID=$!
        sleep 2
    fi

    # Base vide
    echo -e "${JAUNE}Suppression de l'ancienne base...${RESET}"
    rm -f donnees/vigie.sqlite

    # Captures
    echo -e "\n${CYAN}--- ETAPE 1 : Captures des 153 annonces ---${RESET}"
    python3 -m mission3 captures --dev

    # Espace
    echo -e "\n${CYAN}--- ETAPE 2 : Espace partenaire + API ---${RESET}"
    python3 -m mission3 espace --preuves

    # Tests
    echo -e "\n${CYAN}--- ETAPE 3 : Tests ---${RESET}"
    python3 -m pytest tests_m3/ -v

    # Résumé
    echo -e "\n${CYAN}--- RÉSUMÉ BASE SQLite ---${RESET}"
    python3 -c "
import sqlite3
db = sqlite3.connect('donnees/vigie.sqlite')
for t in ['requetes','captures','photos','controles','statistiques']:
    n = db.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]
    print(f'  {t:20s} : {n} lignes')
db.close()
"

    echo -e "\n${VERT}=== MISSION 3 TERMINÉE AVEC SUCCÈS ===${RESET}"

    if [ -n "$SERVEUR_PID" ]; then
        kill $SERVEUR_PID 2>/dev/null
    fi
    ;;
7)
    echo -e "\n${CYAN}Contenu de la base SQLite :${RESET}"
    python3 -c "
import sqlite3
db = sqlite3.connect('donnees/vigie.sqlite')
print()
for t in ['requetes','captures','photos','controles','statistiques']:
    n = db.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]
    print(f'  {t:20s} : {n} lignes')
print()
print('--- Dernières captures ---')
for r in db.execute('SELECT annonce, fichier, sha256[:16] FROM captures ORDER BY rowid DESC LIMIT 5'):
    print(f'  {r}')
print()
print('--- Derniers contrôles ---')
for r in db.execute('SELECT chemin, jeton, source FROM controles ORDER BY rowid DESC LIMIT 5'):
    print(f'  {r}')
print()
print('--- Statistiques ---')
n = db.execute('SELECT COUNT(*) FROM statistiques').fetchone()[0]
jour = db.execute('SELECT jour FROM statistiques LIMIT 1').fetchone()
print(f'  {n} valeurs pour le jour {jour[0] if jour else \"?\"}')
db.close()
"
    ;;
0)
    echo "Au revoir !"
    exit 0
    ;;
*)
    echo "Choix invalide"
    exit 1
    ;;
esac
