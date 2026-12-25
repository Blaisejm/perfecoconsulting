#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# CRÉNEAU SUSPENDU ? (23/11/2026 — Jean-Michel : « Pause 22/12 → 15/01 »)
#
# Usage : scripts/creneau-suspendu.sh <mardi|jeudi|vendredi> [AAAA-MM-JJ]
#   Code 0 : le registre (automation-agent/publications.json) porte, pour cette date (défaut :
#            aujourd'hui NC) et ce format, une échéance au statut « suspendu ». Le workflow
#            doit alors sortir NORMALEMENT, sans publier et sans erreur (pas d'issue « alerte »).
#   Code 1 : pas suspendu (ou registre illisible) : le workflow continue comme d'habitude.
#
# JOUR FÉRIÉ DÉCALÉ (25/12/2026) — sans date en 2e argument, code 0 aussi quand le registre porte
#   aujourd'hui une entrée « ferie » ET, à la date de repli (vendredi → samedi, mardi et jeudi →
#   veille), la même publication, ni annulée ni suspendue. Le 25/12, Noël a produit 3 échecs et des
#   e-mails d'alerte alors que la veille éco était bien prévue le samedi 26/12. Si le repli n'est pas
#   au registre, l'écart reste une vraie anomalie. Avec une date explicite (republication du
#   samedi, contrôle), seule la suspension compte : un jeudi férié a bien été publié le mercredi.
#
# Sans cette garde, chaque créneau de la pause finissait en ::error (« date_prevue ne
# correspond pas ») et ouvrait une issue « alerte » à chaque tentative.
# ---------------------------------------------------------------------------
FMT="${1:?format manquant}"
JOUR="${2:-$(TZ="Pacific/Noumea" date +%Y-%m-%d)}"
FERIE_AUSSI=$([ $# -lt 2 ] && echo oui || echo non)
python3 - "$FMT" "$JOUR" "$FERIE_AUSSI" <<'PY'
import datetime, json, sys
fmt, jour, ferie_aussi = sys.argv[1], sys.argv[2], sys.argv[3] == 'oui'
try:
    reg = json.load(open('automation-agent/publications.json', encoding='utf-8-sig'))
except Exception as e:
    print(f"Registre illisible ({e}) : créneau considéré comme actif."); sys.exit(1)
for p in reg.get('publications', []):
    if p.get('date_nc') == jour and p.get('format') == fmt and p.get('statut') == 'suspendu':
        print(f"::notice title=Créneau suspendu::{p.get('id')} est SUSPENDU (registre) — rien à publier, sortie normale.")
        sys.exit(0)
if ferie_aussi:
    pubs = reg.get('publications', [])
    ferie = any(p.get('date_nc') == jour and p.get('format') == 'ferie' for p in pubs)
    repli = (datetime.date.fromisoformat(jour) + datetime.timedelta(1 if fmt == 'vendredi' else -1)).isoformat()
    for p in pubs:
        if ferie and p.get('date_nc') == repli and p.get('format') == fmt and p.get('statut') not in ('annule', 'suspendu'):
            print(f"::notice title=Jour férié::{jour} est férié : {p.get('id')} est décalé au {repli} (registre) — rien à publier aujourd'hui, sortie normale.")
            sys.exit(0)
sys.exit(1)
PY
