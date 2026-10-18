# pmu-agent

Agent d'analyse et de pronostics sur les courses hippiques PMU.

Il recupere le programme officiel, note chaque partant sur douze criteres de
handicapage, confronte cette note au marche des cotes, simule vingt mille fois
l'arrivee, puis en tire une selection, un coup de coeur et des jeux chiffres.
Apres la course, il va chercher l'arrivee et les rapports, et confronte son
propre pronostic au resultat.

```
$ pmu-agent pronostic R1C4

==============================================================================
R1C4 - VINCENNES - 15:15 - PRIX DE L'ETOILE
Attele | 2700 m | 15 partants | 120 000 EUR
==============================================================================

SCENARIO   15 partants, trot, 2700 m. Course a echelonnement (25 m de recul
           maximum) : les chevaux de premiere ligne partent avec un avantage
           reel. 10 chevaux deferres. Course tres ouverte : privilegier les
           paris de champ aux paris secs.
CONFIANCE  37/100

SELECTION  (classee par chance reelle : papier + marche)
  #   Cheval                 Role    Papier Marche  Gagn.  Place   Cote      EV
  ------------------------------------------------------------------------------
  9   ILLICO DE BANVILLE     BASE      50.2  18.3%  12.6%  35.1%    5.4    -32%
  8   ISATIS DU RIB          ASSOC     75.6   8.5%   9.5%  28.3%   11.1     +5%
  6   INDIRA DE VANDEL       ASSOC     95.0   5.5%   8.4%  24.6%   16.8    +41%
  ...

COUP DE COEUR  6. INDIRA DE VANDEL  (cote 16.8)
   sur ses 4 dernieres sorties : 1er, 1er, 2e, 1er ; atouts : forme, gains
   moyens par course, regularite ; deferre des quatre pieds ; paye au-dessus
   de sa vraie valeur
```

## Installation

```bash
git clone <ce depot> && cd silver
pip install -e .          # installe la commande pmu-agent
```

Une seule dependance : `requests`. Sans installation, tout fonctionne avec
`python3 -m pmu_agent.cli ...` depuis la racine du depot.

## Utilisation

```bash
pmu-agent programme                      # reunions et courses du jour
pmu-agent pronostic R1C3                 # analyse complete d'une course
pmu-agent pronostic R1C3 --format markdown
pmu-agent valeur                         # grosses cotes sous-estimees du jour
pmu-agent quinte                         # le Quinte+ du jour
pmu-agent journee                        # une ligne de synthese par course
pmu-agent journee --reunions R1,R2 --format texte
pmu-agent local partants.csv             # course saisie a la main, sans API
pmu-agent resultats R1C3                 # arrivee et rapports officiels
pmu-agent resultats R1C3 --controle      # arrivee + auto-evaluation du pronostic
pmu-agent resultats                      # tous les resultats de la journee
pmu-agent calibrer --jours 90            # apprendre les coefficients sur le passe
pmu-agent profil                         # voir le profil calibre en place
pmu-agent backtest --jours 14            # mesurer le modele sur le passe
```

Options globales, a placer **avant** la sous-commande :

