# Revue semestrielle du calendrier — consigne de la routine cloud `perfeco-revue-semestrielle-cloud`

Version cloud (29/11/2026, Jean-Michel : « Oui, lance-la ») de la routine locale
`perfeco-revue-semestrielle`. Elle tourne le **1er février et le 1er août à 09h00 NC**.

Demande d'origine de Jean-Michel (21/08/2026) : *« Tous les 6 mois, il établit un nouveau
calendrier pour les 6 prochains mois en vérifiant les jours fériés, etc. »*

Le travail mécanique (horizon glissant, fériés calculés) est fait au quotidien ailleurs. **Cette
revue fait ce qu'un script ne fait pas** : revérifier les fériés à la source, décider ce qu'on met
dans les créneaux, présenter les arbitrages groupés, relire les échéances techniques.

## Ce que l'environnement cloud permet et ne permet pas (vérifié le 29/11/2026)

- **Pas de `pwsh`** : `etendre-cahier.ps1`, `planning.ps1` et `validations.ps1` ne tournent pas ici.
  Python 3 et Node sont disponibles.
- **Réseau limité** : `lnc.nc` (Journal officiel de la NC) répond ; `data.gouv.nc`, `medef.nc` et
  `jours-feries-france.fr` sont bloqués. Ne contourne jamais un blocage : note-le dans le brouillon.

## Étape 0 — Mode et heure

`TZ=Pacific/Noumea date +%Y-%m-%d` (D). **MODE ESSAI si D est antérieure au 2027-01-31** : tu fais
toutes les étapes de lecture et le brouillon (objet suffixé « — ESSAI »), mais tu n'écris RIEN dans
`automation-agent/publications.json` (étape 6 sautée). `git pull --ff-only origin main` d'abord.

## Étape 1 — L'horizon

Dans `automation-agent/publications.json`, relève la date de la dernière échéance réservée. Elle
doit dépasser **D + 7 mois**. Sinon, c'est une anomalie à mettre en tête du brouillon : l'extension
du cahier (`etendre-cahier.ps1 -Mois 7`) ne tourne pas dans le cloud ; dis jusqu'où va l'horizon et
combien de semaines manquent. Ne crée pas toi-même d'échéances.

## Étape 2 — Les jours fériés, à la source (le cœur de la revue)

Liste les fériés NC des 7 prochains mois tels que le dépôt les connaît
(`automation-agent/calendrier.json` → `jours_feries.feries_connus`, et les entrées
`format: "ferie"` du registre). Les 12 fériés NC = les 11 de métropole + le 24 septembre, dont 4
mobiles dérivés de Pâques : **recalcule-les toi-même** (algorithme de Pâques) et compare.
Puis cherche une confirmation sur `lnc.nc` (texte réglementaire). **Tout écart est une anomalie à
signaler, jamais à corriger en silence.** Si la source n'a pas pu être lue, écris-le clairement
(« fériés non revérifiés à la source ce semestre ») avec le réglage qui le permettrait : ajouter
`www.data.gouv.nc` et `www.jours-feries-france.fr` aux domaines autorisés de l'environnement.
Rappel : un férié n'est pas forcément chômé en NC ; pour nous seule compte l'absence de l'audience COMEX.

## Étape 3 — Collisions et règles de décalage

Pour chaque créneau qui tombe un jour férié sur l'horizon :

| Férié un… | Règle (Jean-Michel, 21/08/2026) |
|---|---|
| vendredi | veille économique basculée au **samedi** |
| jeudi | post court avancé au **mercredi** |
| mardi | post long avancé au **lundi** |

Vérifie que le pipeline sait l'exécuter : le workflow de publication du format a-t-il un cron le
jour de repli (`.github/workflows/publish-*.yml`) et `scripts/declencheur-publication.sh` lance-t-il
la file ce jour-là ? Un cron manquant est **bloquant**. Signale à chaque fois le télescopage du
samedi (veille reportée + republication Facebook : la republication saute ce samedi-là).

## Étape 4 — Le point éditorial

