# 04 — Backtesting et validation

*Dernière révision : 2026-08-08*

> Si un seul document de cette base devait survivre, ce serait celui-ci. La
> quasi-totalité des bots de trading amateurs échouent ici, pas au niveau de la
> stratégie : ils sont déployés sur la foi d'un backtest qui mesurait une
> illusion.

## 1. Le problème central : le backtest est un test optimiste par construction

Un backtest ne mesure pas « est-ce que cette stratégie marche ». Il mesure
« est-ce que cette stratégie aurait marché sur *cet* échantillon, sachant que
je l'ai choisie *parce qu'*elle marchait sur cet échantillon ». C'est une
tautologie déguisée en preuve.

## 2. Catalogue des biais

### 2.1 Look-ahead bias (biais d'anticipation)

Utiliser une information qui n'était pas disponible au moment de la décision.

Formes courantes, de la plus grossière à la plus insidieuse :
- Utiliser le cours de clôture du jour pour décider d'un trade « à la clôture »
  (on ne connaît la clôture qu'après).
- Calculer un indicateur sur la bougie en cours, non terminée.
- Normaliser (z-score, min-max, standardisation) sur **tout** l'historique, y
  compris le futur. Erreur extrêmement fréquente en ML.
- Utiliser des données fondamentales à leur date de *période* et non à leur date
  de *publication* (les résultats du T1 ne sont pas connus le 31 mars).
- Utiliser des données révisées a posteriori (PIB, inflation).
- Univers d'actifs choisi en connaissant les gagnants d'aujourd'hui.

**Cas particulier des LLM** : un modèle entraîné jusqu'en 2025 « connaît » déjà
ce qui s'est passé jusqu'en 2025. Le tester sur 2023 est un look-ahead massif et
invisible. C'est pour cette raison que les benchmarks sérieux (StockBench, par
ex.) n'utilisent que des données postérieures à la coupure d'entraînement, et
sont mis à jour en continu. **Toute évaluation d'un agent LLM sur des données
antérieures à sa date de coupure est sans valeur.**

### 2.2 Biais de survie

Backtester sur les actifs qui existent *aujourd'hui* omet tous ceux qui ont
disparu. En crypto, où le taux de mortalité des tokens est énorme, ce biais est
dévastateur : il transforme mécaniquement n'importe quelle stratégie « acheter
et garder des altcoins » en machine à gagner.

Mitigation : utiliser un univers *point-in-time*, incluant les actifs délistés.

### 2.3 Overfitting / backtest sélectif

C'est le biais dominant. Si on teste N configurations et qu'on garde la
meilleure, on a sélectionné du bruit avec une probabilité qui croît rapidement
avec N.

Chiffre à retenir : **une stratégie affichant un Sharpe de 1,5 découverte après
500 combinaisons de paramètres peut avoir un Deflated Sharpe Ratio proche de 0.**
Autrement dit : aucune preuve d'edge.

Formes d'overfitting souvent non comptabilisées :
- Optimisation explicite de paramètres (visible, la moins dangereuse).
- **Essais successifs de l'humain** : « ça ne marche pas, j'essaie le RSI plutôt
  que le MACD » — ce sont des essais, ils comptent dans N, et personne ne les
  compte.
- Choix des dates de début/fin de l'échantillon.
- Choix de l'univers d'actifs.
- Ajout de conditions ad hoc (« sauf le lundi », « sauf en 2022 »).

### 2.4 Coûts sous-estimés

Voir `05-couts-et-microstructure.md`. Un backtest sans coûts est un générateur
de fiction. Un backtest avec des coûts « moyens » l'est encore souvent, parce
que le slippage est pire précisément quand la stratégie veut trader (volatilité).

### 2.5 Biais de remplissage

Supposer qu'un ordre limit posé au prix X est rempli parce que le prix a
« touché » X. En réalité, il faut que le prix *traverse* X avec du volume, et
qu'on soit assez haut dans la file d'attente. Hypothèse par défaut prudente :
un ordre limit n'est rempli que si le prix dépasse strictement le niveau.

## 3. Méthodes de validation

### 3.1 Train / test simple — insuffisant

Séparer 70 % / 30 % est le minimum, mais dès qu'on regarde le test set et qu'on
retourne modifier la stratégie, il est contaminé. Un test set ne s'utilise
qu'**une fois**.

### 3.2 K-fold classique — interdit en finance

La validation croisée standard mélange les périodes : on entraîne sur le futur
pour tester sur le passé. Les séries financières sont autocorrélées et les
labels chevauchent plusieurs barres → fuite d'information garantie.

### 3.3 Walk-forward

Entraîner sur `[t0, t1]`, tester sur `[t1, t2]`, avancer, répéter.