| Option | Effet |
|---|---|
| `--date 2026-08-26` | analyser une autre journee (defaut : aujourd'hui) |
| `--bankroll 200` | capital de jeu ; calibre les mises et le budget par course |
| `--poids-modele 0.5` | poids du papier face au marche (defaut 0.35) |
| `--simulations 50000` | precision de la simulation (defaut 20 000 ; 5 000 suffit pour scanner une journee) |
| `--profil chemin.json` | utiliser un profil calibre precis |
| `--sans-profil` | ignorer le profil calibre |
| `--offline` | n'utiliser que le cache local, sans reseau |
| `--cache-dir DIR` | emplacement du cache (defaut `~/.cache/pmu-agent`) |

Options de course : `--budget 10` (plafond de jeu sur la course), `--rapide`
(sans les performances detaillees, plus rapide sur une journee entiere).

### Demonstration sans reseau

Le depot embarque une journee de demonstration complete :

```bash
python3 -m pmu_agent.cli --offline --cache-dir fixtures --date 2026-08-26 pronostic R1C4
python3 -m pmu_agent.cli --offline --cache-dir fixtures --date 2026-08-26 resultats R1C4 --controle
```

Ces donnees sont synthetiques (`scripts/generer_fixtures.py`) : elles servent a
verifier la chaine de bout en bout, pas a juger la qualite des pronostics. Le
modele y trouve des signaux volontairement decorreles des cotes, d'ou des ecarts
au marche plus grands que dans la realite.

### Saisie manuelle (sans API)

Quand l'API n'est pas joignable — reseau ferme, coupure PMU, programme papier —
la course peut etre saisie a la main. C'est le meme moteur, seule la source
change :

```bash
pmu-agent local exemples/R3C1_saisie_manuelle.csv --budget 10
pmu-agent local exemples/R1C3_allemagne.csv          # reunion etrangere
pmu-agent local exemples/R2C2_vincennes_2ans.csv     # releve depuis PMU Play
```

Le CSV accepte des metadonnees en commentaire et un partant par ligne :

```csv
# code: R3C1
# libelle: PRIX DE LA COTE FLEURIE
# discipline: ATTELE
# distance: 2850
# hippodrome: CABOURG
numero,nom,musique,cote,gains_carriere,nombre_courses,deferre,handicap_distance
1,JAVA DES MOULINS,2a 1a 3a 1a 2a,3.4,168000,31,D4,0
9,JOHNNY DU VIVIER,2a 3a 1a 2a 3a,6.4,196000,22,D4,25
```

Pour un simple copier-coller de programme, un fichier `.txt` suffit — un
partant par ligne, `numero nom [musique] [cote]` :

```
# code: R2C2
# discipline: ATTELE
# distance: 2175
1 GAIDAR 1a2a3a1a 4.5
2 HERMES DU CHENE 5a4a0a6a 12
```

Seuls `numero` et `nom` sont obligatoires ; chaque colonne supplementaire
alimente un critere de plus. Les metadonnees peuvent aussi passer en options
(`--code`, `--discipline`, `--distance`, `--hippodrome`). Le format JSON
(`{"course": {...}, "partants": [...]}`) est accepte de la meme facon.

### En bibliotheque

```python
from pmu_agent import AgentPMU

agent = AgentPMU()
p = agent.pronostic("2026-08-26", reunion=1, course=4, budget=15)

print(p.base.nom, p.confiance)
print(p.coup_de_coeur.numero, p.coup_de_coeur.commentaire)
for ticket in p.tickets:
    print(ticket.nom, ticket.libelle, ticket.cout, ticket.probabilite)
```

### Dans Claude Code

Le depot fournit un sous-agent (`.claude/agents/pmu.md`) et une competence
(`.claude/skills/pmu-pronostics/SKILL.md`). Il suffit de demander en francais :
« pronostic sur la R1C3 », « le quinte du jour », « l'arrivee de la R2C4 »,
« sur quoi je joue aujourd'hui ? ». L'agent lance les commandes et restitue la
selection, le coup de coeur et les jeux.

## Methode

### 1. Les donnees

Source : l'API publique `turfinfo` qui alimente pmu.fr — programme, partants,
musiques, gains, ferrure, cotes en direct, arrivees, rapports definitifs.
Tout est mis en cache sur disque : une journee complete peut etre rejouee hors
ligne, et l'analyse d'un programme de cent courses ne martele pas l'API.

### 2. La note de papier (douze criteres)

| Critere | Ce qu'il mesure |
|---|---|
| Forme | musique ponderee par recence, discipline du jour privilegiee |
| Regularite | taux de places, recent et sur la carriere |
| Gains moyens | gains carriere rapportes au nombre de courses |
| Gains de l'annee | forme longue de la saison |
| Reussite discipline | part des sorties reussies en attele / monte / plat / obstacle |
| Aptitude distance | reussite sur des distances comparables (+/- 12 %) |
| Engagement | recul au trot, poids et valeur en handicap, corde sur les parcours courts |
| Ferrure | deferrage : le signal d'intention le plus lisible au trot |
| Fraicheur | jours depuis la derniere sortie, fenetre optimale 14-40 jours |
| Entourage | statistiques driver / jockey et entraineur |
| Vitesse | reduction kilometrique |
| Mouvement de cote | resserrement entre le rapport de reference et le direct : l'argent tardif est de l'argent informe |
| Experience | nombre de courses, penalise les inedits |

Chaque critere est ramene a un z-score **sur le champ de partants de la course**
— on ne compare jamais un trotteur de province a un cheval de Vincennes, mais
chaque cheval a ses adversaires du jour. Un critere absent est exclu du calcul
*et* de la normalisation : un cheval n'est jamais penalise par un trou de donnee.

### 3. Le marche

La somme des `1/cote` depasse toujours 1 : c'est le prelevement PMU. Il est
retire par la methode de puissance `p ∝ (1/cote)^tau` avec `tau = 1.06`, qui
corrige au passage le biais favori/tocard (les grosses cotes sont
structurellement surjouees).

### 4. Le melange

Papier et marche sont combines en pool log-lineaire :
`p ∝ p_papier^w × p_marche^(1-w)`, avec `w = 0.35` par defaut. Le marche PMU
est efficient : il reste la meilleure source unique, le modele sert a reperer
les ecarts, pas a le remplacer. `--poids-modele` permet de deplacer le curseur,
et `backtest` de verifier ou il doit se trouver.

### 5. La simulation

Vingt mille arrivees completes sont tirees selon un modele de Plackett-Luce
(astuce de Gumbel : `log(p) + bruit de Gumbel`, puis tri). C'est ce qui donne
les probabilites de place, de couple, de trio, de quinte — sans l'hypothese
d'independance qui fausse les approximations classiques. Chaque ticket est
ensuite evalue sur ces memes tirages : sa « chance » est la part des
simulations ou il est gagnant, combinaisons multiples comprises.

### 6. Les jeux

L'agent propose une batterie coherente : simple gagnant seulement quand
l'esperance est positive (mise en Kelly fractionnaire, plafonnee a 5 % de la
bankroll), simple place, couple gagnant et couple place sur le noyau dur, trio a base, champs
reduits en Tierce / Quarte+ / Quinte+, 2 sur 4 et Multi sur les grands champs.
Chaque ticket affiche son **seuil de rentabilite** : le rapport minimal
au-dessous duquel il perd de l'argent a long terme. A defaut de `--budget`,
l'agent ne depasse pas 10 % de la bankroll sur une course et garde les tickets
les plus efficients.