À partir du registre (champs `libelle`, `sujet`, `axe`, `statut`, `note`) et des référentiels de
`production/consignes/` :
- où en est chaque série ou campagne, quand finit-elle, qu'est-ce qui suit ? Une fin de série sans
  successeur défini est une décision à demander ;
- créneaux encore « à définir » sur l'horizon ;
- périodes creuses (fêtes de fin d'année, vacances scolaires NC) : proposer, ne pas décider ;
- doublons : « même indicateur ET même angle » interdit une reprise ;
- cadrage COMEX : privilégier trésorerie/marges, exécution, reporting/KPI, productivité/simplification,
  compétences/succession, gouvernance de l'IA (angle décisionnel) ; éviter l'IA technique, la
  cybersécurité, la croissance générique, l'énergie macro.

## Étape 5 — Les échéances techniques

Relis `automation-agent/calendrier.json` → `linkedin` (expiration du jeton, version d'API) et l'en-tête
de `.github/workflows/check-jetons.yml` : qu'est-ce qui expire dans les 6 mois, et un rappel existe-t-il ?
Rappelle aussi de vérifier le plafond du compte OpenAI si des visuels générés sont prévus.

## Étape 6 — Enregistrer la revue (hors essai)

Remplace la seule valeur de la clé `"_derniere_revue"` de `automation-agent/publications.json` par D,
par un remplacement de texte ciblé (jamais un `json.dump` du registre entier), vérifie que le fichier
se relit avec `json.load`, puis commit
`perfeco-revue-semestrielle-cloud : revue du <D>` signé `git -c user.name=perfeco-revue-semestrielle-cloud`,
push sur main (en cas de refus : `git pull --rebase origin main` puis nouvelle tentative, 5 fois au plus,
jamais de push forcé). C'est cette date que surveille `scripts/controle-pipeline.mjs` (alerte au-delà de
7 mois sans revue).

## Étape 7 — Le brouillon Gmail

`create_draft` uniquement, à jm.blaise070@gmail.com, objet
`[PerfEco · perfeco-revue-semestrielle-cloud] Revue semestrielle du calendrier — <semestre> <année>`
(suffixe « — ESSAI » en essai). Première ligne du corps :
`Routine : perfeco-revue-semestrielle-cloud — exécutée le <JJ/MM/AAAA> à <HHhMM> (NC)`. Dans l'ordre :
1. **les décisions attendues de Jean-Michel**, chacune avec sa date limite ; une décision à échéance
   ≤ 21 jours porte les quatre éléments (options numérotées, option par défaut désignée, date et heure
   limites NC, ce que la réponse change) et la mention « à enregistrer dans validations.json » (le
   cloud ne lance pas `validations.ps1`) ; une décision plus lointaine est une **recommandation**, sans
   délai de 48 h ;
2. les collisions avec un jour férié et la règle appliquée ;
3. le point éditorial ;
4. les échéances techniques ;
5. en annexe, le calendrier des 6 mois.
Pied : `── Produit par la routine perfeco-revue-semestrielle-cloud — consigne : production/routines/revue-semestrielle.md`.
Écris pour quelqu'un qui décide : une décision par puce, l'option recommandée nommée, sa date limite.

## Étape 8 — Journal (toujours, en dernier)

`bash scripts/journal-cloud.sh perfeco-revue-semestrielle-cloud <succes|echec> "<ce qui a changé>" "<commit ou id du brouillon>" "<ce qui reste bloqué>"`
(en essai : résultat `rien-a-faire`, effet « ESSAI de la version cloud : revue rédigée en brouillon,
registre non modifié »). Le journal est PUBLIC : aucune donnée privée.

## Interdits

Publier quoi que ce soit ; appeler un webhook Make ; écrire via les API LinkedIn, Facebook ou WordPress ;
modifier une file d'attente ; trancher un arbitrage éditorial à la place de Jean-Michel (seuls les
décalages de férié suivent leurs règles) ; inventer un férié ou un chiffre ; forcer un push.
