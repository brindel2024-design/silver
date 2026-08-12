# Sources

Références consultées pour constituer cette base. Date de consultation :
**2026-08-08**, sauf mention contraire.

Convention : les affirmations chiffrées des documents 01–10 doivent être
traçables ici. Les éléments marqués *(jugement)* dans les documents sont des
raisonnements propres au projet, pas des faits sourcés.

## Gestion du risque et sizing

- [Position Sizing Strategies for Algo-Traders — Jakub Polec](https://medium.com/@jpolec_72972/position-sizing-strategies-for-algo-traders-a-comprehensive-guide-c9a8fc2443c8)
- [Risk Management Strategies for Algo Trading — LuxAlgo](https://www.luxalgo.com/blog/risk-management-strategies-for-algo-trading/)
- [Kelly Criterion: Position Sizing for Algo Traders — Papers With Backtest](https://paperswithbacktest.com/course/kelly-criterion-position-sizing)
- [Position Sizing in Algorithmic Trading — Breaking Alpha](https://breakingalpha.io/insights/position-sizing-algorithmic-trading)
- [Kelly Criterion Calculator / How much risk per trade — BacktestBase](https://www.backtestbase.com/education/how-much-risk-per-trade)

> Éléments retenus : Kelly complet → drawdowns de 50 %+ même avec un edge réel ;
> le demi-Kelly divise la volatilité par deux pour ~25 % de croissance en moins ;
> fraction usuelle 0,25–0,5 × Kelly ; l'erreur d'estimation du taux de réussite
> est plus dangereuse que l'absence de Kelly ; les approches simples (volatilité
> inverse, contribution au risque égale) surperforment souvent l'optimisation
> complexe en live.

## Backtesting, biais et validation

- [Bailey & López de Prado — *The Deflated Sharpe Ratio* (SSRN 2460551)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2460551)
- [*Statistical Overfitting and Backtest Performance* — Bailey et al. (PDF, LBL)](https://sdm.lbl.gov/oapapers/ssrn-id2507040-bailey.pdf)
- [Deflated Sharpe ratio — Wikipedia](https://en.wikipedia.org/wiki/Deflated_Sharpe_ratio)
- [Purged cross-validation — Wikipedia](https://en.wikipedia.org/wiki/Purged_cross-validation)
- [*The probability of backtest overfitting* — ResearchGate](https://www.researchgate.net/publication/318600389_The_probability_of_backtest_overfitting)
- [*Backtest overfitting in the machine learning era: a comparison of out-of-sample testing methods* — ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0950705124011110)
- [The Combinatorial Purged Cross-Validation method — Towards AI](https://towardsai.com/p/l/the-combinatorial-purged-cross-validation-method)
- [How To Avoid Bias in Backtesting — For Traders](https://fortraders.com/blog/how-to-avoid-bias-in-backtesting)

> Éléments retenus : le DSR corrige le biais de sélection, la longueur
> d'échantillon et la non-normalité ; un Sharpe de 1,5 trouvé après 500
> combinaisons peut avoir un DSR proche de 0 ; la probabilité de sélectionner
> une stratégie sur-apprise croît rapidement avec le nombre d'essais ; purge +
> embargo pour l'indépendance train/test ; le CPCV produit une distribution de
> performances hors échantillon et limite mieux le sur-apprentissage, le
> walk-forward restant le standard pour le réalisme opérationnel ; le
> walk-forward ne teste qu'un seul chemin et se sur-apprend.

## Coûts, slippage et exécution

- [The Importance of Transaction Costs in Algorithmic Trading — PineConnector](https://www.pineconnector.com/blogs/pico-blog/the-importance-of-transaction-costs-in-algorithmic-trading)
- [Evaluating Transaction Costs and Slippage in Algorithmic Trading](https://algorithmictradinginsights.wordpress.com/2025/03/08/transaction-costs-slippage/)
- [Successful Backtesting of Algorithmic Trading Strategies, Part II — QuantStart](https://www.quantstart.com/articles/Successful-Backtesting-of-Algorithmic-Trading-Strategies-Part-II/)
- [Stop edge erosion: minimizing slippage and execution risk — OANDA](https://www.oanda.com/us-en/skills-and-insights/education/trading-strategies/building-strategies/slippage-execution-risk-in-trading/)

> Éléments retenus : le paper trading idéalise en ignorant le slippage ; une
> stratégie rentable sur le papier peut ne pas atteindre l'équilibre après
> coûts et délais d'exécution ; la rentabilité durable dépend d'un edge par
> trade mesurable et d'une comptabilisation réaliste des coûts.

## Plateformes, APIs et frais (2026)

- [Crypto Trading API Comparison 2026: Rate Limits, Sandboxes, and the Fees Your Code Actually Pays — MEXC Learn](https://www.mexc.co/learn/article/crypto-trading-api-comparison-2026-rate-limits-sandboxes-and-the-fees-your-code-actually-pays/1)
- [Crypto Exchange Fees Compared (2026) — CryptoNews](https://cryptonews.net/editorial/investments/crypto-exchange-fees-compared-2026-maker-taker-token-discounts-and-how-to-get-trading-fees-back/)
- [Crypto Exchange Fees Comparison 2026 — SpotedCrypto](https://www.spotedcrypto.com/crypto-exchange-fees-comparison-2026-maker-taker/)
- [Alpaca Crypto Maker/Taker Fee FAQ](https://alpaca.markets/support/crypto-maker-taker-gmt-faq)
- [Best Crypto Exchange API for Traders and Developers 2026 — ChangeHero](https://changehero.io/blog/best-crypto-exchange-api/)

> Éléments retenus : fourchette 0–0,60 % maker / 0,04–1,20 % taker ; Binance
> 0,10 %/0,10 % au tier d'entrée ; Kraken Pro 0,25 %/0,40 % dégressif jusqu'à
> ~0,00 %/0,05 % ; MEXC API à 0 % maker / 0,05 % taker (la promo 0 % exclut
> l'API) ; testnets disponibles chez Binance (le plus complet), OKX, Bybit,
> Bitget, Kraken ; absents chez MEXC et KuCoin ; Alpaca inclut le paper trading
> en offre gratuite ; les barèmes promotionnels excluent souvent le flux API —
> vérifier le changelog, pas la page tarifs.

## Familles de stratégies et alpha decay

- [Algorithmic Trading Strategies: Trend Following, Mean Reversion and More — TradeAlgo](https://www.tradealgo.com/trading-guides/ai-trading/algorithmic-trading-strategies-trend-following-mean-reversion-and-more)
- [Alpha Decay: what does it look like? — Maven Securities](https://www.mavensecurities.com/alpha-decay-what-does-it-look-like-and-what-does-it-mean-for-systematic-traders/)
- [Alpha Decay in Trading: Why Strategies Stop Working Over Time — Trading Engineering Lab](https://www.tradingengineeringlab.com/alpha-decay-in-trading-why-strategies-stop-working-over-time/)
- [Mean Reversion Strategies: When Prices Snap Back — Quant Decoded](https://quantdecoded.com/en/mean-reversion-strategies-when-prices-snap-back)

> Éléments retenus : trend following 0,5–0,8 de Sharpe sur cycle complet avec
> 20–40 % de drawdown en marché choppy ; mean reversion 0,8–1,2 mais échecs
> catastrophiques en marché directionnel (mars 2020 : 20–40 % de drawdown) ;
> l'alpha décroît avec les encours et avec la diffusion de la stratégie ; les
> familles à preuve institutionnelle profonde sont trend following, market
> making, arbitrage statistique et factor investing.

## Agents LLM et trading autonome

- [StockBench: Can LLM Agents Trade Stocks Profitably In Real-world Markets? — OpenReview](https://openreview.net/forum?id=9tFRj7cmrS) · [arXiv 2510.02209](https://arxiv.org/abs/2510.02209) · [HuggingFace](https://huggingface.co/papers/2510.02209)
- [AI-Trader: Benchmarking Autonomous Agents in Real-Time Financial Markets — arXiv 2512.10971](https://arxiv.org/abs/2512.10971)
- [Agentic Trading: When LLM Agents Meet Financial Markets — arXiv 2605.19337](https://arxiv.org/html/2605.19337v1)
- [TrustTrade: Human-Inspired Selective Consensus Reduces Decision Uncertainty in LLM Trading Agents — arXiv 2603.22567](https://arxiv.org/pdf/2603.22567)
- [ContestTrade: A Multi-Agent Trading System Based on Internal Contest Mechanism — arXiv 2508.00554](https://arxiv.org/pdf/2508.00554)
- [Multi-Agent LLM Systems for Trading — Harbourfront Technologies](http://harbourfronttechnologies.blogspot.com/2026/06/multi-agent-llm-systems-for-trading.html)
- [LLMs in algorithmic trading — Tokalpha Labs](https://tokalpha.ai/blog/llms-in-algorithmic-trading)

> Éléments retenus : StockBench est sans contamination (données mars–juillet
> 2025, postérieures à la coupure), 20 valeurs du DJIA, métriques rendement
> cumulé / max drawdown / Sortino — *la plupart des modèles ne battent pas le
> buy-and-hold* ; de bonnes performances en QA financière statique ne se
> traduisent pas en trading efficace ; l'intelligence générale ne se convertit
> pas en capacité de trading, la plupart des agents ont une gestion du risque
> faible ; face à des conditions identiques les agents divergent fortement ;
> les cadres multi-agents sont mieux vus comme des assistants de recherche
> supervisés ; à l'inverse, certaines configurations *assistées* par LLM
> rapportent 33–61 % de rendement contre 17,5 % pour la meilleure baseline,
> avec Sharpe > 1.
>
> ⚠️ **arXiv est bloqué par le proxy réseau de cet environnement.** Les
> éléments ci-dessus proviennent des résumés de recherche et des pages
> OpenReview/HuggingFace. Les textes intégraux restent à récupérer.

## Architecture, sûreté et contrôles automatisés

- [FIA — *Best Practices for Automated Trading Risk Controls and System Safeguards* (PDF)](https://www.fia.org/sites/default/files/2024-07/FIA_WP_AUTOMATED%20TRADING%20RISK%20CONTROLS_FINAL_0.pdf)
- [IOSCO — *Mechanisms for Trading Venues to Effectively Manage Electronic Trading Risks* (PDF)](https://www.iosco.org/library/pubdocs/pdf/ioscopd483.pdf)
- [Trading System Architecture Guide — Gegobyte](https://gegobyteapps.com/resources/trading-system-architecture)
- [Kill Switch — Traders' Glossary, Positioned](https://positioned.app/traders-glossary/kill-switch)

> Éléments retenus : définition du kill-switch (liquidation immédiate +
> désactivation au franchissement d'un seuil de perte) ; Knight Capital,
> 1er août 2012, ~460 M$ de pertes en 45 minutes faute de kill-switch et de
> coupe-circuit ; contrôles pré-trade (fat finger, limites de position, crédit,
> coupe-circuits) exécutés en microsecondes ; toute divergence entre quantité
> envoyée et acquittée déclenche une alerte de réconciliation ; circuit breakers
> NYSE à 7 / 13 / 20 %.

## Cadre légal et fiscal (France)

- [Fiscalité crypto en France 2026 : régimes et déclaration — AC Legal](https://www.aclegal.fr/2026/04/01/fiscalite-cryptomonnaies-france-particulier/)
- [Fiscalité cryptomonnaies 2026 : PFU, DAC8, 150 VH bis — Hagnéré Patrimoine](https://www.hagnere-patrimoine.fr/guides-patrimoine/comment-payer-moins-impots/fiscalite-cryptomonnaies-2026)
- [Fiscalité trading France 2026 — TradeStack](https://tradestack.fr/blog/fr/fiscalite-trading-france)
- [Cryptomonnaie en France en 2026 : marché, réglementation AMF, IA — Megazap](https://www.megazap.fr/Cryptomonnaie-en-France-en-2026-Analyse-du-Marche-Reglementation-AMF-et-Role-des-Applications-de-Trading-basees-sur-l_a15983.html)

> Éléments retenus : PFU 30 % par défaut (12,8 % IR + 17,2 % PS), option barème
> progressif ; fait générateur = conversion en monnaie ayant cours légal, les
> échanges crypto↔crypto ne déclenchent pas l'imposition en gestion privée ;
> méthode proportionnelle sur la valeur globale du portefeuille (150 VH bis
> CGI) ; MiCA pleinement applicable, supervision AMF/ACPR des PSAN ; partage
> automatique des données fiscales crypto depuis le 1er janvier 2026 (DAC8) ;
> étude AMF du 2 février 2026 sur l'usage de l'IA par les acteurs financiers
> français.
>
> ⚠️ Les sources fiscales ci-dessus sont des cabinets et éditeurs privés.
> **À recouper avec les textes officiels** (BOFiP, service-public.fr,
> impots.gouv.fr) et à faire valider par un professionnel avant tout
> déploiement en capital réel.

## À récupérer (accès bloqué ou non encore consulté)

- [ ] Textes intégraux StockBench, AI-Trader, Agentic Trading (arXiv bloqué par
      le proxy — passer par OpenReview, HuggingFace ou miroirs)
- [ ] Marcos López de Prado, *Advances in Financial Machine Learning* (2018) —
      référence de fond sur purge/embargo, CPCV, meta-labeling
- [ ] BOFiP et documentation officielle sur l'article 150 VH bis
- [ ] Documentation API officielle des plateformes retenues (une fois le choix
      arrêté)