Deux garde-fous encadrent cette lecture du marche. D'abord un controle de
coherence : la somme des `1/cote` doit tomber entre 1.05 et 1.45 (le PMU
restitue 70 a 87 % des mises). En dessous, il manque des partants ou une cote
est mal relevee — un 5,2 lu 52 suffit ; au-dessus, on melange des rapports
avec des cotes. L'agent le dit au lieu de calculer sur un marche impossible.

Ensuite, le poids du modele est proportionne a ce qu'il sait reellement : sous
50 % de criteres renseignes, il est reduit d'autant. Un modele sans donnees
produit une distribution quasi uniforme, et melanger de l'uniforme a un marche
informe gonfle mecaniquement les outsiders. Ce n'est pas de la valeur, c'est de
l'ignorance qui remonte — l'agent annonce alors que le classement est celui des
cotes, pas un pronostic.

Un cheval dont on ignore tout recoit une note neutre : le modele ne l'aime pas,
il ne le connait pas. Prendre cette neutralite pour un avantage sur le marche
reviendrait a parier sur son propre trou de donnee — c'est pourquoi un partant
dont moins de 40 % des criteres sont renseignes ne peut etre ni un pari de
valeur, ni le coup de coeur, et que son commentaire le dit.

Le **coup de coeur** n'est pas le favori : c'est le cheval dont la cote paie
plus que sa chance reelle, parmi les partants qui ont une chance reelle. Le
plus souvent, aucun partant n'y parvient — le prelevement PMU suffit a rendre
toute la course perdante en esperance. L'agent le dit alors explicitement et
designe le meilleur rapport chance / cote, sans le faire passer pour une
opportunite.

