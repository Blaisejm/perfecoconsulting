#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VARIANTE FACEBOOK CARRÉE 1200×1200 (22/11/2026, demande de Jean-Michel : « agrandir le logo de
PerfEco et adapter les images … améliorer les parutions notamment FB » — points A-2026-11-22-08
et A-2026-11-22-09).

Facebook affiche un 4:5 rétréci entre deux bandes, logo minuscule. Le carré occupe tout le cadre :
  - moitié haute : la PHOTO DE GROUPE, sans voile (le groupe se voit toujours) ;
  - moitié basse : bandeau bleu PerfEco, petit libellé or, TITRE centré, sous-titre, et le LOGO
    agrandi (300 px sur 1200 = 25 % de la largeur), dans la zone sûre.

FORMAT 4:5 (21/12/2026, remarque de Jean-Michel : « les visages ne sont pas toujours bien visibles »).
  --format 4:5 produit le visuel LinkedIn 1200×1500 avec la MÊME structure : photo en haut SANS voile,
  texte dans le bandeau en dessous. L'ancien 4:5 du vendredi posait un voile bleu et le texte sur la
  moitié gauche de la photo : sur le visuel du 26/12, trois visages sur cinq étaient sous le voile.
  RÈGLE : aucun visage sous le texte, le voile, le dégradé du bas de photo ou coupé par un bord.
  Avec --position, placer les visages dans la partie haute de la photo (le dégradé occupe les
  90 derniers pixels) ; relire le PNG et compter les visages entièrement visibles.

Usage :
  python3 production/outils/carre-facebook.py --photo <chemin relatif depuis --sortie-html>
      --titre "Au retour de formation,|une décision sans vous" [--accent 2]
      [--libelle "Nouvelle-Calédonie · CCI-NC"] [--chiffre "3 657"] [--sous-titre "…"]
      [--position "50% 35%"] --sortie-html <dossier>/<nom>-carre.html
  puis : node production/outils/export-slides.cjs <html> <dossier> 00-facebook-carre-<slug>

  --titre : lignes séparées par « | » ; --accent N : les N dernières lignes en or.
Aucun emoji (Puppeteer ne les affiche pas). Les espaces dans les nombres deviennent insécables.
"""
import argparse
import html
import os
import re


def insecables(t):
    t = re.sub(r"(\d) (\d{3})", "\\1&nbsp;\\2", t)
    return t.replace(" %", "&nbsp;%").replace(" :", "&nbsp;:").replace(" ?", "&nbsp;?").replace(" !", "&nbsp;!")


def esc(t):
    return insecables(html.escape(t, quote=False))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--photo", required=True)
    a.add_argument("--titre", required=True)
    a.add_argument("--accent", type=int, default=1)
    a.add_argument("--libelle", default="")
    a.add_argument("--chiffre", default="")
    a.add_argument("--sous-titre", default="")
    a.add_argument("--position", default="50% 35%")
    a.add_argument("--format", choices=["carre", "4:5"], default="carre")
    a.add_argument("--sortie-html", required=True)
    o = a.parse_args()

    lignes = [l.strip() for l in o.titre.split("|") if l.strip()]
    n_or = max(0, min(o.accent, len(lignes)))
    titre = "<br>".join(
        (f'<span class="accent">{esc(l)}</span>' if i >= len(lignes) - n_or else esc(l))
        for i, l in enumerate(lignes))
    libelle = f'<div class="libelle">{esc(o.libelle)}</div>' if o.libelle else ""
    chiffre = f'<div class="chiffre">{esc(o.chiffre)}</div>' if o.chiffre else ""
    sous = f'<p class="sous-titre">{esc(o.sous_titre)}</p>' if o.sous_titre else ""

    H, HP = (1500, 820) if o.format == "4:5" else (1200, 560)   # hauteur totale, hauteur photo
    # 23/12/2026 (Jean-Michel : « les logos ou textes sont trop petits ou pas assez lisibles ») : le titre
    # prend la plus grande taille qui garde chaque ligne ENTIÈRE sur 1008 px. En dessous de 62 px, la
    # ligne est trop longue : on refuse, il faut la couper avec « | » (jamais un mot seul à la ligne).
    long_max = max(len(l) for l in lignes)
    taille = min(88 if len(lignes) <= 2 else 74, int(1008 / (0.56 * long_max)))
    if taille < 62:
        a.error(f"ligne de titre trop longue ({long_max} caractères, 29 au plus) : coupe-la avec « | »")
    if len(lignes) > 3:
        a.error("titre de plus de 3 lignes : raccourcis-le")
    page = f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="UTF-8"><title>Facebook carré</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: 'Arial', sans-serif; background: #d0d0d0; }}
  .slide {{ width: 1200px; height: {H}px; position: relative; overflow: hidden; margin: 24px auto; background: #001D9F; }}
  .photo {{ position: absolute; left: 0; top: 0; width: 1200px; height: {HP}px; }}
  .photo img {{ width: 100%; height: 100%; object-fit: cover; object-position: {o.position}; display: block; }}
  .photo::after {{ content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 90px;
                   background: linear-gradient(180deg, rgba(0,29,159,0) 0%, rgba(0,29,159,1) 100%); }}
  .bandeau {{ position: absolute; left: 0; top: {HP}px; width: 1200px; height: {H - HP}px;
              padding: 30px 96px 64px; display: flex; flex-direction: column; align-items: center; justify-content: space-between;
              text-align: center; background: #001D9F; }}
  .libelle {{ color: #FBAA16; font-size: 28px; font-weight: 700; letter-spacing: 1.5px; white-space: nowrap; text-transform: uppercase; }}
  .chiffre {{ color: #FBAA16; font-size: 42px; font-weight: 700; line-height: 1.2; }}
  .titre {{ color: #fff; font-size: {taille}px; font-weight: 700; line-height: 1.14; letter-spacing: -0.5px; white-space: nowrap; }}
  .titre .accent {{ color: #FBAA16; }}
  .sous-titre {{ color: #fff; font-size: 36px; font-weight: 700; line-height: 1.35; }}
  .logo img {{ width: 300px; filter: brightness(0) invert(1); display: block; }}  /* logo recadré du site : 300 px = 25 % */
</style></head><body>
<div class="slide">
  <div class="photo"><img src="{html.escape(o.photo)}" alt=""></div>
  <div class="bandeau">
    {libelle}
    {chiffre}
    <h1 class="titre">{titre}</h1>
    {sous}
    <div class="logo"><img src="https://www.perfeco.nc/logo-perfeco-site.svg" alt="PerfEco"></div>
  </div>
</div>
</body></html>
"""
    os.makedirs(os.path.dirname(os.path.abspath(o.sortie_html)), exist_ok=True)
    with open(o.sortie_html, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    print(o.sortie_html)


if __name__ == "__main__":
    main()
