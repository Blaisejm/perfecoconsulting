#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# PREUVE QUE LE SECRET MAKE_WEBHOOK POINTE SUR LE WEBHOOK DU SCÉNARIO (09/12/2026)
#
# POURQUOI : le 06/12/2026, l'adresse du webhook a été changée dans Make et le secret
# GitHub MAKE_WEBHOOK « mis à jour » — mais avec une valeur qui ne correspondait pas.
# Rien ne l'a vu avant le mardi 08/12 à 11h00 : la Company Page n'a rien reçu
# (issue #28). Jean-Michel : « renforcer la procédure et éviter que cela ne se reproduise ».
#
# CE QUE FAIT LE SCRIPT, SANS RIEN ENVOYER AU WEBHOOK :
#   1. lit par l'API Make le webhook réellement branché sur le scénario 6916780 ;
#   2. compare son adresse au secret MAKE_WEBHOOK (dans le runner, jamais affichée) ;
#   3. signale aussi les espaces ou retours à la ligne collés avec l'adresse.
# Aucun appel au webhook : rien ne peut partir sur les réseaux.
#
# env : MAKE_WEBHOOK, MAKE_API_TOKEN
# Sortie 0 : secret = webhook du scénario.  1 : DIFFÉRENT (la publication échouera).
#        2 : vérification impossible (API illisible) — à traiter comme un avertissement.
# ---------------------------------------------------------------------------
set -uo pipefail
SCENARIO=6916780
API="https://eu1.make.com/api/v2"

[ -n "${MAKE_WEBHOOK:-}" ] || { echo "::error title=Secret MAKE_WEBHOOK::secret vide ou absent."; exit 1; }
[ -n "${MAKE_API_TOKEN:-}" ] || { echo "::warning title=Secret MAKE_WEBHOOK::MAKE_API_TOKEN absent — comparaison impossible."; exit 2; }

CODE=$(curl -s -o /tmp/vws-sc.json -w "%{http_code}" -H "Authorization: Token $MAKE_API_TOKEN" "$API/scenarios/$SCENARIO")
[ "$CODE" = "200" ] || { echo "::warning title=Secret MAKE_WEBHOOK::scénario illisible (HTTP $CODE) — comparaison impossible."; exit 2; }
HOOK_ID=$(jq -r '.scenario.hookId // empty' /tmp/vws-sc.json)
[ -n "$HOOK_ID" ] || { echo "::warning title=Secret MAKE_WEBHOOK::hookId absent de la réponse API du scénario $SCENARIO — comparaison impossible."; exit 2; }

CODE=$(curl -s -o /tmp/vws-hk.json -w "%{http_code}" -H "Authorization: Token $MAKE_API_TOKEN" "$API/hooks/$HOOK_ID")
[ "$CODE" = "200" ] || { echo "::warning title=Secret MAKE_WEBHOOK::webhook $HOOK_ID illisible (HTTP $CODE) — comparaison impossible."; exit 2; }
NOM=$(jq -r '.hook.name // "?"' /tmp/vws-hk.json)
UDID=$(jq -r '.hook.udid // empty' /tmp/vws-hk.json)
URL=$(jq -r '.hook.url // empty' /tmp/vws-hk.json)
if [ -z "$URL" ] && [ -z "$UDID" ]; then echo "::warning title=Secret MAKE_WEBHOOK::adresse du webhook $HOOK_ID absente de la réponse API — comparaison impossible."; exit 2; fi
[ -n "$URL" ] || URL="https://hook.eu1.make.com/$UDID"
rm -f /tmp/vws-sc.json /tmp/vws-hk.json

# Espaces / retours à la ligne collés avec l'adresse.
PROPRE=$(printf '%s' "$MAKE_WEBHOOK" | tr -d '[:space:]')
if [ "$PROPRE" != "$MAKE_WEBHOOK" ]; then
  echo "::warning title=Secret MAKE_WEBHOOK::le secret contient des espaces ou un retour à la ligne — à recoller proprement."
fi

if [ "$PROPRE" = "$URL" ] || { [ -n "$UDID" ] && [ "${PROPRE##*/}" = "$UDID" ]; }; then
  echo "✅ Secret MAKE_WEBHOOK = webhook branché sur le scénario $SCENARIO (« $NOM »)."
  exit 0
fi
echo "::error title=Secret MAKE_WEBHOOK::le secret ne correspond PAS au webhook branché sur le scénario $SCENARIO (« $NOM »). La prochaine publication n'atteindra pas Make. Recoller l'adresse : Make → Webhooks → « $NOM » → copier l'URL ; GitHub → Settings → Secrets → MAKE_WEBHOOK."
exit 1