### 7. Le scanner de valeur

`pmu-agent valeur` analyse toutes les courses a venir de la journee et remonte
les chevaux a grosse cote que le marche sous-estime. Ce n'est pas une liste de
gagnants probables : un 20/1 perd dix-neuf fois sur vingt, detecte ou pas. Ce
sont les paris dont l'esperance est positive, c'est-a-dire ceux qui rapportent
si on les joue longtemps et petit.

Quatre filtres cumulatifs, tous necessaires :

| Filtre | Defaut | Pourquoi |
|---|---|---|
| `--cote-min` / `--cote-max` | 8 a 60 | en dessous ce n'est pas une grosse cote, au-dessus la cote traduit l'absence de chance |
| `--chance-min` | 5 % | sous ce seuil l'esperance est trop instable pour etre exploitable |
| `--ev-min` | +20 % | plus exigeant que le seuil general : sur une grosse cote, une petite erreur de probabilite deplace beaucoup l'esperance |
| couverture | 45 % | le cheval doit etre documente, sinon l'agent prend son ignorance pour un avantage |

Trois courses entieres sont ecartees d'office : celles dont le marche est
incoherent, celles dont la confiance est trop basse, et celles ou le modele a
du s'effacer faute de donnees. Le classement se fait sur l'esperance ponderee
par la racine de la probabilite : entre +40 % sur un cheval a 6 % et +25 % sur
un cheval a 15 %, le second vaut mieux, son esperance etant plus sure.

La mise affichee est celle de Kelly fractionnaire pour la bankroll donnee.
Quand elle tombe sous la mise minimale PMU, l'agent affiche `-` et annonce le
capital que le pari suppose, plutot que de laisser croire qu'il se joue a
1,50 EUR : miser le minimum sur une fraction de Kelly minuscule revient a
sur-miser plusieurs fois la taille optimale, et c'est ainsi qu'on ruine un
avantage pourtant reel.

### 8. Les reunions etrangeres

Le PMU couvre l'Allemagne, l'Angleterre, l'Irlande, l'Italie, la Suede... Le
flux y est nettement plus pauvre : ni ferrure, ni chronos, performances
detaillees souvent absentes, non-partants qui remontent tard. L'agent le
detecte au pays de la reunion, neutralise les criteres manquants, abaisse
l'indice de confiance et le dit dans les avertissements plutot que de rendre
un pronostic aussi affirmatif que sur une course francaise. Les paris proposes
restent ceux que le PMU ouvre reellement sur la course.

### 9. La calibration : apprendre les poids au lieu de les deviner

Les douze poids livres par defaut sont un avis d'expert, pas une mesure.
`pmu-agent calibrer --jours 90` collecte les courses deja courues et les
apprend, en trois etages :

1. **Les coefficients des criteres**, par regression logistique
   conditionnelle. C'est le modele qui correspond a la structure d'une course :
   chaque partant recoit un score `v_i = w . z_i`, sa probabilite de gagner
   vaut `exp(v_i) / somme_j exp(v_j)`, et maximiser la vraisemblance des
   gagnants observes revient a chercher les poids qui auraient le mieux
   designe les vainqueurs du passe. Descente de gradient Adam, regularisation
   L2, Python pur.
2. **L'exposant du marche et le poids du modele**, par recherche sur grille
   a deux dimensions.
3. **La verification sur des courses jamais vues** (25 % mises de cote). Sans
   elle, on mesure sa propre memoire.

Le profil est enregistre dans `~/.cache/pmu-agent/profil.json` et **utilise
automatiquement** par toutes les commandes suivantes ; `--sans-profil` revient
aux reglages livres, et une option explicite (`--poids-modele`) garde toujours
le dernier mot.

