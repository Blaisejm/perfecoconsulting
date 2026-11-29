# Demandes d'images (routines cloud)

Une routine cloud dépose ici `<id>.json` (`id`, `prompt`, `format` square|portrait|landscape, `qualite` low|medium|high, `demandeur`),
puis commit + push sur main. Le workflow `generer-image.yml` génère l'image (gpt-image-2), la publie sous
`https://www.perfeco.nc/slides/generes/<id>.png` (2 à 5 min de déploiement) et écrit `<id>.resultat.json`
(`statut` ok | echec | refus, `url`, `erreur`). Plafond : 6 images par jour. Dépôt PUBLIC : le prompt ne contient
ni nom de client, ni prospect, ni donnée personnelle.
