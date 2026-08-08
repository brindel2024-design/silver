# 02 — Familles de stratégies

*Dernière révision : 2026-08-08*

Il existe un nombre fini de raisons pour lesquelles une stratégie gagne de
l'argent. Toute idée « nouvelle » retombe presque toujours dans une de ces
familles. Connaître la famille, c'est connaître d'avance le régime qui va la
tuer.

## Grille de synthèse

| Famille | Source de l'edge | Sharpe réaliste | Drawdown typique | Régime fatal | Viable en retail ? |
|---|---|---|---|---|---|
| Trend following | Prime de risque comportementale, sous-réaction | 0,5–0,8 sur cycle complet | 20–40 % | Range prolongé | **Oui** |
| Mean reversion | Sur-réaction, fourniture de liquidité | 0,8–1,2 | 20–40 %, brutaux | Tendance forte / crash | Oui, avec prudence |
| Carry | Rémunération d'un risque porté | 0,7–1,0 | rare mais catastrophique | Dénouement violent | Oui (funding crypto) |
| Market making | Capture du spread | 1,5–3,0 | faible si bien géré | Mouvement directionnel rapide | Difficile |
| Arbitrage statistique | Relations inter-actifs | 1,0–2,0 | modéré | Rupture de cointégration | Difficile |
| Arbitrage pur | Inefficience mécanique | très élevé | ~0 | — | **Non** (latence) |
| Event-driven / news | Vitesse d'interprétation | variable | variable | — | Marginal |

*Les fourchettes de Sharpe et de drawdown sont des ordres de grandeur issus de
la littérature publique et de résultats institutionnels ; un retail doit les
considérer comme un plafond, pas comme une attente.*

---

## 1. Trend following / momentum

**Thèse** : les prix qui montent ont tendance à continuer de monter sur un
horizon donné, parce que l'information se diffuse lentement et que les acteurs
sous-réagissent puis sur-réagissent.

**Formes classiques** : croisement de moyennes mobiles, breakout de canal
(Donchian), momentum temporel (rendement sur 3/6/12 mois), momentum
cross-sectional (acheter le top décile, vendre le dernier).

**Ce qu'il faut savoir** :
- C'est la famille avec la **preuve empirique la plus longue** (des siècles de
  données sur les futures, les CTA industriels).
- Taux de réussite bas : typiquement **30–40 % de trades gagnants**. Le profit
  vient de quelques très gros gagnants. Psychologiquement insupportable pour
  un humain — donc bien adapté à un bot.
- **Exige de la patience et de la survie** : les périodes de sous-performance
  durent des années.
- Le paramètre le plus dangereux à optimiser est la période de la moyenne
  mobile. C'est le terrain de jeu favori de l'overfitting.

**Régime fatal** : marché latéral. Chaque faux signal coûte les frais + un peu
de spread. Un range de six mois peut coûter 15 % en mille coupures.

## 2. Mean reversion

**Thèse** : après un mouvement extrême de court terme, le prix revient vers sa
moyenne, parce que les vendeurs forcés ont fini de vendre.

**Formes classiques** : RSI < 30 / > 70, bandes de Bollinger, z-score du prix
vs moyenne mobile, *pairs trading* (voir arbitrage statistique).

**Ce qu'il faut savoir** :
- Sharpe plus élevé que le trend, mais **profil de risque inversé** : beaucoup
  de petits gains (70–80 % de réussite), quelques pertes énormes. C'est
  structurellement de la vente d'assurance.
- Exige une exécution rapide et précise : l'edge est court.
- **La discipline du stop-loss est non négociable.** Sans stop, un mean-reverter
  « moyenne à la baisse » jusqu'à la ruine. C'est le mode de mort n°1.
- Mars 2020 : les mean-reverters qui achetaient le « survendu » ont vu les prix
  continuer de chuter, avec des drawdowns de 20–40 %.

**Régime fatal** : tendance directionnelle forte, crash. Exactement le régime
où le trend following gagne — d'où l'intérêt de les combiner.

## 3. Carry

**Thèse** : détenir un actif rapporte un revenu récurrent, indépendamment du
mouvement de prix. On est payé pour porter un risque.

