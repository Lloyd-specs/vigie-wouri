import os
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]      # racine du depot (contient vigie/ et .env)
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

try:  # .env commun a la racine du depot (absent de Git)
    from dotenv import load_dotenv
    load_dotenv(RACINE / ".env")
except ImportError:
    pass

BOT_NAME = "wouri_scraper"
SPIDER_MODULES = ["wouri_scraper.spiders"]
NEWSPIDER_MODULE = "wouri_scraper.spiders"

# --- Regles du sujet ---
ROBOTSTXT_OBEY = True
DOWNLOAD_DELAY = 1
CONCURRENT_REQUESTS = 1
CONCURRENT_REQUESTS_PER_DOMAIN = 1
RETRY_TIMES = 3

# User-Agent : la requete reelle est envoyee par le module de Yvan (vigie/collecte.py),
# qui construit lui-meme "VigieWouri/1.0 (+CODE; email)" depuis le .env.
# Cette valeur ne sert qu'a Scrapy pour lire robots.txt.
_CODE = os.environ.get("WOURI_GROUPE", "G00")
_EMAIL = os.environ.get("VIGIE_CONTACT", "EMAIL_A_DEFINIR")
USER_AGENT = f"VigieWouri/1.0 (+{_CODE}; {_EMAIL})"

# --- Base commune du groupe (la meme que le module de Yvan) ---
VIGIE_DB = os.environ.get("VIGIE_DB", str(RACINE / "donnees" / "vigie.sqlite"))
Path(VIGIE_DB).parent.mkdir(parents=True, exist_ok=True)
REJETS_LOG = "rejets_annonces.log"

# Regle 4 : toutes les requetes passent par le module de collecte de la Mission 1
DOWNLOADER_MIDDLEWARES = {"wouri_scraper.middlewares.CollecteMiddleware": 543}
ITEM_PIPELINES = {"wouri_scraper.pipelines.SqlitePipeline": 300}

MEMUSAGE_ENABLED = False   # extension indisponible sous Windows
LOG_LEVEL = "INFO"
FEED_EXPORT_ENCODING = "utf-8"
