# 03 — Gestion du risque

*Dernière révision : 2026-08-08*

> C'est le document le plus important pour l'objectif « le moins de risque
> possible ». La gestion du risque n'est pas un module ajouté après la
> stratégie : c'est **la contrainte dans laquelle la stratégie doit vivre**.

## 0. Reformuler l'objectif correctement

« Le moins de risque possible » n'est pas un objectif optimisable tel quel :
le minimum absolu, c'est de ne pas trader (risque nul, rendement nul). La
formulation exploitable est :

> **Maximiser le rendement par unité de risque, sous une contrainte dure de
> perte maximale acceptable, fixée à l'avance et jamais renégociée en cours de
> route.**

Concrètement, il faut décider **avant** de commencer :
- `PERTE_MAX_ACCEPTABLE` : la somme qu'on accepte de perdre intégralement (en €).
- `DRAWDOWN_ARRET` : le drawdown à partir duquel on arrête tout et on analyse
  (ex. 15 %).
- `HORIZON_EVALUATION` : la durée minimale avant de juger (ex. 6 mois).

Le premier chiffre doit être posé comme un budget de recherche, pas comme un
investissement. *(jugement)*

## 1. Sizing : combien engager par trade

### 1.1 Risque fixe par trade (le défaut recommandé)

La méthode la plus robuste et la plus simple :

```
taille_position = (capital × risque_par_trade) / distance_au_stop
```

Exemple : capital 1 000 €, risque 1 % (= 10 €), stop à 2 % du prix d'entrée
→ taille = 10 / 0,02 = **500 €** de notionnel.

Valeurs usuelles : **0,5 % à 2 %** du capital risqué par trade. Au-delà de 2 %,
une série de 10 pertes consécutives (parfaitement banale) coûte 20 % du capital.

**Propriété clé** : le risque est constant en euros quelle que soit la
volatilité de l'actif, parce que le stop s'élargit quand la volatilité monte.

### 1.2 Sizing par volatilité (volatility targeting)

```
taille = capital × (volatilité_cible / volatilité_réalisée_actif)
```

On vise une volatilité de portefeuille constante (ex. 10 % annualisé). Quand le
marché s'agite, on réduit automatiquement l'exposition. C'est le mécanisme de
réduction de risque le plus efficace et le moins discrétionnaire qui existe
— la volatilité est *persistante* (elle se prédit bien à court terme, contrairement
au rendement).

**À retenir** : la recherche montre que les approches simples (volatilité
inverse, contribution au risque égale) surperforment souvent l'optimisation
complexe en live, parce que l'optimisation sur-apprend le passé.

### 1.3 Critère de Kelly

```
f* = (p × b − q) / b
```
avec `p` probabilité de gain, `q = 1 − p`, `b` ratio gain/perte.

Kelly donne la fraction du capital qui **maximise la croissance logarithmique
à long terme**. Trois choses à savoir, dans l'ordre d'importance :

1. **Kelly complet est inutilisable.** Il produit des drawdowns de 50 %+ même
   avec un edge authentique.
2. **Kelly fractionnaire (× 0,25 à 0,5) est le standard.** Le demi-Kelly divise
   la volatilité par deux en ne perdant que ~25 % de la croissance espérée —
   un arbitrage exceptionnellement favorable.
3. **Kelly est très sensible à l'erreur d'estimation de `p`.** Surestimer son
   taux de réussite est bien plus dangereux qu'ignorer Kelly complètement. Or
   `p` vient du backtest, et le backtest est optimiste (document 04).

*(jugement)* Pour ce projet : utiliser le risque fixe + volatility targeting
comme socle, et ne considérer Kelly que comme un **plafond** (« ne jamais
dépasser 0,25 × Kelly »), jamais comme une cible.

## 2. Contrôle du drawdown

Le drawdown est la seule métrique de risque qui compte vraiment, parce que
c'est celle qui provoque l'abandon.

### Mathématique de la ruine

| Perte subie | Gain nécessaire pour revenir à zéro |
|---|---|
| 10 % | 11 % |
| 20 % | 25 % |
| 33 % | 50 % |
| 50 % | **100 %** |
| 75 % | **300 %** |

