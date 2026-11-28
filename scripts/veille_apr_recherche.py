#!/usr/bin/env python3
"""APPELS A PROJETS DE RECHERCHE OUVERTS (ADEME + thematiques PerfEco).

Portage Python (29/11/2026) de automation-agent/veille-apr-recherche.ps1, pour
la routine cloud `veille-marches-publics-nc-cloud` (bac a sable Linux sans
pwsh, bibliotheque standard uniquement). Le .ps1 reste en place pour la
routine locale `veille-marches-publics-nc` tant qu'elle n'est pas retiree :
toute evolution d'un filtre doit etre reportee dans LES DEUX fichiers.

Rappels du .ps1 (pieges deja payes) :
- La page recherche.ademe.fr/financer-ma-recherche/appels-projets-de-recherche
  ne contient AUCUNE liste : ne pas la scraper. On lit l'export CSV statique du
  portail national https://www.appelsprojetsrecherche.fr/export-csv
  (Partenaire ; Titre ; Description ; Date de publication ; Date d'ouverture ;
  Date de cloture ; Lien ; Date de mise a jour), ~300 ko, jamais restitue brut.
- Selection = union dedupliquee de deux motifs : « ademe » (tout appel ADEME
  ouvert, sans filtre) et « theme » (tout appel dont le titre ou la description
  touche energie, alimentation, mobilite, climat, transition ecologique —
  thematiques retenues par Jean-Michel le 28/08/2026). Les mots-cles metier ne
  servent plus qu'a classer la pertinence (forte / surveiller / autre).
- Un theme trouve dans le TITRE prime sur un theme de la description (sinon
  AQACIA 2026 ressort etiquete des cinq themes) ; a defaut, 2 themes maximum.
- Les annonces sans date de cloture sont comptees (annonces_sans_date), jamais
  dites ouvertes.
- En mode --json, une panne reseau EST la reponse : statut "echec", code 0.
- Dates evaluees a l'heure de Noumea (UTC+11, sans heure d'ete, decalage fixe).

Usage :
    python veille_apr_recherche.py                    # ADEME + thematiques
    python veille_apr_recherche.py --json             # idem, JSON pour la routine
    python veille_apr_recherche.py --theme energie    # une seule thematique
    python veille_apr_recherche.py --theme energie,climat
    python veille_apr_recherche.py --tous             # tous les appels ouverts
    python veille_apr_recherche.py --partenaire ADEME
"""

import argparse
import csv
import io
import json
import re
import sys
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone

SOURCE = 'https://www.appelsprojetsrecherche.fr/export-csv'
NOUMEA = timezone(timedelta(hours=11))

# Thematiques retenues par Jean-Michel le 28/08/2026 (sans accent : comparaison
# sur texte normalise). L'ordre compte : c'est celui du .ps1.
THEMES = {
    'energie': ['energie', 'energetique', 'renouvelable', 'photovolta',
                'eolien', 'hydrogene', 'biogaz', 'reseau de chaleur',
                'sobriete energetique', 'electricite', 'biomasse'],
    'alimentation': ['alimentation', 'alimentaire', 'agricole', 'agriculture',
                     'agroecolog', 'agroalimentaire', 'peche', 'aquaculture',
                     'nutrition'],
    'mobilite': ['mobilite', 'transport', 'logistique', 'vehicule', 'fret'],
    'climat': ['climat', 'climatique', 'gaz a effet de serre',
               'decarbonation', 'carbone', 'resilience'],
    'transition-ecologique': ['transition ecologique', 'economie circulaire', 'biodiversite',
                              'developpement durable', 'sobriete', 'dechets', 'recyclage',
                              'pollution', 'qualite de l air', 'ressources naturelles',
                              'ecosystem'],
}

# Mots-cles metier PerfEco : ne selectionnent PLUS, classent seulement.
KW_FORTE = [
    'gouvernance', 'evaluation', 'socio-econom', 'socioeconom', 'accompagnement',
    'conduite du changement', 'politique publique', "jeux d'acteurs",
    'organisationnel', 'management', 'pilotage', 'diagnostic', 'audit',
    'responsabilite societale',
]
KW_SURVEILLER = [
    'numerique', 'digital', 'dematerialis', "systeme d'information",
    'intelligence artificielle', 'donnees', 'logiciel',
]

