#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# POST FACEBOOK SEUL, PROGRAMMÉ CHEZ FACEBOOK (23/12/2026, accord de Jean-Michel). Facebook garde le post
# et le publie lui-même à l'heure dite : ni cron, ni Make, ni PC. Visible et annulable dans Meta Business Suite.
#
# Usage : scripts/facebook-programmer.sh <file.json> <essai|programmer|verifier|etat>
#   file.json : date_prevue, heure_nc (HH:MM), image (chemin dans le dépôt), message
#   essai      : tous les contrôles, rien n'est envoyé
#   programmer : dépose le post. SANS DOUBLON : refuse si le même texte est déjà programmé ou publié.
#   etat       : LECTURE SEULE avant le jour dit : le post est-il toujours programmé ? Erreur sinon (25/12/2026).
#   verifier   : le jour même après l'heure, le post est-il en ligne et visible sans compte ?
# env FB_PAGE_TOKEN
# ---------------------------------------------------------------------------
set -uo pipefail
F="${1:?fichier}"; MODE="${2:?essai, programmer, verifier ou etat}"
PAGE=552866114572775; G="https://graph.facebook.com/v19.0"; T="$(mktemp -d)"
err() { echo "::error title=Facebook programmé::$1"; exit 1; }
[ -n "${FB_PAGE_TOKEN:-}" ] || err "FB_PAGE_TOKEN vide."
lire() { curl -s --max-time 60 -G "$G/$1" --data-urlencode "fields=$2" --data-urlencode "limit=50" --data-urlencode "access_token=$FB_PAGE_TOKEN"; }
DATE=$(jq -r .date_prevue "$F"); HEURE=$(jq -r .heure_nc "$F"); IMAGE=$(jq -r .image "$F"); jq -j .message "$F" > "$T/message.txt"
QUAND=$(TZ=Pacific/Noumea date -d "$DATE $HEURE" +%s) || err "date illisible."
DEBUT=$(jq -r '.message[0:70]' "$F")
[ "$(wc -m < "$T/message.txt")" -ge 80 ] || err "message trop court."

lire "$PAGE/posts" "id,message,created_time,permalink_url" > "$T/publies.json"
lire "$PAGE/scheduled_posts" "id,message,scheduled_publish_time" > "$T/prevus.json"
jq -e .data "$T/publies.json" >/dev/null && jq -e .data "$T/prevus.json" >/dev/null || err "lecture de la Page impossible : $(jq -c '.error.message' "$T/publies.json" "$T/prevus.json" | tr '\n' ' ')"
meme() { jq -c --rawfile m "$T/message.txt" '[.data[] | select(((.message // "") | gsub("\\s+";" ")) == ($m | gsub("\\s+";" ")))][0] // empty | del(.message)' "$1"; }
PUBLIE=$(meme "$T/publies.json"); PREVU=$(meme "$T/prevus.json")

# Vu par un visiteur sans compte ? Vrai navigateur obligatoire : curl reçoit une page d'erreur même pour un post visible.
visible() {
  local M H; M=$(jq -rn --arg m "$2" '[$m | match("[A-Za-zÀ-ÿ]+( [A-Za-zÀ-ÿ]+){2}").string][0] // ""'); H=$(jq -rn --arg u "$1" '$u|@uri')
  timeout 60 google-chrome --headless=new --no-sandbox --disable-gpu --lang=fr-FR --user-data-dir="$T/chrome" --virtual-time-budget=15000 \
    --dump-dom "https://www.facebook.com/plugins/post.php?href=$H&show_text=true&width=500&locale=fr_FR" > "$T/public.html" 2>/dev/null
  echo "Contrôle public : $(wc -c < "$T/public.html") octets, recherche « $M »"
  [ -n "$M" ] && grep -q "$M" "$T/public.html" && ! grep -q "plus disponible" "$T/public.html"
}

if [ "$MODE" = "verifier" ]; then
  [ -n "$PUBLIE" ] || err "le post du $DATE $HEURE n'est PAS en ligne (encore programmé : ${PREVU:-non})."
  LIEN=$(jq -r .permalink_url <<< "$PUBLIE")
  visible "$LIEN" "$(cat "$T/message.txt")" || err "post publié mais PAS visible sans compte : $LIEN"
  echo "::notice title=Facebook programmé::en ligne et visible de tous — $PUBLIE"; exit 0
