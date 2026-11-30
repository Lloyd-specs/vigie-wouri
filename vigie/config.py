# On importe les deux outils
import os
from dotenv import load_dotenv

# 1. Lire le fichier .env et charger ses valeurs en mémoire
load_dotenv()

# 2. Récupérer deux valeurs par leur nom
groupe = os.getenv("WOURI_GROUPE")
contact = os.getenv("VIGIE_CONTACT")

# 3. Les afficher pour vérifier
print("Code du groupe :", groupe)
print("Contact :", contact)