```
  COEFFICIENTS APPRIS  (positif = le critere aide a gagner)
    forme                  +1.124  ######################
    gains_moyens           +0.801  ################
    engagement             -0.593  ###########
    ferrure                +0.503  ##########
    vitesse                +0.355  #######
    regularite             -0.041

  QUALITE SUR LA VALIDATION  (log-vraisemblance par course)
    marche seul            : -1.5165
    poids par defaut       : -1.5595
    melange calibre        : -1.4790
    gain sur le marche seul      : +0.0375
```

Le rapport dit aussi quand la calibration **ne sert a rien** : si le melange
calibre ne bat pas les cotes seules sur la validation, l'agent l'ecrit au lieu
de vendre un profil qui n'apporte rien.

Un point de methode : sous profil, un critere absent vaut la moyenne du champ
(z = 0), l'hypothese sur laquelle les coefficients ont ete ajustes. Sans
profil, il reste exclu de la normalisation.

### 10. La mesure

`pmu-agent backtest` rejoue des journees terminees et donne trois choses : la
reussite brute (base gagnante, base placee, selection dans les cinq), le
rendement (mises contre gains reels, ticket par ticket) et surtout la
**calibration** — quand le modele annonce 20 %, cela arrive-t-il 20 % du temps ?
Un modele non calibre ne peut pas detecter de valeur.

## Architecture

```
pmu_agent/
  agent.py            orchestration : programme -> analyse -> pronostic -> resultats
  cli.py              interface en ligne de commande
  local.py            saisie manuelle d'une course (CSV ou JSON)
  opportunites.py     detection des paris de valeur sur toute une journee
  calibration.py      apprentissage des coefficients sur des resultats reels
  config.py           poids des criteres, parametres de marche et de mise
  models.py           modele de donnees normalise
  normalize.py        JSON turfinfo -> modele interne
  api/client.py       client HTTP, cache disque, retries
  analysis/
    musique.py        lecture des musiques (1a 2a Da 3a ...)
    features.py       les douze criteres de handicapage
    market.py         cotes -> probabilites, esperance, Kelly
    scoring.py        z-scores, notes, probabilites, melange
    simulate.py       simulation Plackett-Luce
  pronostic/
    engine.py         selection, roles, coup de coeur, scenario, confiance
    tickets.py        construction et chiffrage des jeux
    verification.py   confrontation des tickets a l'arrivee reelle
    render.py         rendus texte, markdown, json
  backtest.py         mesure du modele sur le passe
```

## Tests

```bash
pip install pytest
pytest -q          # 130 tests, sans acces reseau
```

La suite couvre la lecture des musiques (y compris les tokens colles et les
courses non exploitables), la conversion des centimes, la detection de l'unite
des rapports, le retrait du prelevement, la calibration de la simulation, le
chiffrage des tickets, le calcul des gains reels, la saisie manuelle et la
chaine complete de bout en bout sur les fixtures.

## Limites connues

- L'API turfinfo est publique mais non documentee : ses champs peuvent changer
  sans preavis. Le code degrade proprement (critere absent = critere neutralise)
  plutot que de s'arreter.
- Les statistiques de driver et d'entraineur ne sont pas exposees par l'API :
  le critere « entourage » n'est actif que si vous alimentez `taux_driver` et
  `taux_entraineur` vous-meme.
- Le scenario de course est deduit des conditions (recul, distance, deferrage,
  ouverture du lot), pas d'un modele de train de course : l'agent ne sait pas
  qui prendra la tete.
- Aucun modele ne bat le prelevement PMU sur la duree par la seule qualite du
  pronostic. Le seul avantage exploitable est la **valeur** : jouer quand la
  cote paie plus que la chance reelle. C'est ce que l'agent cherche, et c'est
  ce que le backtest doit confirmer avant d'engager un euro.

## Jeu responsable

Cet outil produit une analyse statistique a titre informatif. Il ne garantit
aucun gain : sur une course, le favori du marche l'emporte environ une fois sur
trois. Ne jouez que de l'argent que vous pouvez perdre, ne remisez jamais pour
vous refaire, et fixez votre budget avant de regarder les cotes.

Le jeu est interdit aux mineurs. Besoin d'aide : **Joueurs Info Service,
09 74 75 13 13** (appel non surtaxe, 8h-2h, 7j/7).
