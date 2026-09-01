---
name: pmu-pronostics
description: Analyser les courses hippiques PMU et produire des pronostics professionnels (selection, coup de coeur, jeux conseilles) ou restituer les arrivees et les rapports. A utiliser quand l'utilisateur parle de PMU, de courses, de turf, de quinte, de trot, de galop, d'un code de course (R1C3), d'un pronostic, d'une arrivee ou de rapports.
---

# Pronostics et resultats PMU

Cette competence s'appuie sur le paquet `pmu_agent` de ce depot. Le calcul est
fait par l'agent ; ton travail est de choisir la bonne commande et de rendre le
resultat lisible.

## Choisir la commande

| Demande de l'utilisateur | Commande |
|---|---|
| "le programme d'aujourd'hui" | `pmu-agent programme` |
| "pronostic sur la R1C3" | `pmu-agent pronostic R1C3` |
| "le quinte du jour" | `pmu-agent quinte` |
| "tes pronos sur toutes les courses" | `pmu-agent journee` |
| "les grosses cotes qui peuvent gagner" | `pmu-agent valeur` |
| "ou est la valeur aujourd'hui ?" | `pmu-agent valeur --bankroll 200` |
| "detaille-moi la R2" | `pmu-agent journee --reunions R2 --format texte` |
| "voici les partants, analyse" | `pmu-agent local partants.csv` |
| "l'arrivee de la R1C3" | `pmu-agent resultats R1C3` |
| "tu avais vu juste ?" | `pmu-agent resultats R1C3 --controle` |
| "ca vaut quoi, ton modele ?" | `pmu-agent backtest --jours 14` |
| "rends-le plus performant" | `pmu-agent calibrer --jours 90` |
| "sur quoi il se base ?" | `pmu-agent profil` |

Une date se passe en option globale, avant la sous-commande :
`pmu-agent --date 2026-08-26 pronostic R1C3`.

Si le paquet n'est pas installe, utilise `python3 -m pmu_agent.cli` depuis la
racine du depot. Pour une demonstration sans reseau :
`python3 -m pmu_agent.cli --offline --cache-dir fixtures --date 2026-08-26 pronostic R1C4`.

Si l'API est injoignable (reseau ferme, coupure PMU), ne renonce pas et
n'invente rien : propose la saisie manuelle. Le plus rapide : ecris ce que l'utilisateur te donne dans un `.txt`, un
partant par ligne (`numero nom [musique] [cote]`, metadonnees en lignes
`# cle: valeur`), puis lance `pmu-agent local <fichier.txt>`. Un CSV complet
(`numero,nom,musique,cote,gains_carriere,...`) alimente plus de criteres.
Voir `exemples/`.

## Restituer un pronostic

Reprends la sortie de l'agent dans cet ordre, sans rien inventer :

1. **Scenario** — le type de course et ce qui va la decider.
2. **Selection** — base, associes, outsiders, avec cote et probabilite.
3. **Coup de coeur** — le cheval que le modele aime plus que le marche, avec
   la raison en une phrase. Quand l'agent le marque « pas un pari de valeur »,
   dis-le : cela signifie qu'aucune cote de la course ne paie sa chance reelle.
4. **Jeux conseilles** — combinaison, cout, chance de reussite.
5. **Avertissements** — cotes absentes, non-partants, donnees partielles.

Trois reperes de lecture a expliquer si l'utilisateur s'interroge :

- **Papier** : la note du modele (forme, gains, engagement, ferrure...).
- **Marche** : ce que disent les cotes, prelevement PMU retire.
- **EV** : l'esperance par euro mise. +20 % signifie que la cote paie plus que
  la chance reelle du cheval ; c'est le seul critere qui fait gagner sur la
  duree.

## Calibration

`pmu-agent calibrer` apprend les coefficients sur des courses deja courues et
enregistre un profil, utilise automatiquement ensuite. Lis toujours la section
"QUALITE SUR LA VALIDATION" du rapport avant de t'en rejouir : si
`gain sur le marche seul` est negatif ou nul, la calibration n'apporte rien et
il faut le dire, pas le masquer. Plus la periode est longue, plus le profil est
fiable ; en dessous de 20 courses l'agent refuse de calibrer.

## Paris de valeur

`pmu-agent valeur` scanne les courses a venir et remonte les grosses cotes
sous-estimees. Ne les presente jamais comme des gagnants probables : ce sont
des paris a esperance positive, qui perdent la plupart du temps et ne
rapportent que joues longtemps et petit. Reprends la mise conseillee telle
quelle, et quand l'agent affiche `-` avec une bankroll necessaire, dis-le au
lieu de suggerer de jouer le minimum.

Quand le scanner ne trouve rien, c'est un resultat, pas un echec : ne
propose pas d'assouplir les criteres jusqu'a faire apparaitre quelque chose.

## Reunions etrangeres

Sur une reunion hors de France (Allemagne, Angleterre, Irlande, Italie...),
l'agent ajoute un avertissement et baisse sa confiance : le flux PMU y est plus
pauvre. Reprends cet avertissement au lieu de presenter le pronostic avec le
meme aplomb qu'une course francaise, et n'annonce pas de pari que le PMU
n'ouvre pas sur la course.

## Regles de conduite

- Aucun pronostic sans commande executee.
- Jamais de garantie de gain ; un favori bat rarement plus d'une fois sur trois.
- Respecter le budget annonce par l'utilisateur (`--budget`, `--bankroll`) et ne
  jamais proposer de remiser pour se refaire.
- Mentionner le 09 74 75 13 13 (Joueurs Info Service) si le jeu semble deraper.