L'asymétrie est brutale et c'est l'argument central en faveur de tailles de
position petites. Protéger le capital n'est pas de la timidité, c'est de
l'arithmétique.

### Mécanismes à implémenter

- **Réduction progressive** : diviser la taille des positions par 2 quand le
  drawdown dépasse 5 %, par 4 au-delà de 10 %. Sortir du trou est plus lent,
  mais on ne creuse pas.
- **Limite de perte journalière** : arrêt total du trading pour la journée si
  la perte dépasse X %. Empêche une boucle de bug ou un régime anormal de vider
  le compte en quelques heures.
- **Kill-switch global** : voir `07-architecture-systeme-et-securite.md`.

## 3. Risque de portefeuille

### Corrélations

Le piège fondamental : **les corrélations tendent vers 1 pendant les crises.**
Un portefeuille « diversifié » sur 8 altcoins n'est pas diversifié — c'est une
position unique sur BTC avec un levier implicite. La corrélation moyenne entre
grandes cryptos est régulièrement > 0,8, et > 0,95 en phase de stress.

À mesurer avant de croire à une diversification :
- Corrélation glissante 30/90 jours entre toutes les positions.
- **Exposition nette au facteur dominant** (BTC en crypto, l'indice en actions).
- Corrélation *conditionnelle aux pires jours* — la seule qui compte.

### VaR et Expected Shortfall

- **VaR 95 % / 1 jour** : la perte qui ne sera pas dépassée 95 % du temps.
  Utile mais trompeur : ne dit rien sur les 5 % restants, et suppose souvent
  une normalité fausse.
- **Expected Shortfall (CVaR)** : la perte *moyenne* dans les 5 % pires cas.
  Plus honnête, à préférer.
- **Stress tests historiques** : rejouer le portefeuille sur mars 2020,
  mai 2021, novembre 2022 (FTX), et tout autre choc disponible. Plus informatif
  que n'importe quel modèle paramétrique. *(jugement)*

## 4. Risques non-marché (souvent sous-estimés, parfois fatals)

| Risque | Description | Mitigation |
|---|---|---|
| **Contrepartie** | L'exchange fait faillite (FTX, Mt. Gox) | Ne laisser sur l'exchange que le capital de trading. Plateforme régulée MiCA/PSAN. |
| **Opérationnel / bug** | Boucle d'ordres, mauvais signe, division par zéro | Limites dures côté serveur *et* côté client, kill-switch, tests |
| **API / connectivité** | Coupure pendant une position ouverte | Stops déposés côté exchange, pas seulement en mémoire |
| **Liquidité** | Impossible de sortir au prix affiché | Ne trader que des paires à volume élevé |
| **Clés / sécurité** | Vol des clés API | Clés en lecture+trading uniquement, **jamais retrait**, IP whitelistée, secrets hors du dépôt |
| **Modèle** | La stratégie ne marche plus | Critère de retrait automatique (doc 02, §7) |

**La règle la plus importante de ce tableau** : la clé API ne doit **jamais**
avoir la permission de retrait. C'est gratuit, et ça élimine la classe entière
des scénarios « on m'a tout vidé ».

## 5. Checklist de conception (à valider avant toute exécution réelle)

- [ ] `PERTE_MAX_ACCEPTABLE` écrite noir sur blanc, capital cantonné
- [ ] Risque par trade ≤ 1 % du capital
- [ ] Stop-loss systématique, déposé côté exchange
- [ ] Volatility targeting actif
- [ ] Limite de perte journalière + arrêt automatique
- [ ] Kill-switch testé (et testé *pendant* une position ouverte)
- [ ] Corrélation maximale entre positions simultanées bornée
- [ ] Exposition brute totale plafonnée
- [ ] Clés API sans droit de retrait, IP whitelistée
- [ ] Critère de désactivation de stratégie défini quantitativement
- [ ] Le tout validé en paper trading pendant ≥ 3 mois

## Points ouverts

- [ ] Fixer les valeurs numériques du projet avec l'utilisateur (capital,
      drawdown d'arrêt, horizon).
- [ ] Écrire le module `risk/` avant le module `strategy/` — l'ordre compte.
