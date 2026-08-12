# 08 — Données et infrastructure

*Dernière révision : 2026-08-08*

> « Garbage in, garbage out » est un cliché, mais en trading systématique c'est
> la première cause de résultats faussement excellents.

## 1. Types de données

| Type | Granularité | Poids | Usage |
|---|---|---|---|
| **OHLCV** | 1 min → 1 jour | léger | Base de tout backtest |
| **Trades (tick)** | chaque transaction | lourd | Slippage réaliste, microstructure |
| **Carnet L2** | snapshots / deltas | très lourd | Market making, mesure de liquidité |
| **Funding rates** | 8 h | léger | Indispensable pour perp / carry |
| **Open interest** | ~5 min | léger | Signal de positionnement |
| **Fondamentaux** | trimestriel | léger | Actions — attention aux dates de publication |
| **Actualités / texte** | continu | moyen | Entrée pour agent LLM ; forte contamination possible |
| **On-chain** | par bloc | moyen | Spécifique crypto, signal lent |

*(jugement)* Pour démarrer : **OHLCV 1 h et 1 j + funding rates**, sur un petit
nombre de paires très liquides. Les données tick ne deviennent nécessaires que
pour calibrer le modèle de slippage.

## 2. Qualité des données — checklist

Avant d'utiliser un jeu de données, vérifier systématiquement :

- [ ] **Trous** : bougies manquantes (arrêts d'exchange, maintenance)
- [ ] **Doublons** : mêmes timestamps répétés
- [ ] **Fuseau horaire** : tout en UTC, sans exception
- [ ] **Alignement des bougies** : ouverture vs fermeture de la période (une
      bougie « 14:00 » couvre-t-elle 14:00→15:00 ou 13:00→14:00 ?)
- [ ] **Valeurs aberrantes** : mèches à zéro, prix négatifs, sauts de 1000 %
- [ ] **Splits / renommages** (actions), **rebrandings de tickers** (crypto)
- [ ] **Univers point-in-time** : les actifs délistés sont-ils inclus ?
      (biais de survie — voir doc 04)
- [ ] **Cohérence inter-sources** : comparer deux fournisseurs sur la même
      période ; les écarts révèlent les problèmes
- [ ] **Volume crédible** : le wash trading est répandu sur certaines
      plateformes et gonfle artificiellement la liquidité apparente

**Règle** : ne jamais « nettoyer » silencieusement. Toute correction doit être
journalisée et reproductible, sinon le backtest n'est plus rejouable.

## 3. Sources

### Crypto
- **APIs d'exchange** (Binance, Kraken, OKX, Bybit) — gratuit, historique OHLCV
  souvent profond, la source la plus directe. Limite : chaque exchange n'a que
  ses propres données.
- **ccxt** — bibliothèque d'abstraction unifiant ~100 exchanges. Le choix par
  défaut.
- **CoinGecko / CryptoCompare** — agrégateurs, pratiques mais avec des
  approximations sur les prix agrégés.
- **Données tick historiques** : généralement payantes ou à collecter soi-même
  en continu.

### Actions / ETF
- **Alpaca** — API moderne, paper trading gratuit inclus, données US.
- **Yahoo Finance** (`yfinance`) — gratuit, pratique, **biais de survie et
  qualité irrégulière** : acceptable pour prototyper, pas pour valider.
- **Polygon, EOD Historical Data, Tiingo** — payants, qualité correcte.

### Testnets et environnements de démonstration

| Plateforme | Sandbox |
|---|---|
| Binance | Testnet spot complet : soldes virtuels auto-approvisionnés, resets périodiques, rate limits proches de la production |
| OKX, Bybit, Bitget, Kraken | Environnements de démo / test disponibles |
| Alpaca | Paper trading inclus dans l'offre gratuite |
| MEXC, KuCoin | Pas d'environnement de test |

**Attention** : un testnet ne reproduit pas la liquidité réelle. Il valide
l'**intégration technique** (ordres, états, erreurs, reconnexions), pas la
performance. Pour évaluer une stratégie, il faut du paper trading **sur données
de marché réelles** avec un simulateur d'exécution local — pas les fills
irréalistes d'un carnet de testnet.

## 4. Stockage

*(jugement — proposition)*

```
data/
  raw/        # tel que reçu, jamais modifié, horodaté
  curated/    # nettoyé, validé, versionné (Parquet)
  features/   # dérivés, régénérables à partir de curated
```

- **Format** : Parquet partitionné par actif et par mois. Compact, lecture
  colonne, lisible par pandas / polars / DuckDB.
- **Requêtage** : DuckDB — SQL sur les Parquet, sans serveur à administrer.
- **Immutabilité de `raw/`** : c'est ce qui permet de rejouer n'importe quel
  résultat passé, et donc de savoir si une différence vient du code ou des
  données.
- **Hash de dataset** : chaque run de backtest enregistre le hash des données
  utilisées (cf. `data_hash` du doc 06).

## 5. Collecte en continu

Pour disposer plus tard de données propres, il faut commencer à collecter
**maintenant** — l'historique tick ne se rattrape pas.

Composants d'un collecteur robuste :
- WebSocket avec reconnexion automatique et backoff exponentiel
- Détection de trous + rattrapage via REST au redémarrage
- Écriture en append, par lots, avec `fsync` périodique
- Heartbeat et alerte en cas d'arrêt silencieux
- Horodatage **local de réception** *et* **timestamp exchange** (leur écart est
  une mesure de latence utile)

## 6. Infrastructure d'exécution

| Élément | Recommandation | Justification |
|---|---|---|
| Hébergement | VPS modeste (2 vCPU / 4 Go) proche géographiquement du datacenter de l'exchange | La latence n'est pas critique à basse fréquence, la disponibilité si |
| Conteneurisation | Docker + compose | Reproductibilité, redémarrage propre |
| Supervision | systemd ou `restart: unless-stopped` | Mais **redémarrer en état `HALT`** (doc 07) |
| Sauvegardes | Base de données et logs sauvegardés hors machine | Un VPS peut disparaître |
| Horloge | NTP synchronisé | Les signatures d'API échouent en cas de dérive |
| Secrets | Variables d'environnement / gestionnaire dédié, jamais dans le dépôt | Évident, et pourtant première cause de fuite |

## Points ouverts

- [ ] Démarrer un collecteur OHLCV 1 min + funding sur 5 à 10 paires, dès que
      le marché cible est arrêté. C'est la première tâche à valeur durable.
- [ ] Comparer l'historique OHLCV de deux sources sur une même période pour
      quantifier les écarts.
