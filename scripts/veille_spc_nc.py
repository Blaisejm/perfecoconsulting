#!/usr/bin/env python3
"""AVIS DE MARCHES « SERVICES » OUVERTS DE LA CPS / SPC (Noumea).

Portage Python (29/11/2026) de automation-agent/veille-spc-nc.ps1, pour la
routine cloud `veille-marches-publics-nc-cloud` (bac a sable Linux sans pwsh,
bibliotheque standard uniquement). Le .ps1 reste en place pour la routine
locale `veille-marches-publics-nc` tant qu'elle n'est pas retiree : toute
evolution d'un filtre ou d'un axe doit etre reportee dans LES DEUX fichiers.

Rappels du .ps1 (pieges deja payes) :
- DEUX CATALOGUES, PAS UNE TRADUCTION : https://www.spc.int/procurement (EN) et
  https://www.spc.int/fr/achats (FR) portent des jeux d'avis DIFFERENTS (zero
  reference commune le 12/09/2026). On lit les deux.
- LE STATUT DU SITE NE FAIT PAS FOI : « Advertised / En diffusion » laisse
  passer des avis clos depuis des annees. Seule la DATE DE CLOTURE decide.
- Filtres Drupal identiques dans les deux langues :
  field_tender_grant_status_target_id=2247 (Advertised) et
  field_tender_category_target_id=2209 (Services ; Goods 2210 et Works 2211
  ecartes). Aucun filtre par mots-cles : on montre tout, Jean-Michel tranche.
- Chaque avis est ETIQUETE sur les axes performance / institutions (titre
  normalise). Sans --axe, un avis sans etiquette n'est pas ecarte, il passe en
  fin de liste. Avec --axe, seuls les avis etiquetes sont retenus.
- Deduplication sur la reference (insensible a la casse, comme la table de
  hachage PowerShell), a defaut sur l'URL.
- Un seul catalogue muet : on continue et on le dit dans `pannes`. Les deux
  muets : statut "echec", code 0 en mode --json.
- Dates evaluees a l'heure de Noumea (UTC+11, sans heure d'ete, decalage fixe).

Usage :
    python veille_spc_nc.py                     # lisible a l'ecran
    python veille_spc_nc.py --json              # JSON pour la routine
    python veille_spc_nc.py --axe institutions
    python veille_spc_nc.py --axe performance,institutions
"""

import argparse
import html
import json
import re
import sys
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone

NOUMEA = timezone(timedelta(hours=11))

FILTRE = 'field_tender_grant_status_target_id=2247&field_tender_category_target_id=2209'
SOURCES = [
    {'langue': 'en', 'url': 'https://www.spc.int/procurement?' + FILTRE},
    {'langue': 'fr', 'url': 'https://www.spc.int/fr/achats?' + FILTRE},
]
BASE = 'https://www.spc.int'

# Axes PerfEco, sans accent (texte normalise), bilingues. Ordre = celui du .ps1.
AXES = {
    'performance': ['performance', 'monitoring', 'evaluation', 'results framework',
                    'strategic plan', 'organisational', 'organizational', 'management',
                    'capacity building', 'capacity development', 'information system',
                    'knowledge management', 'quality', 'audit', 'assessment', 'review',
                    'efficiency', 'roadmap', 'investment plan', 'feasibility', 'data',
                    'digital', 'ict',
                    'suivi', 'pilotage', 'organisation', 'gestion', 'renforcement des capacites',
                    'systeme d information', 'donnees', 'numerique', 'diagnostic',
                    'efficacite', 'feuille de route', 'plan d investissement', 'faisabilite',
                    'qualite'],
    'institutions': ['institutional', 'governance', 'policy', 'legal', 'regulatory',
                     'framework', 'reform', 'public administration', 'legislation',
                     'guidelines', 'human rights', 'gender', 'social inclusion',
                     'coordination', 'partnership', 'national plan', 'ndc', 'strategy',
                     'planning',
                     'institutionnel', 'gouvernance', 'politique', 'juridique',
                     'reglementaire', 'cadre', 'reforme', 'administration', 'legislation',
                     'lignes directrices', 'droits humains', 'genre', 'inclusion sociale',
                     'partenariat', 'strategie', 'planification'],
}

# Une ligne du tableau Drupal : reference, lien, intitule, puis le bloc de dates.
RX_LIGNE = re.compile(
    r'views-field-field-reference-no-[^"]*">\s*([^<]*?)\s*</td>.*?'
    r'views-field-field-amendment-s-to-procurement"><a href="([^"]+)">(.*?)</a>(.*?)</td>',
    re.DOTALL)
RX_CLOTURE = re.compile(r'(?:Closing\s*Date|Date\s+de\s+cl\S*ture)\s*:?\s*<time datetime="([^"]+)"',
                        re.IGNORECASE)
RX_PUBLIE = re.compile(r'(?:Posting\s*date|Date\s+de\s+publication)\s*:?\s*<time datetime="([^"]+)"',
                       re.IGNORECASE)


def texte_nu(valeur):
    """Minuscules, accents retires (equivalent de ConvertTo-TexteNu)."""
    if not valeur:
        return ''
    d = unicodedata.normalize('NFD', valeur.lower())
    return ''.join(c for c in d if unicodedata.category(c) != 'Mn')


