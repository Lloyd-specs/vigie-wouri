#!/bin/bash
# ============================================================
# Installation de l'environnement Mission 3 — Groupe G13
# A exécuter une seule fois sur une nouvelle machine
# ============================================================

set -e
cd "$(dirname "$0")"

echo "=== Installation Vigie Wouri — Mission 3 ==="

# 1. Dépendances Python
echo "[1/3] Installation des paquets Python..."
pip install --break-system-packages -q playwright httpx2 python-dotenv pytest tzdata 2>/dev/null || \
pip install -q playwright httpx2 python-dotenv pytest tzdata

# 2. Chromium pour Playwright
echo "[2/3] Installation de Chromium..."
python3 -m playwright install chromium

# 3. Dépendances système Chromium (si pas de sudo)
echo "[3/3] Dépendances Chromium (libnspr4, libnss3, libasound2)..."
if [ ! -f /tmp/chromium_deps/usr/lib/x86_64-linux-gnu/libnspr4.so ]; then
    mkdir -p /tmp/chromium_deps && cd /tmp/chromium_deps
    apt-get download libnspr4 libnss3=2:3.98-1build1 libasound2t64=1.2.11-1build2 2>/dev/null || true
    for f in *.deb; do dpkg -x "$f" . 2>/dev/null; done
    cd - > /dev/null
fi

echo ""
echo "=== Installation terminée ==="
echo "Pour lancer : ./lancer.sh"
echo "Pour VS Code : code /home/creator_8/vigie-wouri"
