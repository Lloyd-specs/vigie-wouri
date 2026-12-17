"""Génère les captures d'écran de preuve pour la soutenance Mission 3 (Rôle C)."""
import json
import sqlite3
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

PREUVES = Path("preuves")
PREUVES.mkdir(exist_ok=True)
BASE_URL = "http://127.0.0.1:8000"

def html_terminal(titre, contenu):
    """Génère une page HTML stylisée en terminal noir."""
    lignes = contenu.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    # Coloriser les lignes
    colored = []
    for line in lignes.split("\n"):
        if line.startswith("INFO"):
            colored.append(f'<span style="color:#4ec9b0">{line}</span>')
        elif line.startswith("PASSED") or "PASSED" in line:
            colored.append(f'<span style="color:#6a9955">{line}</span>')
        elif "passed" in line:
            colored.append(f'<span style="color:#6a9955;font-weight:bold">{line}</span>')
        elif line.startswith("ERROR") or "FAILED" in line:
            colored.append(f'<span style="color:#f44747">{line}</span>')
        elif line.startswith("$"):
            colored.append(f'<span style="color:#dcdcaa">{line}</span>')
        else:
            colored.append(line)
    body = "\n".join(colored)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<style>
body {{ margin:0; padding:0; background:#1e1e1e; font-family:'Cascadia Code','Fira Code',monospace; }}
.window {{ margin:20px; border-radius:8px; overflow:hidden; box-shadow:0 4px 20px rgba(0,0,0,0.5); }}
.titlebar {{ background:#323233; padding:8px 16px; display:flex; align-items:center; gap:8px; }}
.dot {{ width:12px; height:12px; border-radius:50%; }}
.dot.r {{ background:#ff5f57; }} .dot.y {{ background:#febc2e; }} .dot.g {{ background:#28c840; }}
.title {{ color:#ccc; margin-left:12px; font-size:13px; }}
.content {{ background:#1e1e1e; color:#d4d4d4; padding:16px 20px; font-size:12.5px; line-height:1.6;
            white-space:pre-wrap; word-wrap:break-word; max-width:1100px; }}
</style></head><body>
<div class="window">
  <div class="titlebar">
    <div class="dot r"></div><div class="dot y"></div><div class="dot g"></div>
    <span class="title">{titre}</span>
  </div>
  <div class="content">{body}</div>
</div></body></html>"""


def html_table(titre, headers, rows):
    """Génère un tableau HTML stylisé."""
    th = "".join(f"<th>{h}</th>" for h in headers)
    trs = ""
    for row in rows:
        tds = "".join(f"<td>{v}</td>" for v in row)
        trs += f"<tr>{tds}</tr>\n"
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<style>
body {{ margin:20px; font-family:'Segoe UI',sans-serif; background:#f5f5f5; }}
h2 {{ color:#1a1a2e; margin-bottom:12px; }}
table {{ border-collapse:collapse; width:100%; background:white; box-shadow:0 2px 8px rgba(0,0,0,0.1); border-radius:8px; overflow:hidden; }}
th {{ background:#2d3436; color:white; padding:10px 14px; text-align:left; font-size:13px; }}
td {{ padding:8px 14px; border-bottom:1px solid #eee; font-size:12.5px; font-family:monospace; }}
tr:nth-child(even) {{ background:#f8f9fa; }}
tr:hover {{ background:#e8f4fd; }}
.info {{ color:#666; margin-top:8px; font-size:12px; }}
</style></head><body>
<h2>{titre}</h2>
<table><tr>{th}</tr>{trs}</table>
<p class="info">Groupe G13 — Mission 3 (Rôle C) — creator_8 (Lloyd-specs)</p>
</body></html>"""


def html_github_commits(commits_data):
    """Génère un rendu style GitHub des commits."""
    items = ""
    for c in commits_data:
        sha = c["sha"][:7]
        msg = c["commit"]["message"].split("\n")[0]
        author = c.get("author", {}) or {}
        login = author.get("login", "?")
        email = c["commit"]["author"]["email"]
        date = c["commit"]["author"]["date"][:10]
        badge_color = "#2ea44f" if login == "Lloyd-specs" else "#586069"
        items += f"""
        <div class="commit">
          <div class="msg">{msg}</div>
          <div class="meta">
            <span class="badge" style="background:{badge_color}">{login}</span>
            <span class="email">{email}</span>
            <span class="sha">{sha}</span>
            <span class="date">{date}</span>
          </div>
        </div>"""
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<style>
body {{ margin:20px; font-family:-apple-system,'Segoe UI',sans-serif; background:#f6f8fa; }}
h2 {{ color:#24292f; }}
.commit {{ background:white; border:1px solid #d0d7de; padding:12px 16px; margin-bottom:-1px; }}
.commit:first-of-type {{ border-radius:8px 8px 0 0; }}
.commit:last-of-type {{ border-radius:0 0 8px 8px; }}
.msg {{ font-weight:600; color:#24292f; font-size:14px; margin-bottom:4px; }}
.meta {{ font-size:12px; color:#57606a; display:flex; gap:12px; align-items:center; }}
.badge {{ color:white; padding:2px 8px; border-radius:12px; font-size:11px; font-weight:600; }}
.sha {{ font-family:monospace; background:#f6f8fa; padding:2px 6px; border-radius:4px; }}
.info {{ color:#57606a; margin-top:12px; font-size:12px; }}
</style></head><body>
<h2>yvanloickano2019-cmyk/vigie-wouri — Commits</h2>
{items}
<p class="info">Repo privé — 2 contributeurs : Lloyd-specs (Rôle C) + yvanloickano2019-cmyk (Rôle A)</p>
</body></html>"""


with sync_playwright() as p:
    browser = p.chromium.launch()

    def screenshot_html(html, filename, width=1200):
        page = browser.new_page(viewport={"width": width, "height": 800})
        page.set_content(html, wait_until="networkidle")
        height = page.evaluate("document.body.scrollHeight")
        page.set_viewport_size({"width": width, "height": min(height + 40, 4000)})
        page.screenshot(path=str(PREUVES / filename), full_page=True)
        page.close()
        print(f"  ✓ {filename}")

    def screenshot_url(url, filename, width=1200):
        page = browser.new_page(viewport={"width": width, "height": 900})
        page.goto(url, wait_until="networkidle")
        page.screenshot(path=str(PREUVES / filename), full_page=True)
        page.close()
        print(f"  ✓ {filename}")

    # --- 1. Déroulement captures ---
    print("1. Captures (153 annonces)...")
    with open("/tmp/output_captures.txt") as f:
        captures_out = f.read()
    # Prendre début + fin
    lines = captures_out.strip().split("\n")
    if len(lines) > 30:
        summary = "\n".join(lines[:12] + ["", f"  ... ({len(lines)-24} lignes masquées) ...", ""] + lines[-12:])
    else:
        summary = captures_out
    screenshot_html(
        html_terminal("mission3 captures --dev  (153 annonces)", f"$ python3 -m mission3 captures --dev\n{summary}"),
        "01_captures_153_annonces.png"
    )

    # --- 2. Espace partenaire ---
    print("2. Espace partenaire...")
    with open("/tmp/output_espace.txt") as f:
        espace_out = f.read()
    screenshot_html(
        html_terminal("mission3 espace --preuves", f"$ python3 -m mission3 espace --preuves\n{espace_out}"),
        "02_espace_partenaire_api.png"
    )

    # --- 3. Tests 30/30 ---
    print("3. Tests 30/30...")
    with open("/tmp/output_tests.txt") as f:
        tests_out = f.read()
    screenshot_html(
        html_terminal("pytest tests_m3/ -v  (30/30)", f"$ python3 -m pytest tests_m3/ -v\n{tests_out}"),
        "03_tests_30_sur_30.png"
    )

    # --- 4. Base de données SQLite ---
    print("4. Tables SQLite...")
    db = sqlite3.connect("donnees/vigie.sqlite")

    for table, query, headers, fname in [
        ("captures (5 premières)", "SELECT * FROM captures LIMIT 10",
         ["id","reference","url","date_collecte","fichier","sha256","photos","non_chargees"], "04_table_captures.png"),
        ("photos (15 premières)", "SELECT * FROM photos LIMIT 15",
         ["id","reference","url_photo","largeur","date_collecte"], "05_table_photos.png"),
        ("controles (10 premiers)", "SELECT * FROM controles LIMIT 10",
         ["id","chemin","jeton","jour","source"], "06_table_controles.png"),
        ("statistiques (15 premières)", "SELECT * FROM statistiques LIMIT 15",
         ["id","jour","cle","valeur","date_releve"], "07_table_statistiques.png"),
    ]:
        rows = db.execute(query).fetchall()
        # Tronquer les valeurs longues
        truncated = []
        for row in rows:
            truncated.append([str(v)[:60] + "..." if len(str(v)) > 60 else str(v) for v in row])
        screenshot_html(html_table(f"Table {table}", headers, truncated), fname)

    # Résumé des tables
    summary_rows = []
    for t in ["requetes", "captures", "photos", "controles", "statistiques"]:
        n = db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        summary_rows.append([t, str(n)])
    screenshot_html(
        html_table("Résumé de la base vigie.sqlite", ["Table", "Nombre de lignes"], summary_rows),
        "08_resume_base_sqlite.png"
    )
    db.close()

    # --- 5. GitHub commits ---
    print("5. GitHub commits...")
    import subprocess
    r = subprocess.run([
        "curl", "-s",
        "-H", f"Authorization: token {os.environ.get('GITHUB_TOKEN', '')}",
        "https://api.github.com/repos/yvanloickano2019-cmyk/vigie-wouri/commits?per_page=6"
    ], capture_output=True, text=True)
    commits = json.loads(r.stdout)
    screenshot_html(html_github_commits(commits), "09_github_commits.png")

    # --- 6. Pages du site capturées ---
    print("6. Pages du site...")
    screenshot_url(BASE_URL + "/", "10_site_accueil.png")
    screenshot_url(BASE_URL + "/annonces/", "11_site_annonces.png")
    screenshot_url(BASE_URL + "/annonce/le-silence-de-foumban-a0001", "12_site_fiche_annonce.png")

    # --- 7. Exemple de capture PNG ---
    print("7. Exemples de captures PNG...")
    captures_dir = Path("captures/2026-12-04")
    exemples = sorted(captures_dir.glob("A*.png"))[:3]
    for i, png in enumerate(exemples):
        page = browser.new_page()
        page.goto(f"file://{png.resolve()}")
        page.screenshot(path=str(PREUVES / f"13_exemple_capture_{png.stem}.png"), full_page=True)
        page.close()
        print(f"  ✓ 13_exemple_capture_{png.stem}.png")

    browser.close()

print(f"\n=== {len(list(PREUVES.glob('*.png')))} captures d'écran générées dans {PREUVES}/ ===")