def date_locale(brut):
    """Equivalent de [datetimeoffset]::Parse(x).LocalDateTime, la machine etant
    a Noumea : date ISO 8601 ramenee a UTC+11, rendue naive. Sans decalage,
    la date est supposee deja a l'heure de Noumea. Leve ValueError sinon."""
    v = (brut or '').strip()
    if not v:
        raise ValueError('date vide')
    if v[-1] in 'Zz':
        v = v[:-1] + '+00:00'
    v = re.sub(r'([+-]\d{2})(\d{2})$', r'\1:\2', v)  # +1100 -> +11:00
    d = datetime.fromisoformat(v)
    if d.tzinfo is None:
        return d
    return d.astimezone(NOUMEA).replace(tzinfo=None)


def get_avis_spc(page, langue):
    avis = []
    for m in RX_LIGNE.finditer(page):
        rest = m.group(4)
        mc = RX_CLOTURE.search(rest)
        if not mc:
            continue  # sans date de cloture, inclassable
        titre = html.unescape(re.sub(r'<[^>]+>', '', m.group(3))).strip()
        mp = RX_PUBLIE.search(rest)
        avis.append({
            'reference': m.group(1).strip(),
            'titre': titre,
            'url': BASE + m.group(2),
            'langue': langue,
            'brut_cl': mc.group(1),
            'brut_pub': mp.group(1) if mp else '',
        })
    return avis


def liste_valeurs(brut, choix, option):
    """--axe a,b (ou --axe a --axe b) -> liste validee, ordre conserve."""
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

    ap = argparse.ArgumentParser(description='Avis de marches CPS/SPC, categorie Services, ouverts.')
    ap.add_argument('--axe', action='append', metavar='A[,A...]',
                    help='axe(s) : ' + ', '.join(AXES))
    ap.add_argument('--json', action='store_true', help='sortie JSON pour la routine')
    args = ap.parse_args()
    try:
        axe = liste_valeurs(args.axe, list(AXES), '--axe')
    except argparse.ArgumentTypeError as e:
        ap.error(str(e))

    # 1. Recuperation des deux catalogues
    lignes, pannes = [], []
    for s in SOURCES:
        try:
            req = urllib.request.Request(s['url'], headers={'User-Agent': 'Mozilla/5.0 (PerfEco veille)'})
            with urllib.request.urlopen(req, timeout=60) as rep:
                page = rep.read().decode('utf-8', errors='replace')
            lignes.extend(get_avis_spc(page, s['langue']))
        except Exception as e:  # noqa: BLE001 — une panne est consignee, jamais fatale
            pannes.append('%s : %s' % (s['langue'], e))

    if len(pannes) == len(SOURCES):
        if args.json:
            print(json.dumps({'statut': 'echec', 'source': 'spc.int', 'erreur': ' | '.join(pannes)},
                             ensure_ascii=False, separators=(',', ':')))
            return 0
        print('CPS injoignable : %s' % ' | '.join(pannes), file=sys.stderr)
        return 1

    # 2. Avis reellement ouverts, dedupliques sur la reference
    now = datetime.now(NOUMEA).replace(tzinfo=None)
    axes_voulus = axe if axe else list(AXES)
    vus = set()
    ouverts = []
    mots_nu = {a: [texte_nu(k) for k in AXES[a]] for a in AXES}

    for l in lignes:
        try:
            cloture = date_locale(l['brut_cl'])
        except ValueError:
            continue
        if cloture < now:
            continue

        cle = (l['reference'] or l['url']).lower()
        if cle in vus:
            continue
        vus.add(cle)

        titre_nu = texte_nu(l['titre'])
        axes_trouves = [a for a in axes_voulus if any(k in titre_nu for k in mots_nu[a])]

        publie = ''
        if l['brut_pub']:
            try:
                publie = date_locale(l['brut_pub']).strftime('%d/%m/%Y')
            except ValueError:
                pass

        ouverts.append({
            'reference': l['reference'],
            'titre': l['titre'],
            'url': l['url'],
            'langue': l['langue'],
            'publie': publie,
            'cloture': cloture.strftime('%d/%m/%Y %H:%M'),
            'jours_restants': int(round((cloture - now).total_seconds() / 86400)),
            'axes': axes_trouves,
        })

    retenus = [o for o in ouverts if o['axes']] if axe else list(ouverts)

    # Les avis etiquetes d'abord, puis par urgence.
    retenus.sort(key=lambda o: (0 if o['axes'] else 1, o['jours_restants']))

    # 3. Restitution
    if args.json:
        print(json.dumps({
            'statut': 'succes',
            'source': 'spc.int/procurement + spc.int/fr/achats (Services, ouverts)',
            'consulte_le': now.strftime('%d/%m/%Y %H:%M'),
            'axes': list(axes_voulus),
            'lus': len(lignes),
            'ouverts': len(ouverts),
            'retenus': len(retenus),
            'pannes': pannes,
            'avis': retenus,
        }, ensure_ascii=False, indent=4))
        return 0

    print('')
    print('Avis de marches CPS/SPC — categorie Services, ouverts')
    print('-' * 78)
    print('%d ligne(s) lue(s) sur les 2 catalogues, %d ouverte(s) au %s, %d retenue(s).'
          % (len(lignes), len(ouverts), now.strftime('%d/%m/%Y'), len(retenus)))
    for p in pannes:
        print('  catalogue muet — %s' % p)

    if not retenus:
        print('')
        print("Aucun avis de services ouvert aujourd'hui.")
        return 0

    for a in retenus:
        etiq = ', '.join(a['axes']) if a['axes'] else 'hors axes PerfEco'
        print('')
        print('[%s] %s' % (etiq, a['titre']))
        print('  %s — cloture %s (J-%s) — %s' % (a['reference'], a['cloture'], a['jours_restants'], a['langue']))
        print('  %s' % a['url'])
    print('')
    return 0


if __name__ == '__main__':
    sys.exit(main())
