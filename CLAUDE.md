# Instructions pour Claude — projet Silver

## Avant toute chose

Ce dépôt **est** la mémoire du projet. Le modèle n'a aucun souvenir des sessions
précédentes.

Au début de chaque session :

1. Lire `knowledge/00-index.md` (les cinq idées clés y sont résumées).
2. Lire la dernière entrée de `journal/` pour l'état d'avancement et les
   décisions déjà prises.
3. Ne pas rouvrir une décision consignée dans le journal sans raison explicite.

## Objectif du projet

Un agent qui **alloue dynamiquement** le capital entre plusieurs stratégies
connues et faiblement corrélées, en fonction du régime de marché, sous
contraintes de risque dures — et dont chaque décision est auditable.

⚠️ L'objectif n'est **pas** « une IA qui invente une stratégie rentable ». Cette
reformulation est motivée et sourcée dans `knowledge/06-agents-llm-et-trading-autonome.md`.
Ne pas la rétrograder vers la version naïve.

## Règles de travail non négociables

1. **Ordre des phases** : théorie → simulation → paper trading → capital réel.
   Ne pas écrire de stratégie avant que le moteur de backtest et la couche de
   risque existent et soient testés.
2. **La couche RISQUE d'abord.** Elle est écrite et testée avant toute stratégie.
   Elle est en aval de l'agent : l'agent propose, elle dispose. Aucun chemin de
   code ne doit permettre d'émettre un ordre sans passer par elle.
3. **Journaliser chaque configuration de stratégie testée** dans `journal/`,
   avec incrément du compteur d'essais. Ce compteur alimente le calcul du
   Deflated Sharpe Ratio ; le sous-estimer invalide la validation statistique.
4. **Jamais de secret dans le dépôt.** Clés API en variables d'environnement,
   avec permissions lecture + trading uniquement — **jamais retrait**.
5. **Le même code de stratégie tourne en backtest, en paper et en live.** Seule
   la couche EXÉCUTION change d'implémentation.
6. **Causalité stricte** : aucune feature ne doit utiliser d'information
   postérieure à l'instant de décision. Normalisations comprises.
7. **Marquer les jugements.** Toute affirmation chiffrée va dans
   `knowledge/sources.md` avec sa source. Les raisonnements propres au projet
   sont marqués *(jugement)*.

## Ce qu'il ne faut pas faire

- Présenter un résultat de backtest comme une performance attendue.
- Proposer du levier, ou de la vente à découvert en phase initiale.
- « Corriger » l'état local pour qu'il colle à l'exchange en cas de divergence :
  toute divergence déclenche un `HALT` et une analyse.
- Donner un conseil en investissement. Ce projet construit un outil ; les
  décisions de capital appartiennent à l'utilisateur.
- Toucher au holdout final avant la toute fin, et plus d'une fois.

## Langue

L'utilisateur écrit en français. Documentation, journal et messages en français.
Le code, les noms de variables et les messages de commit en anglais.

## Branche de développement

`claude/trading-bot-capabilities-eyuj42`