fi

if [ "$MODE" = "etat" ]; then
  echo "::notice title=Posts programmés chez Facebook::$(jq -r '"\(.data | length) au total : " + ([.data[] | "\(.id) à \(.scheduled_publish_time + 39600 | todate | .[0:16]) NC"] | join(" ; "))' "$T/prevus.json")"
  [ -n "$PREVU" ] || [ -n "$PUBLIE" ] || err "le post du $DATE $HEURE n'est PLUS programmé chez Facebook (annulé, ou perdu)."
  LU=$(jq -r '.scheduled_publish_time // empty' <<< "$PREVU"); [ -z "$LU" ] || [ "$LU" = "$QUAND" ] || err "programmé à $LU au lieu de $QUAND."
  echo "::notice title=Facebook programmé::état bon — programmé : ${PREVU:-non} — publié : ${PUBLIE:-non}"; exit 0
fi

[ -z "$PUBLIE" ] || { echo "::notice title=Facebook programmé::déjà PUBLIÉ, rien à faire — $PUBLIE"; exit 0; }
if [ -n "$PREVU" ]; then
  echo "::notice title=Facebook programmé::déjà PROGRAMMÉ, rien à faire — $PREVU"
  # Répétition du contrôle public sur le dernier post en ligne, pour savoir AVANT le jour dit qu'il fonctionne.
  D=$(jq -r '[.data[] | select(.message)][0]' "$T/publies.json")
  visible "$(jq -r .permalink_url <<< "$D")" "$(jq -r .message <<< "$D")" && echo "::notice title=Contrôle public::fonctionne (dernier post du $(jq -r '.created_time[0:10]' <<< "$D") visible sans compte)." \
    || echo "::warning title=Contrôle public::dernier post non vu sans compte : à examiner avant le $DATE."
  exit 0
fi
RESTE=$(( QUAND - $(date +%s) ))
[ "$RESTE" -gt 1200 ] && [ "$RESTE" -lt 2500000 ] || err "heure hors des limites de Facebook (20 minutes à 28 jours) : dans $RESTE s."
[ "$(head -c 8 "$IMAGE" | od -An -tx1 | tr -d ' \n')" = "89504e470d0a1a0a" ] || err "image PNG absente ou illisible : $IMAGE"
echo "Prêt : « $DEBUT… » — $(wc -m < "$T/message.txt") caractères — $IMAGE — $(TZ=Pacific/Noumea date -d "@$QUAND" '+%A %d/%m/%Y %Hh%M') NC"
[ "$MODE" = "programmer" ] || { echo "::notice title=Facebook programmé (essai)::contrôles bons, rien n'est envoyé."; exit 0; }

CODE=$(curl -s --max-time 120 -o "$T/rep.json" -w "%{http_code}" -X POST "$G/$PAGE/photos" -F "source=@$IMAGE;type=image/png" -F "message=<$T/message.txt" \
  -F "published=false" -F "scheduled_publish_time=$QUAND" -F "access_token=$FB_PAGE_TOKEN")
[ "$CODE" = "200" ] || err "Facebook — HTTP $CODE $(jq -c '.error | {message,code,error_subcode}' "$T/rep.json" 2>/dev/null). Vérifier Meta Business Suite avant de relancer."
sleep 6
lire "$PAGE/scheduled_posts" "id,message,scheduled_publish_time" > "$T/prevus.json"; PREVU=$(meme "$T/prevus.json")
[ -n "$PREVU" ] || err "Facebook a accepté l'envoi mais le post n'apparaît pas dans les posts programmés. Vérifier Meta Business Suite."
LU=$(jq -r '.scheduled_publish_time' <<< "$PREVU")
[ "$LU" = "$QUAND" ] || err "programmé à $LU au lieu de $QUAND."
echo "::notice title=Facebook programmé::PROGRAMMÉ et relu chez Facebook : $(TZ=Pacific/Noumea date -d "@$LU" '+%d/%m/%Y %Hh%M') NC — $PREVU"
