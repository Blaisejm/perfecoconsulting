#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CONTRÔLE VISUEL OBLIGATOIRE des publications, avant ET après diffusion.
Demande de Jean-Michel, 23/12/2026 : « autoriser et même forcer le contrôle visuel des publications
avant et après diffusion […] corriger toute publication où les personnes ne sont pas ou peu visibles,
les logos ou textes sont trop petits ou pas assez lisibles ». Mode d'emploi : CONTROLE-VISUEL.md.

  a-controler                    images en file sans contrôle valable + publications jamais revues en ligne
  mesurer <png> [--sortie DIR]   mesures + aperçu à la taille d'un téléphone (360 px), à REGARDER (Read)
  valider --image <png> --visages N --degages N --logo-largeur PCT --textes ok --contraste ok
          --cadrage ok --par <routine> [--interieure] [--note "…"]
  apres   --publication <id> --canal <canal> --verdict ok|defaut|inaccessible|meme_visuel --par <routine>
          [--visages N --degages N] [--constat "…"]

Un contrôle est attaché à l'EMPREINTE du fichier : une image réexportée doit être recontrôlée.
Registre : automation-agent/controles-visuels/<date>-<format>.json (un fichier par publication, pour
que deux routines ne se gênent pas). scripts/controle-pipeline.mjs le relit chaque jour à 16h00 NC.
Codes de sortie : 0 rien à signaler ; 1 il reste du travail ou un défaut ; 2 mauvais usage.
"""
import argparse
import datetime
import glob
import hashlib
import json
import os
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
REGISTRE = os.path.join(ICI, "controles-visuels")
FORMATS = ("mardi", "jeudi", "vendredi")
DEPUIS = "2026-12-23"            # rien d'antérieur n'est réclamé
VIDE_MAX = 8.0                   # % de la hauteur (règle v-2026-12-21-01)
LOGO_MIN = 18.0                  # % de la largeur (A-2026-11-22-08)
BASES = ("https://www.perfeco.nc/slides/", "https://perfeco.nc/slides/")


def nc():
    return datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=11)


def lire(p):
    with open(p, encoding="utf-8-sig") as f:
        return json.load(f)


def ecrire(ident, data):
    os.makedirs(REGISTRE, exist_ok=True)
    with open(os.path.join(REGISTRE, f"{ident}.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def fiche(ident):
    p = os.path.join(REGISTRE, f"{ident}.json")
    return lire(p) if os.path.exists(p) else {"publication": ident, "avant": {}, "apres": {}}


def empreinte(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def images_de(noeud):
    """Toutes les images du site citées dans une file, dans l'ordre, sans doublon."""
    vues = []

    def aller(n):
        if isinstance(n, dict):
            for v in n.values():
                aller(v)
        elif isinstance(n, list):
            for v in n:
                aller(v)
        elif isinstance(n, str) and n.startswith(BASES) and n.lower().endswith((".png", ".jpg", ".jpeg")):
            chemin = "slides/" + n.split("/slides/", 1)[1]
            if chemin not in vues:
                vues.append(chemin)
    aller(noeud)
    return vues


def files():
    """(identifiant, date, [images]) de chaque file ou staging dont la date n'est pas passée."""
    auj = nc().strftime("%Y-%m-%d")
    par_id = {}
    for fmt in FORMATS:
        for p in sorted(glob.glob(os.path.join(RACINE, "automation-queue", f"{fmt}*.json"))):
            nom = os.path.basename(p)
            if nom != f"{fmt}.json" and not nom.endswith("-pret.json"):
                continue
            d = lire(p)
            date = d.get("date_prevue") or ""
            if date >= auj:
                par_id[f"{date}-{fmt}"] = (date, images_de(d))
    return [(i, d, im) for i, (d, im) in sorted(par_id.items())]


