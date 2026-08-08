# 05 — Coûts, exécution et microstructure

*Dernière révision : 2026-08-08*

> Les coûts déterminent la faisabilité **avant** la stratégie. C'est le premier
> calcul à faire, pas le dernier.

## 1. Décomposition du coût réel d'un aller-retour

| Composante | Description | Ordre de grandeur (crypto spot retail) |
|---|---|---|
| **Frais taker** | Commission pour consommer de la liquidité | 0,04 % – 0,40 % / côté |
| **Frais maker** | Commission pour fournir de la liquidité (parfois négative) | −0,01 % – 0,25 % / côté |
| **Demi-spread** | Écart entre mid et prix d'exécution | 0,005 % (BTC) – 0,5 % (illiquide) |
| **Slippage** | Écart entre prix attendu et prix obtenu | 0,01 % – 0,5 %, explose en volatilité |
| **Impact de marché** | Le fait de bouger le prix soi-même | ≈ 0 à petit capital |
| **Funding** (perp) | Paiement récurrent long↔short toutes les 8 h | ±0,01 % / 8 h, jusqu'à ±0,3 % en stress |
| **Retrait / transfert** | Frais réseau, blocage de capital | fixe, tue les petits montants |

### Le calcul qui élimine 90 % des idées

```
coût_aller_retour ≈ 2 × (frais + demi_spread + slippage)
seuil_de_rentabilité_annuel ≈ nb_trades_par_an × coût_aller_retour
```

Trois scénarios sur un exchange à 0,10 % / côté, spread 0,02 %, slippage 0,03 % :

| Fréquence | Coût A/R | Coût annuel brut à couvrir |
|---|---|---|
| 10 trades/an (swing lent) | ~0,30 % | **3 %** |
| 250 trades/an (1/jour) | ~0,30 % | **75 %** |
| 2 000 trades/an (intraday) | ~0,30 % | **600 %** |
| 20 000 trades/an (HF) | ~0,30 % | **6 000 %** |

**Lecture** : la fréquence n'est pas un paramètre de confort, c'est le facteur
dominant de la rentabilité. Un edge de 0,05 % par trade est excellent pour un
market maker à rabais maker négatif, et totalement mort pour un retail à 0,10 %
taker.

**Conséquence directe pour ce projet** *(jugement)* : viser une fréquence
**basse** (quelques trades par semaine au maximum). C'est aussi ce qui minimise
le risque : moins d'occasions de se tromper, moins de dépendance à la latence,
moins de sensibilité aux bugs d'exécution.

## 2. Maker vs taker : le levier le plus rentable

Passer de taker à maker sur les deux jambes économise typiquement 0,1 à 0,7 %
par aller-retour selon la plateforme. Sur 200 trades par an, c'est 20 à 140 %
de performance — souvent plus que l'edge lui-même.

Comment y arriver :
- Ordres `post-only` systématiques (rejetés s'ils croiseraient le carnet).
- Accepter la **non-exécution** comme un résultat normal : la stratégie doit
  être conçue pour tolérer de rater des trades.
- Ne jamais « courir après » un prix qui s'échappe (c'est là que se trouvent
  les pires trades).

Le compromis : un ordre non exécuté est un coût d'opportunité invisible. Il
doit être modélisé dans le backtest, sinon on reproduit le biais de remplissage
(doc 04, §2.5).

## 3. Barèmes 2026 — ordres de grandeur

*Ces chiffres bougent ; les vérifier avant tout déploiement, dans le changelog
API et les annonces de frais, pas seulement sur la page tarifs publique — les
promotions excluent fréquemment le flux API.*

| Plateforme | Maker / Taker spot (entrée de barème) | Testnet / sandbox |
|---|---|---|
| Binance | 0,10 % / 0,10 % | **Oui** — testnet spot complet, soldes virtuels auto-approvisionnés, resets périodiques, rate limits proches de la prod |
| Kraken Pro | 0,25 % / 0,40 %, dégressif jusqu'à ~0,00 % / 0,05 % | Oui |
| OKX | dégressif | Oui, environnement démo complet |
| Bybit | dégressif | Oui, démo complète |
| Bitget | dégressif | Oui |
| MEXC | 0 % maker / 0,05 % taker pour l'API (la promo 0 % exclut l'API) | Non |
| KuCoin | dégressif | Non |
| Alpaca (actions/crypto US) | actions : 0 commission ; crypto : maker/taker | **Oui**, paper trading inclus dans l'offre gratuite |

**Fourchette générale du marché** : 0 % à 0,60 % maker, 0,04 % à 1,20 % taker,
selon plateforme, spot vs futures, et volume sur 30 jours.

*(jugement)* Pour ce projet : **Binance testnet** pour la phase de simulation
(le plus complet), et le choix de la plateforme réelle sera arbitré plus tard
selon le barème, la conformité MiCA/PSAN (voir doc 09) et la qualité de l'API.

## 4. Slippage : le coût qu'on ne voit pas venir

Le slippage est l'écart entre le prix décidé et le prix obtenu. Ses propriétés
importantes :

1. **Il est corrélé à la volatilité.** Il est donc maximal exactement quand la
   stratégie veut agir. Un slippage « moyen » dans un backtest sous-estime
   systématiquement le coût réel.
2. **Il est asymétrique.** On subit le mauvais côté plus souvent que le bon
   (sélection adverse).
3. **Il explose sur les stops.** Un stop-market déclenché dans une mèche
   s'exécute très loin du seuil.

Modélisation prudente recommandée pour le backtest *(jugement)* :

```
slippage = demi_spread + k × volatilité_court_terme
```
avec `k` calibré empiriquement, et par défaut une valeur volontairement
pessimiste. Puis **doubler l'ensemble des coûts** comme test de robustesse.

## 5. Latence

À basse fréquence, la latence n'est pas un facteur de compétition — mais elle
reste un facteur de **risque** :
- Un ordre envoyé pendant une déconnexion peut être exécuté sans qu'on le sache.
- Un état local désynchronisé de l'état exchange conduit à des positions
  fantômes ou doublées.

D'où la règle : **l'exchange est la source de vérité**, jamais la mémoire du bot.
Voir `07-architecture-systeme-et-securite.md`.

## 6. Le problème spécifique du petit capital

| Aspect | Effet du petit capital |
|---|---|
| Impact de marché | **Avantage** — négligeable, on peut exploiter des niches à faible capacité |
| Frais en pourcentage | Neutre en crypto (proportionnels), **rédhibitoire** en actions EU (frais fixes par ordre) |
| Tickets minimaux | Contrainte : granularité de position grossière, sizing imprécis |
| Diversification | Difficile : peu de positions simultanées possibles |
| Frais de retrait | **Handicap** — un retrait à 5 € sur 500 € de capital, c'est 1 % |
| Erreur de mesure | **Handicap majeur** — peu de trades ⇒ résultats statistiquement non significatifs |

Ce dernier point est décisif pour l'expérience envisagée : sur un petit capital
et quelques mois, **le bruit dominera le signal**. Un gain de 10 % ne prouvera
rien. C'est pourquoi le protocole (doc 10) prévoit de juger sur des métriques de
processus, et pas seulement sur le P&L.

## Points ouverts

- [ ] Mesurer empiriquement le spread et le slippage réels sur les paires
      candidates (script de collecte à écrire).
- [ ] Vérifier les barèmes exacts applicables au flux API des plateformes
      retenues, au moment du déploiement.
