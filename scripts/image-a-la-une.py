#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Image à la une 1200×630 d'un article perfsystemique.fr (23/12/2026, demande de Jean-Michel).

  python3 scripts/image-a-la-une.py --titre "…" --slug <slug> --date AAAA-MM-JJ --sortie <png> [--photo <nom>]

Photo ENTIÈRE à droite (jamais recadrée : aucun visage coupé ni couvert), titre et logo à gauche.
Choix de la photo : --photo (nom dans production/images/banque/), sinon celle que USAGE.json donne à
la publication du jour, sinon une photo de la banque tirée du slug (toujours la même pour un article).
Rendu par Chrome sans écran (présent sur les machines GitHub). Affiche le nom de la photo retenue.
"""
import argparse, hashlib, html, json, os, pathlib, shutil, struct, subprocess, sys, tempfile

RACINE = pathlib.Path(__file__).resolve().parent.parent
BANQUE = RACINE / "production" / "images" / "banque"
LOGO = RACINE / "public" / "logo-perfeco-site.svg"


def dimensions(p):
    """Largeur et hauteur d'un JPEG, sans dépendance."""
    b, i = p.read_bytes(), 2
    while i < len(b) - 9:
        if b[i] != 0xFF:
            i += 1
            continue
        m, n = b[i + 1], struct.unpack(">H", b[i + 2:i + 4])[0]
        if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
            h, l = struct.unpack(">HH", b[i + 5:i + 9])
            return l, h
        i += 2 + n
    raise ValueError(f"JPEG illisible : {p}")


def choisir(nom, date, slug):
    if nom:
        p = BANQUE / os.path.basename(nom)
        if p.is_file():
            return p
        print(f"photo « {nom} » absente de la banque : choix automatique", file=sys.stderr)
    usage = json.loads((BANQUE / "USAGE.json").read_text(encoding="utf-8"))
    lignes = usage if isinstance(usage, list) else next((v for v in usage.values() if isinstance(v, list)), [])
    candidats = [BANQUE / x["photo"] for x in lignes if x.get("date_prevue") == date]
    portraits = [p for p in candidats if p.is_file() and dimensions(p)[0] < dimensions(p)[1]]
    if portraits:
        return portraits[0]
    toutes = [p for p in sorted(BANQUE.glob("*.jpg")) if dimensions(p)[0] < dimensions(p)[1]]
    return toutes[int(hashlib.sha256(slug.encode()).hexdigest(), 16) % len(toutes)]


def main():
    a = argparse.ArgumentParser()
    for x in ("titre", "slug", "date", "sortie"):
        a.add_argument("--" + x, required=True)
    a.add_argument("--photo", default="")
    o = a.parse_args()
    photo = choisir(o.photo, o.date, o.slug)
    l, h = dimensions(photo)
    lp = min(600, round(630 * l / h))       # portrait : toute la hauteur ; paysage : 600 px de large
    titre = html.escape(o.titre).replace(" :", "&nbsp;:").replace(" ?", "&nbsp;?").replace(" !", "&nbsp;!")
    page = f"""<!DOCTYPE html><html lang="fr"><head><meta charset="UTF-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1200px;height:630px;overflow:hidden;background:#001D9F;font-family:Arial,'Liberation Sans',sans-serif;display:flex}}
.texte{{width:{1200 - lp}px;height:630px;padding:56px 56px 48px;display:flex;flex-direction:column;justify-content:space-between}}
.trait{{width:96px;height:10px;background:#FBAA16}}
h1{{color:#fff;font-weight:700;line-height:1.16;font-size:66px;text-wrap:balance}}
.logo{{width:250px;filter:brightness(0) invert(1)}}
.photo{{width:{lp}px;height:630px;display:flex;align-items:center}}
.photo img{{width:100%;display:block}}
</style></head><body>
<div class="texte"><div class="trait"></div><h1>{titre}</h1><img class="logo" src="{LOGO.as_uri()}"></div>
<div class="photo"><img src="{photo.as_uri()}"></div>
<script>const t=document.querySelector('h1');let s=66;while((t.offsetHeight>370||t.scrollWidth>t.clientWidth)&&s>36)t.style.fontSize=(--s)+'px';</script>
</body></html>"""
    chrome = next((c for c in (os.environ.get("CHROME_BIN"), shutil.which("google-chrome"), shutil.which("chromium"),
                               "C:/Program Files/Google/Chrome/Application/chrome.exe") if c and os.path.exists(c)), None)
    if not chrome:
        sys.exit("Chrome introuvable : image non produite.")
    sortie = pathlib.Path(o.sortie).resolve()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        f = pathlib.Path(d) / "page.html"
        f.write_text(page, encoding="utf-8")
        commande = [chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
                        f"--user-data-dir={d}/profil", "--window-size=1200,630", "--virtual-time-budget=3000",
                        f"--screenshot={sortie}", f.as_uri()]
        # Chrome peut photographier la page avant la fin du tracé (photo tronquée, vu le 23/12/2026) :
        # on n'accepte que deux rendus successifs strictement identiques.
        b = b""
        for _ in range(6):
            subprocess.run(commande, check=True, timeout=60, capture_output=True)
            avant, b = b, sortie.read_bytes()
            if avant == b:
                break
        else:
            sys.exit("rendu instable : image non produite.")
    if struct.unpack(">II", b[16:24]) != (1200, 630) or len(b) < 60000:
        sys.exit(f"image non conforme : {len(b)} octets")
    print(photo.name)


if __name__ == "__main__":
    main()