def liste_json():
    """Pour scripts/controle-pipeline.mjs : une seule définition de « contrôlé », ici."""
    avant, apres_ = [], []
    for ident, date, images in files():
        faits = fiche(ident)["avant"]
        ko = []
        for c in images:
            p = os.path.join(RACINE, "public", *c.split("/"))
            if not os.path.exists(p) or faits.get(c, {}).get("sha256") != empreinte(p):
                ko.append(c)
        avant.append({"id": ident, "date": date, "images": len(images), "sans_controle": ko})
    for ident, manque in publications_a_revoir():
        apres_.append({"id": ident, "canaux": manque})
    print(json.dumps({"avant": avant, "apres": apres_}, ensure_ascii=False))
    return 0


def publications_a_revoir():
    auj = nc().strftime("%Y-%m-%d")
    toutes = lire(os.path.join(ICI, "publications.json"))["publications"]
    # Le jeudi est repris sur Facebook deux jours après, sauf si la veille éco (vendredi férié) prend ce samedi.
    veilles = {p["date_nc"] for p in toutes if p.get("format") == "vendredi"}
    for p in toutes:
        if p.get("format") not in FORMATS or not DEPUIS <= p["date_nc"] <= auj:
            continue
        if not str(p.get("statut")).startswith("publie"):
            continue
        faits = fiche(p["id"])["apres"]
        canaux = list(p.get("canaux", []))
        reprise = (datetime.date.fromisoformat(p["date_nc"]) + datetime.timedelta(days=2)).isoformat()
        if p["format"] == "jeudi" and reprise <= auj and reprise not in veilles:
            canaux = [c for c in canaux if c != "facebook"] + ["facebook_samedi"]
        manque = [c for c in canaux if faits.get(c, {}).get("verdict") in (None, "inaccessible")]
        if manque:
            yield p["id"], manque


def a_controler(o):
    if o.json:
        return liste_json()
    reste = 0
    print("AVANT DIFFUSION — images en file")
    for ident, _date, images in files():
        faits = fiche(ident)["avant"]
        for chemin in images:
            p = os.path.join(RACINE, "public", *chemin.split("/"))
            if not os.path.exists(p):
                etat = "FICHIER ABSENT du dépôt"
            elif chemin not in faits:
                etat = "JAMAIS CONTRÔLÉE"
            elif faits[chemin]["sha256"] != empreinte(p):
                etat = "MODIFIÉE depuis son contrôle"
            else:
                print(f"  ok   {ident}  {chemin}")
                continue
            reste += 1
            print(f"  >>   {ident}  public/{chemin}  : {etat}")
    print("APRÈS DIFFUSION — publications parties, à regarder sur la vraie page")
    for ident, manque in publications_a_revoir():
        reste += 1
        print(f"  >>   {ident}  : {', '.join(manque)}")
    print("Tout est contrôlé." if not reste else f"{reste} contrôle(s) à faire.")
    return 1 if reste else 0


def pillow():
    """Même secours que apercu-recadrage.py : Pillow est cassé dans le conteneur des routines cloud."""
    try:
        from PIL import Image
        return Image
    except Exception as e:
        if os.environ.get("CONTROLE_VISUEL_VENV"):
            sys.exit(f"ERREUR : Pillow inutilisable même dans l'environnement temporaire : {e}")
        venv = os.path.join(tempfile.gettempdir(), "apercu-recadrage-venv")
        py = os.path.join(venv, "Scripts" if os.name == "nt" else "bin", "python")
        if not os.path.exists(py):
            subprocess.run([sys.executable, "-m", "venv", venv], check=True)
        subprocess.run([py, "-m", "pip", "install", "-q", "pillow"], check=True)
        env = dict(os.environ, CONTROLE_VISUEL_VENV="1")
        env.pop("PYTHONPATH", None)
        sys.exit(subprocess.run([py, "-I", "-X", "utf8", os.path.abspath(__file__), *sys.argv[1:]], env=env).returncode)


