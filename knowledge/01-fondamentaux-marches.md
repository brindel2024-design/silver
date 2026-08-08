# 01 — Fondamentaux des marchés

*Dernière révision : 2026-08-08*

## 1. Choisir le terrain avant la stratégie

Le choix du marché contraint tout le reste : horaires, coûts, levier disponible,
qualité des données, fiscalité, et surtout la nature du bruit.

| Marché | Horaires | Ticket minimal | Frais typiques retail | Levier | Remarques pour un bot |
|---|---|---|---|---|---|
| Crypto spot | 24/7 | ~1–10 € | 0,10–0,40 % / côté | 1x (spot) | Le plus simple à automatiser. APIs ouvertes, testnets, pas de contraintes d'horaires. Bruit très élevé. |
| Crypto perp/futures | 24/7 | ~5 € | 0,02–0,06 % / côté + funding | jusqu'à 50–100x | Frais plus bas mais le levier tue les petits comptes. Le *funding rate* est un coût récurrent à modéliser. |
| Actions US | 15h30–22h (Paris) | 1 action | 0 à 1 €/ordre | marge | Règle PDT aux US : < 25 000 $ limite à 3 day-trades / 5 jours ouvrés sur compte marge. Contrainte structurante. |
| Actions EU | 9h–17h30 | 1 action | 1–5 €/ordre | marge | Frais fixes par ordre → tue le petit ticket. |
| Forex | 24/5 | micro-lot | spread 0,1–1 pip | 30x (ESMA retail) | Levier plafonné en Europe. Marché très efficient sur les majeures. |
| ETF / fonds | horaires bourse | 1 part | 0–5 €/ordre | non | Peu adapté à un bot actif, très adapté à une allocation systématique lente. |

**Implication pour ce projet** *(jugement)* : pour une expérience à petit
capital, le **crypto spot** est le point de départ le plus rationnel — 24/7
(donc beaucoup plus de points de données par mois calendaire), tickets
minuscules, testnets gratuits, API homogènes via `ccxt`. Son défaut : c'est
aussi le marché le plus bruité et le plus sujet aux régimes brutaux.

## 2. Le carnet d'ordres

Le carnet (*order book*) est la liste des intentions d'achat (*bids*) et de
vente (*asks*) à chaque niveau de prix.

```
        ASKS (vendeurs)
  30 150,50   ×  1,2 BTC     ← meilleure offre
  30 150,20   ×  0,8 BTC
  30 150,10   ×  2,4 BTC
--------------------------  spread = 0,20
  30 149,90   ×  1,1 BTC     ← meilleure demande
  30 149,70   ×  3,0 BTC
        BIDS (acheteurs)
```

Notions clés :

- **Spread** : écart meilleur bid / meilleur ask. C'est le coût immédiat d'un
  aller-retour instantané. Sur BTC/USDT il est de l'ordre de 0,01 % ; sur une
  altcoin illiquide il peut atteindre 1 %.
- **Profondeur** : volume disponible à chaque niveau. Un ordre plus gros que la
  profondeur du premier niveau « mange » les niveaux suivants → **impact de
  marché**. À petit capital, ce problème n'existe quasiment pas — c'est le seul
  avantage structurel du petit compte.
- **Mid-price** : `(bid + ask) / 2`. C'est le prix de référence pour évaluer
  un slippage, pas le « dernier prix échangé ».

## 3. Types d'ordres

| Type | Comportement | Rôle | Frais |
|---|---|---|---|
| **Market** | Exécution immédiate au meilleur prix disponible | Garantit l'exécution, pas le prix | *taker* (le plus cher) |
| **Limit** | S'exécute au prix indiqué ou mieux, sinon reste au carnet | Garantit le prix, pas l'exécution | *maker* si passif |
| **Stop / Stop-market** | Devient un market quand le prix franchit un seuil | Coupe une perte | taker + slippage, parfois violent |
| **Stop-limit** | Devient un limit au franchissement | Contrôle le prix… au risque de ne pas passer | maker |
| **Post-only** | Rejeté s'il s'exécuterait immédiatement | Force le statut maker | maker garanti |
| **IOC / FOK** | Immediate-Or-Cancel / Fill-Or-Kill | Contrôle du remplissage partiel | taker |
| **OCO** | One-Cancels-the-Other (TP + SL liés) | Sortie automatique | selon la jambe |

**Point critique pour un bot à faible risque** : la différence maker/taker n'est
pas cosmétique. Sur Binance à 0,10 %/0,10 %, elle est nulle ; sur Kraken Pro
(0,25 % maker / 0,40 % taker) ou sur des barèmes à 0 % maker, elle peut faire
basculer une stratégie de perdante à gagnante. Une stratégie qui *peut* attendre
doit poser des ordres `post-only`.

**Piège des stops** : un stop-market déclenché pendant un mouvement violent
s'exécute bien en dessous du seuil. En crypto, des mèches de plusieurs pourcents
en quelques secondes sont normales. Le stop est une protection contre la ruine,
pas un outil de précision.

## 4. Régimes de marché

Aucune stratégie n'est bonne dans tous les régimes. C'est le fait le plus
important de tout ce document.

| Régime | Caractéristique | Ce qui marche | Ce qui casse |
|---|---|---|---|
| **Tendance** | Dérive directionnelle persistante | Trend following, momentum | Mean reversion (perte continue) |
| **Range / choppy** | Oscillation sans direction | Mean reversion, market making | Trend following (mort par mille coupures) |
| **Crise / choc** | Volatilité ×3–10, corrélations → 1 | Cash, vol longue | *Tout le reste*, surtout le levier |
| **Volatilité écrasée** | Faible amplitude, faible volume | Carry, vente de vol | Breakout (faux signaux) |

Deux conséquences directes :

1. **La détection de régime vaut souvent plus que le signal.** Un système
   médiocre qui sait se mettre en cash au bon moment bat un bon système qui
   reste investi en permanence.
2. **Les corrélations ne sont pas stables.** Une diversification calibrée sur
   des données calmes s'évapore exactement au moment où on en a besoin
   (mars 2020, crypto novembre 2022). Voir `03-gestion-du-risque.md`.

## 5. Le vocabulaire minimal du P&L

- **P&L réalisé / latent** : positions fermées vs ouvertes. Un bot doit suivre
  les deux séparément.
- **Drawdown** : baisse depuis le plus haut historique de l'équité, en %.
  Le **max drawdown** est la pire de ces baisses. C'est *la* métrique de risque
  que ressent un humain.
- **Temps de recouvrement** : combien de temps pour revenir au plus haut. Un
  drawdown de 20 % qui dure 3 ans est bien pire qu'un de 30 % résorbé en 2 mois.
- **Sharpe** : `(rendement − taux sans risque) / volatilité`. Standard mais
  suppose des rendements normaux — faux en pratique (queues épaisses).
- **Sortino** : idem mais ne pénalise que la volatilité *baissière*. Plus
  honnête pour une stratégie asymétrique.
- **Profit factor** : `somme des gains / somme des pertes`. En dessous de 1,2
  après coûts, la marge d'erreur est trop mince.
- **Espérance par trade** : `(p_gain × gain_moyen) − (p_perte × perte_moyenne)`.
  Si elle n'est pas positive **nette de frais**, rien d'autre ne compte.

## Points ouverts

- [ ] Décider du marché cible définitif (crypto spot supposé par défaut).
- [ ] Mesurer le spread et la profondeur réels sur les paires candidates avant
      de figer une hypothèse de coût.
