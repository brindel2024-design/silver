# 2026-08-08 — Constitution du socle de connaissances

## Contexte

Demande initiale : « accumuler des connaissances sur le trading sur quelques
jours, se constituer une base de données solide », en vue d'un bot capable de
trader seul, avec le moins de risque possible, sur un petit budget, et dont on
puisse comprendre après coup comment il s'y est pris.

## Contrainte technique identifiée

Une session Claude n'a **pas de mémoire persistante** entre conversations, et le
conteneur d'exécution est éphémère. « Prendre quelques jours pour apprendre »
n'est pas réalisable au sens littéral : rien de ce qui n'est pas écrit ne
survit à la fin de la session.

**Décision** : l'accumulation se fait par écrit dans ce dépôt. `knowledge/` est
la mémoire longue, `journal/` la mémoire des décisions. Toute nouvelle session
démarre par la lecture de `knowledge/00-index.md`.

## Travail effectué

- Recherche web sur 7 axes : gestion du risque et sizing, biais de backtesting
  et validation, agents LLM en trading (benchmarks 2025-2026), coûts et
  slippage en retail, familles de stratégies et alpha decay, architecture et
  garde-fous, cadre légal et fiscal français.
- Rédaction de 10 documents (`knowledge/01` à `10`) + index + sources.
- Toutes les affirmations chiffrées sont tracées dans `knowledge/sources.md` ;
  les raisonnements propres au projet sont marqués *(jugement)*.

## Décisions structurantes prises

1. **Ordre imposé** : théorie → backtest → paper trading → capital réel. Aucune
   ligne de code de stratégie avant que le moteur de simulation et la couche de
   risque n'existent.
2. **La couche RISQUE est en aval de l'agent, pas dans l'agent.** Un agent LLM
   ne se sécurise pas par consigne en langage naturel. Il propose ; du code
   déterministe dispose.
3. **Reformulation de l'objectif.** « L'agent invente sa stratégie » n'est pas
   soutenable au vu de la recherche (doc 06). Version retenue : l'agent
   **alloue dynamiquement** entre stratégies connues faiblement corrélées, en
   fonction du régime, sous contraintes dures. L'autonomie porte sur
   l'allocation et l'adaptation, pas sur l'invention d'alpha.
4. **Baselines obligatoires** : pondération égale, inverse-volatilité,
   buy-and-hold, 100 % cash. Un agent qui ne bat aucune de ces quatre baselines
   n'a pas de raison d'exister.
5. **Auditabilité par construction** : schéma de log de décision défini dès
   maintenant (doc 06 §4), avec `data_hash` pour la rejouabilité et
   `risk_checks` pour distinguer intention et exécution autorisée.
6. **Fréquence basse** (≤ 5 trades/semaine). Conséquence directe du calcul de
   coûts (doc 05) : la fréquence, pas le signal, est le premier facteur de
   rentabilité — et la basse fréquence réduit aussi le risque opérationnel.
7. **Hypothèse de marché** : crypto spot, sans levier, sans vente à découvert
   en phase initiale. **À confirmer.**

## Ce qui a été découvert et qui change la donne

- Un Sharpe de 1,5 obtenu après 500 combinaisons de paramètres peut avoir un
  Deflated Sharpe proche de **0**. Conséquence : tenir un **compteur honnête des
  essais**, essais humains inclus. Ce journal en fait partie.
- Sur StockBench (benchmark sans contamination), **la plupart des LLM ne battent
  pas un buy-and-hold**. Sur AI-Trader, la gestion du risque des agents est
  décrite comme faible et les décisions divergent fortement d'un modèle à
  l'autre face aux mêmes données.
- Les échanges crypto↔crypto ne déclenchent pas l'imposition en France (gestion
  privée) : le fait générateur est la conversion en euros. Cela influence la
  conception du bot (quand réaliser) et impose de suivre la **valeur globale du
  portefeuille** à chaque cession — non reconstituable a posteriori.
- Passer de taker à maker peut représenter plus de gain que l'edge lui-même sur
  certaines plateformes.

## Limites de ce travail

- **arXiv est bloqué** par le proxy réseau de cet environnement : les papiers
  clés sur les agents LLM n'ont été lus qu'à travers résumés et pages
  OpenReview/HuggingFace. Textes intégraux à récupérer.
- Les sources fiscales sont des cabinets privés, à recouper avec le BOFiP.
- Aucune donnée de marché n'a encore été collectée ni analysée. Tout ce qui
  précède est de la littérature, pas de la mesure.

## Prochaines étapes

1. **Décisions à prendre avec l'utilisateur** : marché cible, capital
   d'expérience, `DRAWDOWN_ARRET`, `PERTE_JOUR_MAX`, définition du succès
   (doc 10 §2 et §7).
2. **Première tâche à valeur durable** : démarrer un collecteur de données
   (OHLCV 1 min + funding) sur 5–10 paires. L'historique tick ne se rattrape
   pas ; chaque jour sans collecte est perdu.
3. Spécifier formellement la couche RISQUE avant tout autre code.
4. Récupérer les textes intégraux des papiers (contourner le blocage arXiv).

## Compteur d'essais de stratégie

**0** configuration de stratégie testée à ce jour. À incrémenter
scrupuleusement — cette valeur entre dans le calcul du Deflated Sharpe Ratio.