def mesures(p):
    im = pillow().open(p).convert("RGB")
    w, h = im.size
    t = im.resize((300, max(1, round(300 * h / w))))
    tw, th = t.size
    px = t.load()

    def aplat_bleu(y):
        r0, v0, b0 = px[2, y]
        if not (b0 > 80 and b0 > r0 + 40 and b0 > v0 + 30):
            return False
        return all(max(abs(px[x, y][0] - r0), abs(px[x, y][1] - v0), abs(px[x, y][2] - b0)) <= 12 for x in range(2, tw - 2))

    vides, debut = [], None
    for y in range(th + 1):
        if y < th and aplat_bleu(y):
            debut = y if debut is None else debut
        elif debut is not None:
            vides.append((debut, y))
            debut = None
    pire = max(((b - a) * 100 / th for a, b in vides), default=0.0)
    bloc = None                                # largeur du dernier bloc posé sur l'aplat = le logo, en général
    if len(vides) >= 2 and vides[-1][1] == th:
        haut, bas = vides[-2][1], vides[-1][0]
        fond = px[2, min(bas, th - 1)]
        cols = [x for x in range(tw) for y in range(haut, bas) if sum(abs(px[x, y][k] - fond[k]) for k in range(3)) > 120]
        if cols:
            bloc = (max(cols) - min(cols) + 1) * 100 / tw
    return im, {"largeur": w, "hauteur": h, "aplat_vide_pct": round(pire, 1),
                "dernier_bloc_pct": round(bloc, 1) if bloc else None}


def mesurer(o):
    im, m = mesures(o.image)
    dossier = o.sortie or tempfile.mkdtemp(prefix="controle-visuel-")
    os.makedirs(dossier, exist_ok=True)
    tel = os.path.join(dossier, os.path.splitext(os.path.basename(o.image))[0] + "-telephone.png")
    im.resize((360, round(360 * im.height / im.width))).save(tel)
    print(f"Taille : {m['largeur']}x{m['hauteur']}")
    print(f"Plus grand aplat bleu vide : {m['aplat_vide_pct']} % de la hauteur (maximum {VIDE_MAX:.0f} %)")
    print(f"Largeur du dernier bloc (le logo s'il est en bas) : {m['dernier_bloc_pct'] or 'non mesurable, à estimer'} % (minimum {LOGO_MIN:.0f} %)")
    print(f"Aperçu téléphone : {tel}")
    print("=> Regarde l'image ET cet aperçu : chaque visage, chaque texte et le logo doivent se lire sans zoomer.")
    return 0


def valider(o):
    if not os.path.exists(o.image):
        print(f"ERREUR : image introuvable : {o.image}")
        return 2
    chemin = os.path.relpath(os.path.abspath(o.image), os.path.join(RACINE, "public")).replace(os.sep, "/")
    cibles = [i for i, _d, im in files() if chemin in im]
    if not cibles:
        print(f"REFUSÉ : {chemin} n'est citée par aucune file à venir. Écris d'abord la file, puis valide.")
        return 2
    _, m = mesures(o.image)
    defauts = []
    if o.degages != o.visages:
        defauts.append(f"{o.visages - o.degages} visage(s) sur {o.visages} masqué(s), coupé(s) ou peu visible(s)")
    if not o.interieure and o.visages < 3:
        defauts.append(f"{o.visages} visage(s) : la charte demande un groupe de 3 à 6 personnes")
    if not o.interieure and o.logo_largeur < LOGO_MIN:
        defauts.append(f"logo à {o.logo_largeur} % de la largeur (minimum {LOGO_MIN:.0f} %)")
    if m["largeur"] < 1080:
        defauts.append(f"image de {m['largeur']} px de large (minimum 1080)")
    if not o.interieure and m["aplat_vide_pct"] > VIDE_MAX:
        defauts.append(f"aplat bleu vide de {m['aplat_vide_pct']} % de la hauteur (maximum {VIDE_MAX:.0f} %)")
    for nom in ("textes", "contraste", "cadrage"):
        if getattr(o, nom) != "ok":
            defauts.append(f"{nom} : {getattr(o, nom)}")
    if defauts:
        print("REFUSÉ — corrige le visuel, réexporte-le, puis recommence :")
        for d in defauts:
            print(f"  - {d}")
        return 1
    for ident in cibles:
        f = fiche(ident)
        f["avant"][chemin] = {
            "sha256": empreinte(o.image), "le": nc().strftime("%Y-%m-%dT%H:%M:%S+11:00"), "par": o.par,
            "type": "interieure" if o.interieure else "visuel", "visages": o.visages, "degages": o.degages,
            "logo_largeur_pct": o.logo_largeur, "mesures": m, **({"note": o.note} if o.note else {})}
        ecrire(ident, f)
        print(f"VALIDÉ : {chemin} pour {ident} ({o.degages} visages dégagés sur {o.visages})")
    return 0