COLONNES = ['Partenaire', 'Titre', 'Description', 'DatePublication',
            'DateOuverture', 'DateCloture', 'Lien', 'DateMaj']

RX_DATE = re.compile(r'^\d{2}/\d{2}/\d{4} \d{2}:\d{2}$')


def texte_nu(valeur):
    """Minuscules, accents retires (equivalent de ConvertTo-TexteNu)."""
    if not valeur:
        return ''
    d = unicodedata.normalize('NFD', valeur.lower())
    return ''.join(c for c in d if unicodedata.category(c) != 'Mn')


def test_mots_cles(texte, mots):
    return any(texte_nu(m) in texte for m in mots)


def date_fr(valeur):
    """Format exact dd/MM/yyyy HH:mm, sinon None."""
    v = (valeur or '').strip()
    if not RX_DATE.match(v):
        return None
    try:
        return datetime.strptime(v, '%d/%m/%Y %H:%M')
    except ValueError:
        return None


def liste_valeurs(brut, choix, option):
    """--theme a,b (ou --theme a --theme b) -> liste validee, ordre conserve."""
    if not brut:
        return None
    vals = []
    for morceau in brut:
        for v in morceau.split(','):
            v = v.strip().lower()
            if not v:
                continue
            if v not in choix:
                raise argparse.ArgumentTypeError(
                    "%s : valeur '%s' invalide (choix : %s)" % (option, v, ', '.join(choix)))
            vals.append(v)
    return vals or None


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

    ap = argparse.ArgumentParser(description="Appels a projets de recherche ouverts (ADEME + thematiques PerfEco).")
    ap.add_argument('--theme', action='append', metavar='T[,T...]',
                    help='thematique(s) : ' + ', '.join(THEMES))
    ap.add_argument('--tous', action='store_true', help='tous les appels ouverts, sans filtre')
    ap.add_argument('--json', action='store_true', help='sortie JSON pour la routine')
    ap.add_argument('--partenaire', default='ADEME', help='partenaire montre sans filtre (defaut ADEME)')
    args = ap.parse_args()
    try:
        theme = liste_valeurs(args.theme, list(THEMES), '--theme')
    except argparse.ArgumentTypeError as e:
        ap.error(str(e))

    # 1. Recuperation de l'export
    try:
        req = urllib.request.Request(SOURCE, headers={'User-Agent': 'Mozilla/5.0 (PerfEco veille)'})
        with urllib.request.urlopen(req, timeout=60) as rep:
            octets = rep.read()
    except Exception as e:  # noqa: BLE001 — toute panne reseau est la reponse
        if args.json:
            print(json.dumps({'statut': 'echec', 'source': SOURCE, 'erreur': str(e)},
                             ensure_ascii=False, separators=(',', ':')))
            return 0
        print('Export CSV injoignable : %s' % e, file=sys.stderr)
        return 1

    brut = octets.decode('utf-8', errors='replace').replace('﻿', '')

    # En-tetes explicites : la 1re ligne redevient une ligne de donnees, ecartee.
    lignes = []
    for rang in csv.reader(io.StringIO(brut, newline=''), delimiter=';'):
        rang = (rang + [''] * len(COLONNES))[:len(COLONNES)]
        l = dict(zip(COLONNES, rang))
        p = l['Partenaire']
        if p and p.lower() != 'partenaire':
            lignes.append(l)

    # 2. Appels reellement ouverts aujourd'hui (heure de Noumea)
    now = datetime.now(NOUMEA).replace(tzinfo=None)

    sans_date = [l for l in lignes if not date_fr(l['DateCloture'])]
    themes_voulus = theme if theme else list(THEMES)
    partenaire_nu = args.partenaire.lower()

    ouverts = []
    for l in lignes:
        cloture = date_fr(l['DateCloture'])
        ouverture = date_fr(l['DateOuverture'])
        if not cloture or cloture < now:
            continue
        if ouverture and ouverture > now:
            continue

        titre_nu = texte_nu(l['Titre'])
        desc_nu = texte_nu(l['Description'])

        principaux, secondaires = [], []
        for t in themes_voulus:
            if test_mots_cles(titre_nu, THEMES[t]):
                principaux.append(t)
            elif test_mots_cles(desc_nu, THEMES[t]):
                secondaires.append(t)
        if principaux:
            themes_retenus, ou = principaux, 'titre'
        else:
            themes_retenus, ou = secondaires[:2], 'description'

        texte = '%s %s' % (titre_nu, desc_nu)
        if test_mots_cles(texte, KW_FORTE):
            pert = 'forte'
        elif test_mots_cles(texte, KW_SURVEILLER):
            pert = 'surveiller'
        else:
            pert = 'autre'

        est_ademe = partenaire_nu in l['Partenaire'].lower()
        if est_ademe and themes_retenus:
            motif = 'ademe+theme'
        elif est_ademe:
            motif = 'ademe'
        elif themes_retenus:
            motif = 'theme'
        else:
            motif = ''

        ouverts.append({
            'partenaire': l['Partenaire'].strip(),
            'titre': l['Titre'].strip(),
            'resume': re.sub(r'\s+', ' ', l['Description']).strip(),
            'ouverture': ouverture.strftime('%d/%m/%Y') if ouverture else '',
            'cloture': cloture.strftime('%d/%m/%Y %H:%M'),
            'jours_restants': int(round((cloture - now).total_seconds() / 86400)),
            'lien': l['Lien'].strip(),
            'themes': list(themes_retenus),
            'themes_source': ou if themes_retenus else '',
            'pertinence': pert,
            'motif': motif,
        })

    # 3. Perimetre
    if args.tous:
        retenus = list(ouverts)
        perimetre = 'tous les appels ouverts du portail, sans filtre'
    else:
        retenus = [o for o in ouverts if o['motif']]
        lib_themes = ', '.join(theme) if theme else 'toutes thematiques'
        perimetre = 'partenaire %s (sans filtre) + thematiques PerfEco [%s]' % (args.partenaire, lib_themes)

    retenus.sort(key=lambda o: o['jours_restants'])

    for r in retenus:
        if len(r['resume']) > 400:
            r['resume'] = r['resume'][:400].rstrip() + '…'

    # 4. Restitution
    if args.json:
        print(json.dumps({
            'statut': 'succes',
            'source': SOURCE,
            'consulte_le': now.strftime('%d/%m/%Y %H:%M'),
            'perimetre': perimetre,
            'thematiques': list(themes_voulus),
            'lus': len(lignes),
            'ouverts': len(ouverts),
            'retenus': len(retenus),
            'annonces_sans_date': len(sans_date),
            'appels': retenus,
        }, ensure_ascii=False, indent=4))
        return 0

    print('')
    print('Appels a projets de recherche ouverts')
    print('  %s' % perimetre)
    print('-' * 78)
    print('%d lignes lues, %d ouvertes au %s, %d retenues.'
          % (len(lignes), len(ouverts), now.strftime('%d/%m/%Y'), len(retenus)))
    if sans_date:
        print('%d annonce(s) sans date de cloture, non classables — hors decompte.' % len(sans_date))

    if not retenus:
        print('')
        print("Aucun appel ouvert sur ce perimetre aujourd'hui.")
        return 0

    for r in retenus:
        etiq = ', '.join(r['themes']) if r['themes'] else '-'
        print('')
        print('[%s] %s' % (r['motif'], r['titre']))
        print('  %s — cloture %s (J-%s)' % (r['partenaire'], r['cloture'], r['jours_restants']))
        print('  themes : %s (vus dans le %s) — pertinence %s' % (etiq, r['themes_source'], r['pertinence']))
        print('  %s' % r['lien'])
    print('')
    return 0


if __name__ == '__main__':
    sys.exit(main())
