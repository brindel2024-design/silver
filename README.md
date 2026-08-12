# Silver — Base de connaissances pour un agent de trading autonome

Ce dépôt est la **mémoire persistante** du projet : un agent de trading capable
de prendre ses propres décisions, sur un petit capital, avec le risque le plus
faible possible — et dont on puisse **auditer** après coup comment il s'y est pris.

## Pourquoi un dépôt et pas « quelques jours de lecture »

Une session Claude n'a pas de mémoire entre deux conversations. Le conteneur
d'exécution est éphémère : il est détruit à la fin de la session. **Ce qui
persiste, c'est ce qui est commité ici.** L'accumulation de connaissances se
fait donc par écrit, dans `knowledge/`, en versionné, et non « dans la tête »
du modèle.

Corollaire pratique : au début de chaque nouvelle session, lire `knowledge/00-index.md`
puis le `journal/` — c'est ce qui reconstitue le contexte.

## Structure

| Dossier | Rôle |
|---|---|
| `knowledge/` | Le socle théorique et pratique, stable, révisé |
| `journal/` | Notes datées d'avancement, décisions, résultats d'expériences |
| `experiments/` | Protocoles et résultats chiffrés (à venir) |
| `src/` | Le code du bot (à venir — rien avant la phase 2) |

## État actuel

**Phase 1 — Constitution du socle de connaissances.** En cours.

Aucune ligne de code de trading n'est écrite, et c'est volontaire :
l'ordre `théorie → backtest → paper trading → capital réel` n'est pas une
préférence de style, c'est ce qui sépare une expérience exploitable d'une
perte sèche.

## Feuille de route

1. **Socle de connaissances** (ici) — familles de stratégies, gestion du risque,
   méthodologie de validation, coûts réels, garde-fous système, cadre légal.
2. **Infrastructure de simulation** — données historiques propres, moteur de
   backtest avec coûts réalistes, validation walk-forward / CPCV.
3. **Agent décisionnel** — la couche qui choisit, sous contraintes de risque
   dures et non négociables, avec journalisation intégrale du raisonnement.
4. **Paper trading** — plusieurs mois, en conditions réelles, sans argent.
5. **Capital réel minimal** — seulement si la phase 4 valide, et avec kill-switch.

## Avertissement

Ce dépôt est un travail d'ingénierie et de recherche personnelle. Il ne
constitue pas un conseil en investissement. Aucune stratégie décrite ici n'est
garantie rentable ; la lecture de `knowledge/06-agents-llm-et-trading-autonome.md`
et `knowledge/04-backtesting-et-validation.md` est un préalable avant d'engager
le moindre euro.
