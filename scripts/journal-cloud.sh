#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# JOURNAL D'UNE ROUTINE CLOUD (29/11/2026 — migration des routines locales,
# Jean-Michel : « Oui, lance-la »). Équivalent cloud de trace-routine.ps1 :
# ajoute UNE ligne à automation-agent/journal-executions.jsonl (format de
# automation-agent/JOURNAL.md), commit signé du NOM DE LA ROUTINE, push sur main
# avec nouvelle tentative (pull --rebase) en cas de rejet, jamais de push forcé.
# C'est cette ligne que lit scripts/controle-pipeline.mjs (contrôle nocturne
# check-preparation-contenu.yml) : une routine cloud qui meurt n'écrit rien, et
# son silence devient une alerte au-delà de la tolérance de calendrier.json.
#
# Usage : scripts/journal-cloud.sh <routine> <succes|echec|rien-a-faire> "<effet>" "<preuve>" ["<alerte>"]
#
# ⚠️ Dépôt PUBLIC : l'effet ne contient jamais de prospect, d'élu, de mandat, de
# montant, de nom de client ou de numéro de compte. Garde-fou : toute suite de
# 10 chiffres ou plus est masquée (comme trace-routine.ps1), dates ISO préservées.
# Code de sortie : 0 = ligne poussée et présente sur origin/main ; 4 = push en échec.
# ---------------------------------------------------------------------------
set -uo pipefail
ROUTINE="${1:?routine}"; RESULTAT="${2:?resultat}"; EFFET="${3:?effet}"; PREUVE="${4:-aucune}"; ALERTE="${5:-}"
case "$RESULTAT" in succes|echec|rien-a-faire) ;; *) echo "resultat invalide : $RESULTAT" >&2; exit 2 ;; esac
J=automation-agent/journal-executions.jsonl
git config user.email >/dev/null 2>&1 || git config user.email "routines-cloud@perfeco.nc"

ecrire() {
  python3 - "$ROUTINE" "$RESULTAT" "$EFFET" "$PREUVE" "$ALERTE" "$J" <<'PY'
import json, re, sys, datetime
routine, resultat, effet, preuve, alerte, chemin = sys.argv[1:7]
def masquer(t):
    t = re.sub(r'\b(\d{4})-(\d{2})-(\d{2})\b', r'§D\1§\2§\3§', t)
    t = re.sub(r'(?<!\d)(?<!runs/)(?<!run )(?<!runs )(?<!job )(?<!jobs/)\d(?:[ .\-]?\d){9,}', '[MASQUÉ]', t)  # identifiants de run/job préservés
    return re.sub(r'§D(\d{4})§(\d{2})§(\d{2})§', r'\1-\2-\3', t)
fin = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=11)))  # NC : UTC+11, sans heure d'été
fin = fin.replace(microsecond=0).isoformat()
ligne = {"routine": routine, "fin_nc": fin, "resultat": resultat, "effet": masquer(effet),
         "preuve": masquer(preuve), "alerte": masquer(alerte) if alerte else None,
         "fichiers": [chemin], "commits": [], "push_echecs": [], "moteur": "cloud"}
with open(chemin, 'a', encoding='utf-8') as f:
    f.write(json.dumps(ligne, ensure_ascii=False) + '\n')
print(json.dumps(ligne, ensure_ascii=False))
PY
}

for essai in 1 2 3 4 5; do
  # Ne touche qu'au journal : les autres modifications en cours de la routine restent intactes.
  git pull -q --rebase --autostash origin main || { echo "pull impossible" >&2; exit 1; }
  ecrire || exit 1
  git add "$J"
  git -c user.name="$ROUTINE" commit -q -m "journal: $ROUTINE - $RESULTAT" -- "$J" || exit 1
  if git push -q origin HEAD:main 2>/tmp/journal-push.txt; then
    SHA=$(git rev-parse HEAD)
    git fetch -q origin main
    if git merge-base --is-ancestor "$SHA" origin/main; then echo "OK — journal poussé ($SHA)"; exit 0; fi
  fi
  echo "push refusé (tentative $essai) : $(head -c 200 /tmp/journal-push.txt)" >&2
  git reset -q HEAD~1 && git checkout -q -- "$J"
  sleep $((essai * 5))
done
echo "PUSH EN ECHEC — la ligne de journal n'est pas sur origin/main." >&2
exit 4
