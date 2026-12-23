# Contrôle visuel obligatoire, avant et après diffusion

Demande de Jean-Michel du 23/12/2026. Vaut pour TOUTE routine qui produit, met en file, surveille ou
relit une publication (mardi, jeudi, vendredi, reprise Facebook du samedi, veille COMEX). Les routines
sont **autorisées et tenues** de regarder les images (outil `Read`) et les pages publiées (lecture
seule), et de corriger un visuel défectueux avant sa diffusion, sans demander d'accord.

Outil : `automation-agent/controle-visuel.py` (`python3` dans le cloud, `python -X utf8` sur le PC).

## 1. AVANT diffusion : aucune image ne reste en file sans contrôle

Pour chaque image de la file (4:5, carré Facebook, chaque slide du carrousel), une fois la file écrite :

1. `controle-visuel.py mesurer <png> --sortie <dossier temporaire>` puis regarde avec `Read` **l'image
   ET l'aperçu téléphone**. Pour une couverture ou un 4:5, ajoute `apercu-recadrage.py`.
2. Juge les six critères :

| Critère | Accepté seulement si |
|---|---|
| Personnes | chaque visage est entier et dégagé : ni texte, ni logo, ni voile, ni dégradé, ni bord. Compte-les |
| Logo | au moins 18 % de la largeur (300 px sur 1200 avec le générateur), net, contrasté |
| Textes | tous lisibles sur l'aperçu téléphone sans zoomer (repère : 28 px au moins sur 1200) ; aucun mot seul à la ligne |
| Contraste | blanc ou or sur bleu, bleu sur clair ; jamais de texte posé sur une photo sans fond |
| Cadrage | rien de coupé, rien de collé à un bord |
| Équilibre | aucun aplat bleu vide de plus de 8 % de la hauteur |

3. **Un défaut = tu corriges** : `--position`, autre photo de la banque, texte raccourci, réexport, puis
   retour au point 1. Ne valide jamais un défaut « mineur ».
4. Enregistre :
   `controle-visuel.py valider --image public/slides/W<SS>/<nom>.png --visages 5 --degages 5 --logo-largeur 24 --textes ok --contraste ok --cadrage ok --par <routine>`
   (`--interieure` pour une slide intérieure de carrousel : ni groupe ni logo à 18 % exigés).
   Le script refuse un visuel défectueux. N'écris jamais « ok » sans avoir regardé l'image.
5. Ajoute `automation-agent/controles-visuels/` au commit de la file.

Le contrôle est lié à l'empreinte du fichier : **une image réexportée doit être recontrôlée.**
`scripts/controle-pipeline.mjs` (chaque jour, 16h00 NC) signale toute image en file sans contrôle
valable, et passe en alerte bloquante à 3 jours ou moins de la diffusion.

## 2. APRÈS diffusion : regarder la vraie page

**Fait dans le cloud, PC éteint** (23/12/2026) par la routine `controle-visuel-cloud`, chaque jour à 12h40 NC :

1. Pour chaque publication à revoir (résultat absent, ancien, ou sans l'un des canaux dus, dont la reprise
   `facebook_samedi` du jeudi), elle dépose `automation-agent/demandes-captures/<id du registre>.json`
   et pousse. Le workflow `captures-apres-publication.yml` photographie les posts publics en 2 à 3 minutes
   et range tout dans `automation-agent/captures-apres/<id>/` (`resultat.json` + images).
2. Elle REGARDE (`Read`) les captures `linkedin_company.jpg` et `facebook.jpg`, puis les images servies
   `linkedin_company-image.jpg` et `facebook-image.jpg`. Le module d'intégration recadre l'image en hauteur :
   le cadrage, le logo et les visages se jugent sur l'image servie, pas sur la capture. Elle
   compare le texte de `resultat.json` à celui de la file, et vérifie `nombre_posts_du_jour` = 1.
   **`visible_du_public` = false est le défaut le plus grave** : le post existe mais aucun visiteur ne le voit.
   Verdict `defaut`, en tête du brouillon. (Du 22/11 au 23/12/2026, tous les posts Facebook envoyés en direct
   étaient dans ce cas : application Meta « Non publiée », publiée depuis. Conduite à tenir : `automation-agent/facebook-direct.json`.)
3. Profil personnel : LinkedIn exige une connexion, on ne contourne pas. `--verdict meme_visuel
   --constat "<preuve du départ>"` : même image et même texte que la page entreprise, départ prouvé par
   le champ `preuve` du registre (opérations Make). Sans cette preuve : `inaccessible`.

Une routine locale qui a Claude in Chrome peut aussi regarder la page réelle. Dans tous les cas, rejuge les
six critères **tels qu'affichés** (recadrage de la plateforme compris). Lecture seule : aucun clic sur J'aime, Modifier, Supprimer,
Republier. Puis :

`controle-visuel.py apres --publication <id du registre> --canal <linkedin_company|linkedin_perso|facebook|facebook_samedi> --verdict ok --visages 5 --degages 5 --par <routine>`

- **Défaut** : `--verdict defaut --constat "<ce qui se voit>"`, puis `ameliorations.py ajouter` : la
  correction durable s'applique aux publications suivantes. Vérifie que la prochaine image en file n'a
  pas le même défaut ; sinon, corrige-la tout de suite.
- Un post déjà en ligne n'est **jamais** supprimé ni republié par une routine : si le défaut est grave
  (visages cachés, texte illisible), mets-le en tête du brouillon Gmail, Jean-Michel décide.
- **Page inaccessible** : `--verdict inaccessible --constat "<raison>"`. Le contrôle reste dû.
- Les autres routines cloud (création) ne font pas cette partie : `controle-visuel-cloud` s'en charge.

## 3. Ce qui reste à faire

`controle-visuel.py a-controler` liste les images en file sans contrôle et les publications jamais revues
en ligne (à partir du 23/12/2026). Code de sortie 0 : rien à faire.
