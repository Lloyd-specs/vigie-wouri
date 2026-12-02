import os

try:  # lit le fichier .env (absent de Git) s'il existe
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BOT_NAME = "wouri_scraper"
SPIDER_MODULES = ["wouri_scraper.spiders"]
NEWSPIDER_MODULE = "wouri_scraper.spiders"

# --- Regles du sujet ---
ROBOTSTXT_OBEY = True
DOWNLOAD_DELAY = 1
CONCURRENT_REQUESTS_PER_DOMAIN = 1
RETRY_TIMES = 3

# Code de groupe et email de contact : a mettre dans le fichier .env (jamais dans Git).
# A ADAPTER : verifie les noms exacts des variables dans le .env.example de Yvan.
_CODE = os.environ.get("CODE_GROUPE", "CODE_GROUPE_A_DEFINIR")
_EMAIL = os.environ.get("EMAIL_CONTACT", "EMAIL_A_DEFINIR")
USER_AGENT = f"VigieWouri/1.0 (+{_CODE}; {_EMAIL})"

# --- Base commune (meme fichier SQLite que le module de Yvan) ---
VIGIE_DB = os.environ.get("VIGIE_DB", "vigie.db")
REJETS_LOG = "rejets_annonces.log"

ITEM_PIPELINES = {"wouri_scraper.pipelines.SqlitePipeline": 300}
if os.environ.get("LOG_REQUETES", "1") == "1":
    DOWNLOADER_MIDDLEWARES = {"wouri_scraper.middlewares.RequetesLogMiddleware": 543}

LOG_LEVEL = "INFO"
FEED_EXPORT_ENCODING = "utf-8"