def apres(o):
    ids = {p["id"]: p for p in lire(os.path.join(ICI, "publications.json"))["publications"]}
    if o.publication not in ids:
        print(f"ERREUR : {o.publication} absente du registre publications.json")
        return 2
    if o.verdict != "ok" and not o.constat:
        print("ERREUR : --constat est obligatoire quand le verdict n'est pas « ok »")
        return 2
    if o.verdict == "ok" and o.visages is not None and o.visages != o.degages:
        print("REFUSÉ : des visages sont masqués, le verdict est « defaut »")
        return 1
    f = fiche(o.publication)
    if o.verdict == "meme_visuel":
        # Le profil personnel LinkedIn n'est pas visible sans compte : une routine cloud s'appuie sur la
        # page entreprise, qui porte la même image et le même texte, si elle l'a vraiment regardée.
        if o.canal != "linkedin_perso" or f["apres"].get("linkedin_company", {}).get("verdict") not in ("ok", "defaut"):
            print("REFUSÉ : « meme_visuel » ne vaut que pour linkedin_perso, après contrôle de linkedin_company")
            return 2
    f["apres"][o.canal] = {"verdict": o.verdict, "le": nc().strftime("%Y-%m-%dT%H:%M:%S+11:00"), "par": o.par,
                           "visages": o.visages, "degages": o.degages, "constat": o.constat}
    ecrire(o.publication, f)
    print(f"NOTÉ : {o.publication} / {o.canal} : {o.verdict}")
    if o.verdict == "defaut":
        print("=> Enregistre maintenant le point durable : ameliorations.py ajouter --publication "
              f"{o.publication} --canal {o.canal} --categorie visuel --priorite haute …")
    return 0


def main():
    a = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    s = a.add_subparsers(dest="cmd", required=True)
    c = s.add_parser("a-controler")
    c.add_argument("--json", action="store_true")
    c.set_defaults(f=a_controler)
    m = s.add_parser("mesurer")
    m.add_argument("image")
    m.add_argument("--sortie")
    m.set_defaults(f=mesurer)
    v = s.add_parser("valider")
    v.add_argument("--image", required=True)
    v.add_argument("--visages", type=int, required=True)
    v.add_argument("--degages", type=int, required=True)
    v.add_argument("--logo-largeur", type=float, required=True)
    for n in ("textes", "contraste", "cadrage"):
        v.add_argument(f"--{n}", required=True, help="ok, ou le défaut constaté")
    v.add_argument("--par", required=True)
    v.add_argument("--interieure", action="store_true", help="slide intérieure d'un carrousel : sans photo de groupe exigée")
    v.add_argument("--note")
    v.set_defaults(f=valider)
    p = s.add_parser("apres")
    p.add_argument("--publication", required=True)
    p.add_argument("--canal", required=True, choices=["linkedin_company", "linkedin_perso", "facebook", "facebook_samedi"])
    p.add_argument("--verdict", required=True, choices=["ok", "defaut", "inaccessible", "meme_visuel"])
    p.add_argument("--visages", type=int)
    p.add_argument("--degages", type=int)
    p.add_argument("--constat")
    p.add_argument("--par", required=True)
    p.set_defaults(f=apres)
    o = a.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(o.f(o))


if __name__ == "__main__":
    main()
