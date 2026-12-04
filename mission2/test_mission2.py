from datetime import date
from schemas import ControleItem, parse_srcset_tailles, valider_annonce
from storage import VigieStorage

db = VigieStorage("test_vigie.db")

srcset_exemple = (
    "/media/img1-400.jpg 400w, "
    "/media/img1-600.jpg 600w, "
    "/media/img1-800.jpg 800w, "
    "/media/img1-1200.jpg 1200w"
)
photos = parse_srcset_tailles(srcset_exemple)

annonce_ok = valider_annonce({
    "titre": "Economie du developpement",
    "auteur": "A. Mbarga",
    "isbn": "978-2-7068-1234-5",
    "partenaire": "Librairie du Wouri",
    "prix": "8 500 FCFA",
    "etat": "Bon etat",
    "reference": "REF-001",
    "photos": [p.model_dump() for p in photos],
})

annonce_invalide = valider_annonce({
    "titre": "",
    "auteur": "Inconnu",
    "partenaire": "Partenaire X",
    "prix": -50,
    "etat": "Neuf",
    "reference": "REF-ERR",
})

if annonce_ok:
    premiere_insertion = db.enregistrer_annonce(annonce_ok)
    deuxieme_insertion = db.enregistrer_annonce(annonce_ok)
    print("Insertion 1 (attendu True):", premiere_insertion)
    print("Insertion 2 meme jour (attendu False):", deuxieme_insertion)

print("Annonce invalide rejetee proprement (attendu None):", annonce_invalide)

db.enregistrer_controle(
    ControleItem(
        chemin="/annonce/ref-001/",
        jeton="jeton-exemple-123",
        jour=date.today().isoformat(),
        source="scrapy",
    )
)
db.enregistrer_requete(
    source="scrapy",
    url="http://127.0.0.1:8000/annonces/",
    statut=200,
    octets=4096,
    duree_ms=18.5,
)

print("Total annonces en base:", db.conn.execute("SELECT COUNT(*) FROM annonces").fetchone()[0])
print("Total photos en base:", db.conn.execute("SELECT COUNT(*) FROM photos").fetchone()[0])
print("Total controles en base:", db.conn.execute("SELECT COUNT(*) FROM controles").fetchone()[0])
print("Total requetes en base:", db.conn.execute("SELECT COUNT(*) FROM requetes").fetchone()[0])
db.close()
