# Index de la base de connaissances

Ordre de lecture recommandé. Les documents 04 et 06 sont les plus importants :
ce sont eux qui déterminent si le projet a une chance d'aboutir ou s'il va
produire une illusion de performance.

| # | Document | Contenu |
|---|---|---|
| 01 | [Fondamentaux des marchés](01-fondamentaux-marches.md) | Classes d'actifs, carnet d'ordres, types d'ordres, régimes |
| 02 | [Familles de stratégies](02-familles-de-strategies.md) | Trend, mean reversion, carry, arbitrage, market making — et leur décote |
| 03 | [Gestion du risque](03-gestion-du-risque.md) | Sizing, Kelly fractionnaire, drawdown, VaR, corrélations |
| 04 | [Backtesting et validation](04-backtesting-et-validation.md) | Biais, overfitting, walk-forward, CPCV, Deflated Sharpe |
| 05 | [Coûts et microstructure](05-couts-et-microstructure.md) | Frais, spread, slippage, seuil de rentabilité réel |
| 06 | [Agents LLM et trading autonome](06-agents-llm-et-trading-autonome.md) | Ce que dit la recherche 2025-2026, honnêtement |
| 07 | [Architecture et sûreté](07-architecture-systeme-et-securite.md) | Kill-switch, limites, réconciliation, modes dégradés |
| 08 | [Données et infrastructure](08-donnees-et-infrastructure.md) | Sources, qualité, APIs, testnets, stockage |
| 09 | [Cadre légal et fiscal (France)](09-cadre-legal-et-fiscal-france.md) | MiCA, AMF, PFU 30 %, obligations déclaratives |
| 10 | [Protocole d'expérience](10-protocole-experience.md) | Le plan concret, les critères de succès et d'arrêt |
| — | [Sources](sources.md) | Références consultées, avec dates |

## Les cinq idées à retenir si on ne lit rien d'autre

1. **Le backtest ment presque toujours vers le haut.** Sélection sur N essais,
   biais de survie, look-ahead, coûts sous-estimés. Un Sharpe de 1,5 trouvé
   après 500 combinaisons de paramètres a un Sharpe « dégonflé » proche de 0.

2. **Les coûts déterminent la faisabilité avant la stratégie.** À 0,10 % de
   frais par côté, un aller-retour coûte 0,20 %. Une stratégie à 1 000 trades/an
   doit générer 200 % brut pour être à l'équilibre. C'est ce chiffre, pas le
   signal, qui élimine 90 % des idées.

3. **« Le moins de risque possible » et « génère des gains tout seul » sont en
   tension.** Le risque minimal absolu, c'est ne pas trader. L'objectif
   exploitable est : maximiser le rendement *par unité de risque*, sous une
   contrainte dure de perte maximale acceptable, fixée à l'avance.

4. **Un agent LLM ne découvre pas un edge par lui-même.** Les benchmarks 2025-2026
   montrent que la plupart des agents ne battent pas un simple buy-and-hold, et
   que deux modèles face aux mêmes données prennent des décisions divergentes.
   L'autonomie doit porter sur l'*allocation* et l'*adaptation*, pas sur
   l'invention d'alpha.

5. **L'auditabilité doit être conçue dès le départ.** L'objectif « voir comment
   il s'y est pris » impose de journaliser l'état du monde, la décision, et la
   justification, à chaque pas — sinon on aura une courbe de P&L et aucune
   explication.

## Convention de mise à jour

Chaque document porte en tête une date de dernière révision. Toute affirmation
chiffrée doit être traçable vers `sources.md`. Les opinions non sourcées sont
signalées par *(jugement)*.
