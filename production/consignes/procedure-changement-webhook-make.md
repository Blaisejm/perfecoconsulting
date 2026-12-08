# Procédure — changer l'adresse du webhook Make (09/12/2026)

Origine : le 06/12/2026, l'adresse du webhook a été changée et le secret GitHub
`MAKE_WEBHOOK` « mis à jour », mais avec une valeur qui ne correspondait pas. Rien ne
l'a vu avant le mardi 08/12 à 11h00 : la Company Page n'a rien reçu (issue #28).

## Étapes, dans cet ordre

1. **Make** : créer le nouveau webhook, le brancher sur le scénario « PerfEco Social
   Publisher » (6916780), enregistrer le scénario, vérifier qu'il reste actif.
2. **Jean-Michel** (jamais Claude : c'est un secret) : copier l'URL du webhook depuis
   Make → Webhooks → le webhook → Webhook URL, la coller dans GitHub → Settings →
   Secrets and variables → Actions → `MAKE_WEBHOOK` → Update secret. Sans espace ni
   retour à la ligne. Ne jamais coller l'adresse dans une conversation, un fichier
   ou un brouillon : le dépôt est PUBLIC.
3. **Preuve, sans rien publier** : lancer le contrôle « Vérification santé
   pré-publication » (Actions → Run workflow, ou tout push de
   `scripts/verif-webhook-secret.sh`). L'étape « Secret MAKE_WEBHOOK = webhook du
   scénario » doit afficher ✅. Tant qu'elle n'est pas verte, la rotation n'est PAS
   terminée — la date « Updated » du secret ne prouve rien.
4. **Seulement ensuite** : supprimer les anciens webhooks, après avoir vérifié qu'aucune
   tâche locale, **aucune routine cloud** (RemoteTrigger list) et aucun workflow ne les
   cite.

## Filets automatiques

- Chaque matin (lundi → vendredi, 07h00 NC), `check-avant-publication.yml` compare le
  secret au webhook branché sur le scénario, **par l'API Make, sans appeler le webhook**.
  Un écart fait échouer le contrôle et ouvre une issue « alerte » — la veille de la
  publication au plus tard.
- Juste avant chaque appel, `scripts/garde-make.sh` refait la comparaison : un écart
  donne une erreur explicite au lieu d'un refus muet de Make.
- Si une publication a malgré tout manqué la Company Page :
  `automation-agent/rattrapage-company.json` (workflow `rattrapage-company.yml`) la
  renvoie à la seule Company Page, sans doublon perso ni Facebook. Puis clore l'entrée
  dans `automation-agent/publications.json` (statut `publie` + preuve), sinon le filet
  de nuit la signale le lendemain.