- **Ancré** : le début reste fixe, la fenêtre d'entraînement grandit.
- **Glissant** : fenêtre de taille constante qui se déplace (préférable si on
  soupçonne des changements de régime).

C'est le **standard industriel** pour la simulation réaliste, parce que ça
reproduit l'ordre chronologique réel des décisions.

Sa limite : il ne teste **qu'un seul chemin** temporel. Les résultats dépendent
de la séquence particulière des données, et il reste possible de le sur-apprendre
en le relançant beaucoup de fois.

### 3.4 Purged K-Fold + embargo

Développé par López de Prado. Deux ajouts au k-fold :
- **Purge** : retirer de l'entraînement les observations dont le label chevauche
  temporellement le set de test.
- **Embargo** : retirer en plus une marge après le test set, pour neutraliser
  l'autocorrélation résiduelle.

### 3.5 Combinatorial Purged Cross-Validation (CPCV)

Génère de **multiples chemins** train/test combinatoires, avec purge et embargo.
Résultat : au lieu d'un chiffre de performance, on obtient une **distribution**
de performances hors échantillon.

C'est qualitativement supérieur : on ne demande plus « quel est le Sharpe ? »
mais « quelle est la probabilité que le Sharpe soit positif hors échantillon ? ».
La recherche montre sa supériorité pour limiter le sur-apprentissage, le
walk-forward restant le meilleur pour la fidélité à la réalité opérationnelle.

*(jugement)* **Utiliser les deux** : CPCV pour décider si un edge existe,
walk-forward pour estimer ce que ça donnerait réellement.

### 3.6 Deflated Sharpe Ratio (DSR)

Bailey & López de Prado (2014). Corrige le Sharpe observé pour :
- le **nombre d'essais** effectués,
- la **longueur** de l'historique,
- la **non-normalité** (asymétrie, kurtosis) des rendements.

Le DSR répond à : « quelle est la probabilité que ce Sharpe soit réel et non le
maximum d'un tirage aléatoire ? »

**Règle opérationnelle à adopter dans ce projet** : tenir un **compteur honnête
du nombre total de configurations testées**, humain compris, et le passer au
DSR. Un journal des essais (`journal/`) n'est pas de la bureaucratie : c'est
une entrée du calcul statistique.

### 3.7 Probability of Backtest Overfitting (PBO)

Mesure, par rééchantillonnage combinatoire, la fréquence à laquelle la stratégie
classée première en échantillon se retrouve sous la médiane hors échantillon.
Un PBO > 50 % signifie que le processus de sélection est pire qu'un tirage au sort.

## 4. Tests de robustesse complémentaires

| Test | Question posée | Signal d'alarme |
|---|---|---|
| Sensibilité aux paramètres | Le voisinage du paramètre optimal est-il bon aussi ? | Pic isolé → bruit |
| Perturbation des données | Ajouter du bruit / décaler les prix casse-t-il tout ? | Fragilité |
| Décalage d'exécution | Exécuter 1 barre plus tard tue-t-il l'edge ? | Edge illusoire |
| Sous-périodes | Marche-t-elle sur chaque année séparément ? | Concentration |
| Marchés voisins | Marche-t-elle sur d'autres paires ? | Spécificité suspecte |
| Monte-Carlo sur l'ordre | Rééchantillonner l'ordre des trades | Distribution du drawdown |
| Doubler les coûts | Survit-elle à 2× les frais ? | Marge de sécurité |

Une stratégie qui ne survit pas à « doubler les coûts » et « décaler d'une
barre » ne doit pas voir un euro réel. *(jugement)*

## 5. Protocole de validation retenu pour ce projet

1. Formuler l'hypothèse économique **avant** de coder. Pourquoi cet edge
   existerait-il ? Qui est de l'autre côté du trade et pourquoi accepte-t-il de
   perdre ?
2. Réserver un **holdout final** (les 12 derniers mois) auquel on ne touche
   qu'une seule fois, à la toute fin.
3. Développer sur le reste, en CPCV avec purge + embargo.
4. Journaliser **chaque** configuration testée dans `journal/`.
5. Appliquer le DSR avec le compteur d'essais réel.
6. Walk-forward avec coûts réalistes ×2.
7. Batterie de robustesse (§4).
8. Holdout final — une fois. Si ça échoue, on ne « corrige » pas : on repart.
9. Paper trading ≥ 3 mois. Comparer la distribution des rendements live à celle
   du backtest ; un écart significatif = un biais non identifié.
10. Seulement alors : capital réel minimal.

## Points ouverts

- [ ] Implémenter le calcul du DSR et du PBO comme utilitaires réutilisables.
- [ ] Décider du format du journal d'essais (une ligne par configuration testée).
