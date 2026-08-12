# 10 — Protocole d'expérience

*Dernière révision : 2026-08-08*

Ce document traduit l'objectif — « un bot qui trade seul, à risque minimal, sur
un petit budget, et dont on comprend après coup comment il s'y est pris » — en
un protocole exécutable, avec des critères de succès et d'arrêt définis
**à l'avance**.

## 1. Question de recherche

> Un agent qui alloue dynamiquement le capital entre plusieurs stratégies
> connues et faiblement corrélées, sous contraintes de risque dures, obtient-il
> un **meilleur rendement ajusté du risque** et un **drawdown maximal plus
> faible** qu'(a) une pondération fixe de ces mêmes stratégies et (b) un simple
> buy-and-hold ?

Cette formulation est falsifiable et le résultat est informatif dans les deux
sens : si l'agent perd contre la pondération fixe, on aura appris quelque chose
de précis sur la valeur ajoutée de l'allocation adaptative.

## 2. Ce qui est fixé à l'avance (et non renégociable)

À compléter avec l'utilisateur avant la phase 3 :

| Paramètre | Valeur | Statut |
|---|---|---|
| `CAPITAL_EXPERIENCE` | à définir (€) | **à décider** |
| `PERTE_MAX_ACCEPTABLE` | 100 % du capital d'expérience | posé |
| `DRAWDOWN_ARRET` | 15 % *(proposition)* | **à confirmer** |
| `PERTE_JOUR_MAX` | 3 % *(proposition)* | **à confirmer** |
| `RISQUE_PAR_TRADE` | ≤ 1 % | posé |
| `HORIZON_MIN_EVALUATION` | 6 mois | posé |
| `MARCHE` | crypto spot *(hypothèse)* | **à confirmer** |
| `FREQUENCE_CIBLE` | ≤ 5 trades / semaine | posé (voir doc 05) |
| Levier | **aucun** | posé |
| Vente à découvert | non en phase initiale | posé |

Le capital d'expérience doit être traité comme un **budget de recherche** :
une somme dont la perte totale est acceptable et n'a aucune conséquence.

## 3. Phases

### Phase 1 — Socle de connaissances *(en cours)*
Constituer `knowledge/`. **Livrable** : les documents 01 à 10.
**Critère de sortie** : les décisions de conception structurantes (marché,
familles de stratégies candidates, contraintes de risque) sont arrêtées et
justifiées par écrit.

### Phase 2 — Infrastructure de simulation
1. Collecteur de données (OHLCV + funding), stockage `raw/` immuable.
2. Contrôle qualité des données (checklist doc 08 §2).
3. Moteur de backtest event-driven, causal par construction, avec modèle de
   coûts réaliste (doc 05).
4. Utilitaires de validation : walk-forward, CPCV, DSR, PBO (doc 04).
5. Couche RISQUE, **écrite et testée avant toute stratégie**.

**Critère de sortie** : le moteur reproduit correctement une stratégie triviale
connue (ex. buy-and-hold), et les tests unitaires de la couche de risque passent,
y compris les cas limites.

### Phase 3 — Stratégies de base
Implémenter 3 à 5 stratégies simples et bien comprises, issues de familles
différentes (doc 02) : un trend-follower, un mean-reverter, éventuellement un
carry sur funding, et une position de référence en cash.

**Critère de sortie** : chaque stratégie est caractérisée hors échantillon —
rendement, Sharpe, Sortino, max drawdown, corrélation aux autres, sensibilité
aux coûts. Certaines seront non rentables : **c'est une information utile, on
les garde documentées.**

### Phase 4 — Agent d'allocation
La couche décisionnelle. Entrées : état de marché, régime estimé, performance
récente de chaque stratégie, état du portefeuille. Sortie : pondérations cibles.

Comparateurs obligatoires (baselines) :
- Pondération égale fixe
- Pondération inverse-volatilité
- Buy-and-hold
- 100 % cash

**Un agent qui ne bat aucune de ces baselines n'a pas de raison d'exister.**
C'est le test le plus important du projet.

