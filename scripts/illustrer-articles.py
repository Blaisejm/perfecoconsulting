#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pose l'image à la une sur des articles perfsystemique.fr DÉJÀ publiés (23/12/2026).
Lit automation-agent/images-a-la-une.json ({"articles": [{"id", "photo"}]}). Ne touche qu'au champ
featured_media, jamais au texte ni à la date (sauf « retirer_image_du_corps » : image en tête du texte). Un article qui a déjà une image est laissé tel quel
(le retrait de l'image du texte se fait au passage suivant celui qui pose l'image à la une).
env WP_LOGIN, WP_APP_PASSWORD."""
import base64, html, json, os, pathlib, re, subprocess, sys, tempfile, urllib.request

ICI = pathlib.Path(__file__).resolve().parent
SITE = "https://perfsystemique.fr/wp-json/wp/v2"
AUTH = "Basic " + base64.b64encode(f"{os.environ['WP_LOGIN']}:{os.environ['WP_APP_PASSWORD']}".encode()).decode()


def wp(chemin, donnees=None, entetes=None):
    if isinstance(donnees, dict):
        donnees = json.dumps(donnees).encode()
        entetes = {"Content-Type": "application/json; charset=utf-8"}
    r = urllib.request.Request(SITE + chemin, data=donnees, headers={"Authorization": AUTH, "User-Agent": "Mozilla/5.0", **(entetes or {})})
    with urllib.request.urlopen(r, timeout=60) as f:
        return json.load(f)


faits, deja, ko = [], [], []
for a in json.loads((ICI.parent / "automation-agent" / "images-a-la-une.json").read_text(encoding="utf-8"))["articles"]:
    try:
        p = wp(f"/posts/{a['id']}?context=edit")
        if p["featured_media"]:
            brut = p["content"]["raw"]
            if a.get("retirer_image_du_corps") and "<img" in brut[:800]:   # en tête du texte : double emploi
                print("Début stocké :", brut[:300])
                net = re.sub(r"<img[^>]*>", "", brut, count=1)
                net = re.sub(r"<(p|figure)[^>]*>\s*</\1>\s*", "", net, count=1)
                wp(f"/posts/{p['id']}", {"content": net})
                relu = wp(f"/posts/{p['id']}?context=edit")
                if "<img" in relu["content"]["raw"][:800] or len(brut) - len(relu["content"]["raw"]) > 400:
                    raise ValueError("retrait de l'image du texte non conforme")
                faits.append(f"{p['id']} (image du texte retirée)")
                continue
            deja.append(p["id"])
            continue
        titre = html.unescape(p["title"]["raw"])
        with tempfile.TemporaryDirectory() as d:
            png = pathlib.Path(d) / "une.png"
            subprocess.run([sys.executable, str(ICI / "image-a-la-une.py"), "--titre", titre, "--slug", p["slug"],
                            "--date", p["date"][:10], "--photo", a["photo"], "--sortie", str(png)], check=True)
            m = wp("/media", png.read_bytes(), {"Content-Type": "image/png",
                   "Content-Disposition": f'attachment; filename="une-{p["slug"]}.png"'})
        wp(f"/media/{m['id']}", {"alt_text": titre, "title": titre})
        wp(f"/posts/{p['id']}", {"featured_media": m["id"]})
        corps = p["content"]["raw"]
        lu = wp(f"/posts/{p['id']}?context=edit")
        intact = all(lu[c] == p[c] for c in ("date", "slug", "status")) and lu["content"]["raw"] == corps
        if lu["featured_media"] != m["id"] or not intact:
            raise ValueError("relecture non conforme")
        faits.append(p["id"])
    except Exception as e:
        ko.append(f"{a['id']} ({type(e).__name__} {e})")
print(f"::{'error' if ko else 'notice'} title=Images à la une::posées {faits} ; déjà illustrés {deja} ; échecs {ko}")
sys.exit(1 if ko else 0)