**Formes** :
- **Forex carry** : emprunter en devise à taux bas, prêter en devise à taux haut.
- **Funding rate crypto** : sur les perpétuels, quand le funding est positif,
  les longs paient les shorts toutes les 8 h. Être short perp + long spot
  (*cash-and-carry*, delta-neutre) capture ce flux. **C'est probablement la
  stratégie la plus proche du « faible risque » accessible à un retail crypto**,
  mais elle demande deux jambes synchronisées et une gestion du risque de
  liquidation.
- **Vente d'options couvertes**.

**Ce qu'il faut savoir** : le profil de rendement est « ramasser des pièces
devant un rouleau compresseur ». De longues séries de petits gains, puis un
dénouement violent. Le drawdown est rare mais peut effacer des années.

## 4. Market making

**Thèse** : poster simultanément un bid et un ask, encaisser le spread, répéter
des milliers de fois.

**Ce qu'il faut savoir** :
- Sharpe très élevé quand ça marche, mais le métier est **l'inventaire et la
  sélection adverse** : on est systématiquement rempli du mauvais côté quand
  quelqu'un sait quelque chose.
- Exige : latence faible, rabais maker, gestion d'inventaire, et de la
  concurrence contre des firmes qui font ça à temps plein.
- **Peu réaliste en retail** *(jugement)*, sauf sur des paires très illiquides
  où le spread est large — mais alors le risque d'inventaire explose.

## 5. Arbitrage statistique / pairs trading

**Thèse** : deux actifs historiquement liés (cointégrés) s'écartent
temporairement ; on parie sur le resserrement. Long l'un, short l'autre → position
quasi neutre au marché.

**Ce qu'il faut savoir** :
- Le test de cointégration (Engle-Granger, Johansen) est un test *statistique*,
  pas une loi physique. Les relations se rompent — souvent pour une raison
  fondamentale qu'on découvre trop tard.
- Nécessite de pouvoir vendre à découvert (coût d'emprunt, disponibilité).
- Extrêmement sujet au *data mining* : chercher des paires cointégrées parmi
  500 actifs, c'est 124 750 tests. Voir `04-backtesting-et-validation.md`.

## 6. Arbitrage pur (triangulaire, inter-exchange)

**Verdict : à écarter.** L'edge est réel mais capté en microsecondes par des
acteurs colocalisés. Un bot retail voit l'opportunité une fois qu'elle a
disparu, et paie les frais des deux jambes. Les « écarts » persistants entre
exchanges reflètent presque toujours un coût caché : frais de retrait, délai de
transfert, risque de contrepartie, ou paire non retirable.

---

## 7. Alpha decay — la loi qui gouverne tout

Un edge n'est pas une propriété permanente. Il se dégrade parce que :

1. **Découverte et arbitrage** : plus d'acteurs exploitent la même inefficience,
   moins elle rapporte, jusqu'à disparaître.
2. **Capacité** : plus le capital déployé est important, plus l'impact de marché
   ronge le rendement. *(Le petit capital est ici un avantage.)*
3. **Changement structurel** : évolution de la microstructure, réglementation,
   nouveaux participants.

**Conséquences opérationnelles** :
- Toute stratégie doit avoir un **critère de retrait défini à l'avance**
  (ex. : « si le Sharpe glissant sur 6 mois passe sous 0, on désactive »).
- La détection de dégradation doit être automatique, pas laissée à
  l'appréciation ex post.
- Un edge publié dans un article ou un blog a déjà commencé à mourir.

## 8. Ce que ça implique pour un agent « autonome »

La conclusion honnête de cette revue *(jugement, mais fortement étayé par le
document 06)* :

> Un agent ne va pas inventer une famille de stratégie inconnue. Ce qu'il peut
> faire de crédible, c'est **allouer dynamiquement entre plusieurs stratégies
> connues, faiblement corrélées, en fonction du régime détecté**, et couper
> celles qui se dégradent.

C'est un objectif atteignable, mesurable, et cohérent avec « le moins de risque
possible ». C'est le design retenu comme hypothèse de travail dans
`10-protocole-experience.md`.

## Points ouverts

- [ ] Chiffrer la corrélation historique réelle entre un trend-follower et un
      mean-reverter sur les mêmes paires crypto.
- [ ] Étudier sérieusement le cash-and-carry sur funding rate : rendement net
      historique, risque de liquidation, coût des deux jambes.
