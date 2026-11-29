#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# BASCULE DES STAGINGS automation-queue/<format>-*-pret.json → <format>.json
# (29/11/2026, Jean-Michel : « Oui, fais-le » — dernier maillon de la publication qui
# dépendait du PC : sans bascule, la routine cloud produit en staging et la publication
# suivante trouve l'ancien contenu, puis s'arrête.)
#
# Mêmes règles que perfeco-rappel-quotidien, étape 1quinquies :
#   1. on ne bascule que si la file de destination est LIBÉRÉE : sa date_prevue est
#      antérieure à aujourd'hui NC (sa publication a eu lieu) ;
#   2. jamais un staging « jeudi » le vendredi ni le samedi (republication Facebook du
#      samedi, incident du 28/11/2026) — report au dimanche ;
#   3. contrôles AVANT d'écrire : date_prevue, semaine, social_post.message non vide,
#      social_post.image_url en HTTP 200 ; sinon rien n'est écrit ;
#   4. la clé _comment est retirée ; un staging dont la date est déjà passée est supprimé
#      (périmé), uniquement s'il n'a plus rien à publier.
# Le commit et le push sont faits par le workflow (vérification sur origin/main).
#
# Usage : scripts/bascule-stagings.sh [--essai]
#   env BASCULE_AUJ=AAAA-MM-JJ et BASCULE_JOUR=1..7 : simulent la date NC (tests).
# Sortie : liste des actions ; écrit bascules=<n> et anomalies=<n> dans $GITHUB_OUTPUT.
# Code 0, sauf anomalie de contenu (code 1 : le staging est gardé, rien n'est écrit).
# ---------------------------------------------------------------------------
set -uo pipefail
command -v jq >/dev/null || { echo "::error::jq introuvable — aucune bascule possible."; exit 2; }
ESSAI=0; [ "${1:-}" = "--essai" ] && ESSAI=1
NC="Pacific/Noumea"
AUJ="${BASCULE_AUJ:-$(TZ=$NC date +%Y-%m-%d)}"
JOUR="${BASCULE_JOUR:-$(TZ=$NC date -d "$AUJ 12:00" +%u)}"   # 1 = lundi … 7 = dimanche
Q=automation-queue
NB=0; KO=0
sortie() { [ -n "${GITHUB_OUTPUT:-}" ] && echo "$1" >> "$GITHUB_OUTPUT"; return 0; }
echo "Bascule des stagings — aujourd'hui NC : $AUJ (jour $JOUR)$([ $ESSAI = 1 ] && echo ' — ESSAI, rien n est écrit')"

for FORMAT in mardi jeudi vendredi; do
  DEST="$Q/$FORMAT.json"
  D=$( [ -f "$DEST" ] && jq -r '.date_prevue // ""' "$DEST" || echo "")
  # Stagings de ce format, du plus ancien au plus récent (par date_prevue).
  LISTE=$(for f in "$Q/$FORMAT"-*-pret.json; do [ -f "$f" ] && printf '%s %s\n' "$(jq -r '.date_prevue // ""' "$f")" "$f"; done | sort)
  [ -z "$LISTE" ] && { echo "  $FORMAT : aucun staging (file : ${D:-absente})."; continue; }
  while read -r S F; do
    [ -z "$F" ] && continue
    if [[ "$S" < "$AUJ" ]]; then
      echo "  $FORMAT : $F vise le $S, déjà passé → staging PÉRIMÉ, supprimé."
      [ $ESSAI = 0 ] && git rm -q "$F"
      continue
    fi
    if [ -n "$D" ] && ! [[ "$D" < "$AUJ" ]]; then
      echo "  $FORMAT : $F ($S) attend — la file porte encore le $D (publication à venir)."
      break
    fi
    if [ "$FORMAT" = "jeudi" ] && { [ "$JOUR" = "5" ] || [ "$JOUR" = "6" ]; }; then
      echo "  jeudi : $F ($S) attend — jamais de bascule jeudi le vendredi ni le samedi (republication du samedi)."
      break
    fi
    # Contrôles du contenu AVANT d'écrire.
    TMP=$(mktemp)
    jq 'del(._comment)' "$F" > "$TMP"
    SEM=$(jq -r '.semaine // ""' "$TMP"); MSG=$(jq -r '.social_post.message // ""' "$TMP")
    IMG=$(jq -r '.social_post.image_url // ""' "$TMP")
    CODE=$( [ -n "$IMG" ] && curl -s -L -o /dev/null -w "%{http_code}" --max-time 30 "$IMG" || echo "—")
    PB=""
    [ "$(jq -r '.date_prevue' "$TMP")" = "$S" ] || PB="$PB date_prevue ;"
    [ -n "$SEM" ] || PB="$PB semaine vide ;"
    [ "${#MSG}" -ge 80 ] || PB="$PB social_post.message vide ou trop court (${#MSG} car.) ;"
    [ "$CODE" = "200" ] || PB="$PB image HTTP $CODE ($IMG) ;"
    if [ -n "$PB" ]; then
      echo "::error title=Bascule $FORMAT::$F ($S) NON basculé —$PB staging gardé, file inchangée."
      KO=$((KO+1)); rm -f "$TMP"; break
    fi
    echo "  $FORMAT : BASCULE $F → $DEST (date $S, semaine $SEM, message ${#MSG} car., image HTTP $CODE)."
    if [ $ESSAI = 0 ]; then
      cp "$TMP" "$DEST" && git add "$DEST" && git rm -q "$F"
    fi
    rm -f "$TMP"; NB=$((NB+1)); D="$S"
    break   # un seul staging par format et par passage : le suivant attendra sa publication
  done <<< "$LISTE"
done

sortie "bascules=$NB"; sortie "anomalies=$KO"
echo "Bilan : $NB bascule(s), $KO anomalie(s)."
[ "$KO" -eq 0 ]
