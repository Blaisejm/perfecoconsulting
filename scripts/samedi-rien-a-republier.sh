#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# SAMEDI SANS REPUBLICATION ? (26/12/2026, ticket #34)
#
# Usage : scripts/samedi-rien-a-republier.sh [AAAA-MM-JJ]   (défaut : aujourd'hui NC)
#   Code 0 : samedi NC où aucune republication Facebook n'est attendue → sortie normale.
#   Code 1 : autre jour, ou republication attendue → le workflow continue comme d'habitude.
#
# À appeler AVANT creneau-publication.sh. Le 26/12, la republication a bien été sautée
# (veille éco reportée au samedi), donc aucun tag pub-samedi n'existait : un cron GitHub
# arrivé à 18h18 a conclu « rien publié avant 17h00 » et envoyé une fausse alerte.
#
# Le REGISTRE est lu, pas seulement vendredi.json : ce fichier est remplacé après publication.
# ---------------------------------------------------------------------------
set -uo pipefail
JOUR="${1:-$(TZ="Pacific/Noumea" date +%Y-%m-%d)}"
[ "$(date -d "$JOUR 12:00" +%u)" = "6" ] || exit 1
PY=python3; command -v python3 >/dev/null 2>&1 || PY=python
if $PY - "$JOUR" <<'PY'
import json, sys
jour = sys.argv[1]
def lire(f):
    try: return json.load(open(f, encoding='utf-8-sig'))
    except Exception: return {}
reg = lire('automation-agent/publications.json').get('publications', [])
eco = any(p.get('date_nc') == jour and p.get('format') == 'vendredi'
          and p.get('statut') not in ('annule', 'suspendu') for p in reg)
sys.exit(0 if eco or lire('automation-queue/vendredi.json').get('date_prevue') == jour else 1)
PY
then
  echo "::notice title=Republication samedi::la veille éco du vendredi férié part ce samedi ($JOUR) sur Facebook — republication SAUTÉE (jamais deux posts Facebook le même jour)."
  exit 0
fi
# Pause au registre : le jeudi de la semaine n'a rien publié, rien à reprendre.
bash scripts/creneau-suspendu.sh jeudi "$(date -d "$JOUR 2 days ago" +%Y-%m-%d)"