**Critère de sortie** : sur le holdout final (jamais utilisé auparavant),
l'agent bat au moins la pondération égale en Sortino et en max drawdown.

### Phase 5 — Paper trading
≥ 3 mois, en conditions réelles de marché, sans argent, avec **exactement le
même code** que le live (seule la couche EXÉCUTION diffère).

**Critères de sortie** :
- Zéro incident système non résolu (crash, désynchronisation, ordre fantôme).
- Kill-switch testé avec positions ouvertes.
- La distribution des rendements live est **cohérente** avec celle du backtest.
  Un écart significatif signale un biais non identifié → retour phase 2.
- Le slippage réalisé est ≤ au slippage modélisé.

### Phase 6 — Capital réel minimal
Seulement si la phase 5 valide **tous** ses critères. Démarrer au montant
minimal viable, augmenter uniquement par paliers, après plusieurs mois stables.

## 4. Critères d'arrêt (à respecter sans discussion)

Le trading s'arrête et l'expérience est réévaluée si :

- Drawdown > `DRAWDOWN_ARRET`
- Perte journalière > `PERTE_JOUR_MAX` (arrêt jusqu'au lendemain)
- Écart de réconciliation non expliqué
- Divergence significative entre performance live et backtest
- Un bug ayant causé un ordre non intentionnel
- Sharpe glissant 3 mois négatif au-delà de l'horizon d'évaluation

**Le réarmement est toujours manuel** et suppose une analyse écrite dans
`journal/`.

## 5. Ce qui sera mesuré

Au-delà du P&L — qui, sur un petit capital et quelques mois, sera
**statistiquement non concluant** :

| Catégorie | Métriques |
|---|---|
| Performance | Rendement net, Sharpe, Sortino, Calmar, profit factor |
| Risque | Max drawdown, durée de recouvrement, VaR/CVaR, exposition moyenne |
| Exécution | Slippage réalisé vs modélisé, taux de remplissage, ratio maker/taker |
| Comportement de l'agent | Turnover d'allocation, stabilité des décisions, réactivité au régime |
| Attribution | Contribution de chaque stratégie, contribution de l'allocation vs des stratégies |
| Auditabilité | % de décisions rejouables à l'identique, cohérence justification/déterminants réels |
| Fiabilité | Uptime, incidents, déclenchements de kill-switch |

## 6. Attribution : répondre à « comment il s'y est pris »

Trois niveaux, du plus faible au plus fort :

1. **Le récit de l'agent** (`rationale`). Le plus lisible, le moins fiable —
   c'est ce que l'agent *dit*, pas nécessairement la cause. À ne jamais prendre
   pour une explication causale.
2. **La décomposition quantitative** : combien du P&L vient de chaque stratégie,
   combien de l'allocation, combien des contraintes de risque (comparer
   l'intention de l'agent à ce qui a été exécuté après clamp).
3. **Les ablations** : rejouer la période en retirant une entrée (le régime, une
   feature, l'historique de performance) et mesurer le changement de décisions.
   C'est le seul niveau qui établit une causalité.

Les trois doivent être produits. Le niveau 3 est ce qui transforme l'expérience
en connaissance réutilisable.

## 7. Ce qui serait un succès

*(jugement — à valider avec l'utilisateur)*

Le succès de cette expérience **n'est pas** « le bot a gagné de l'argent ».
Sur un petit capital et six mois, un gain peut n'être que du bruit favorable.

Le succès est :
- Un système qui tourne des mois sans incident, dont le risque est resté dans
  ses bornes en toutes circonstances ;
- Un corpus de décisions **rejouables et attribuables** ;
- Une réponse chiffrée à la question de recherche du §1, quelle qu'elle soit ;
- Une base de connaissances enrichie de ce qu'on a réellement observé, et pas
  seulement de ce qu'on a lu.

Un résultat négatif rigoureusement établi vaut mieux qu'un gain inexpliqué.

## Points ouverts

- [ ] Arrêter les valeurs du tableau §2 avec l'utilisateur.
- [ ] Confirmer le marché cible.
- [ ] Confirmer la définition du succès (§7).
