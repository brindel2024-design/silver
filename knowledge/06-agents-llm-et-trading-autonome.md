# 06 — Agents LLM et trading autonome : ce que dit la recherche

*Dernière révision : 2026-08-08*

> Ce document existe pour éviter que le projet repose sur une prémisse fausse.
> L'idée « on laisse l'IA développer sa propre stratégie et générer des gains »
> est séduisante et très répandue. L'état de la recherche 2025-2026 impose de
> la reformuler.

## 1. Résultats des benchmarks

### StockBench (2025)

Benchmark **sans contamination** : les agents sont évalués sur des données
postérieures à la coupure d'entraînement des modèles (mars–juillet 2025), avec
mise à jour continue pour éviter tout recouvrement avec les corpus
d'entraînement. Univers : 20 valeurs à forte pondération du Dow Jones. Décisions
séquentielles achat/vente/conservation sur signaux quotidiens (prix,
fondamentaux, actualités). Métriques : rendement cumulé, drawdown maximal,
Sortino.

**Résultat principal, sobre** : *la plupart des modèles ne parviennent pas à
battre un simple buy-and-hold.* Quelques-uns montrent un potentiel de meilleur
rendement et de meilleure gestion du risque.

**Conclusion des auteurs** : de bonnes performances en question-réponse
financière statique **ne se traduisent pas** en comportement de trading efficace.

### AI-Trader (2025) et travaux sur le trading agentique (2026)

- L'intelligence générale ne se convertit pas automatiquement en capacité de
  trading : la plupart des agents affichent des rendements faibles et une
  **gestion du risque défaillante**.
- Face à des conditions de marché **identiques**, des agents différents prennent
  des décisions **divergentes**, avec des écarts substantiels de rendement
  cumulé, de drawdown et de performance ajustée du risque. Autrement dit :
  le résultat dépend fortement du modèle, ce qui est le contraire d'un edge
  robuste.
- Les cadres multi-agents sont mieux vus comme des **assistants de recherche
  supervisés** que comme des décideurs financiers pleinement autonomes.

### Le résultat qui va dans l'autre sens

Certaines études rapportent des stratégies « assistées par LLM » à 33–61 % de
rendement contre 17,5 % pour la meilleure baseline, avec des Sharpe > 1 là où
aucune baseline ne dépasse 1.

**Comment concilier ?** *(jugement)* Ces résultats favorables concernent
généralement des configurations où le LLM **assiste** un pipeline quantitatif
(génération d'hypothèses, extraction de signaux à partir de texte, sélection
de features) plutôt que des configurations où il **décide seul**. La distinction
assistance / autonomie explique l'essentiel de l'écart entre les deux corpus de
résultats. Il faut aussi lire ces chiffres avec les précautions du document 04 :
période courte, sélection possible, contamination possible.

## 2. Modes d'échec spécifiques aux agents LLM en trading

| Mode d'échec | Description | Mitigation |
|---|---|---|
| **Contamination temporelle** | Le modèle « connaît » l'issue des périodes de son entraînement | N'évaluer que sur données post-coupure |
| **Hallucination de justification** | L'agent produit un raisonnement plausible pour une décision arbitraire | Ne pas confondre explication et cause ; auditer la corrélation décision/features réelles |
| **Incohérence temporelle** | Décisions contradictoires d'un pas à l'autre sur des états similaires | Test de reproductibilité, température basse, état explicite |
| **Absence de gestion du risque native** | L'agent ne « sent » pas le drawdown | Le risque doit être une **contrainte externe dure**, pas une instruction en langage naturel |
| **Sensibilité au prompt** | Une reformulation change la décision | Prompt figé et versionné ; toute modification = nouvel essai à compter dans le DSR |
| **Biais de narration** | Sur-réaction aux actualités saillantes | Limiter/pondérer les entrées textuelles |
| **Coût et latence** | Chaque décision coûte des tokens et du temps | Fréquence basse (cohérent avec doc 05) |

Le plus important est le quatrième : **on ne sécurise pas un agent en lui
demandant gentiment d'être prudent.** Les limites de risque doivent être
implémentées dans une couche de code déterministe que l'agent ne peut pas
contourner. L'agent propose, la couche de risque dispose.

## 3. Reformulation de l'objectif du projet

L'énoncé initial — « il développe sa propre stratégie et génère des gains » —
se heurte au fait qu'aucun agent connu ne découvre d'edge inédit de manière
fiable. La version qui reste ambitieuse *et* défendable :

> **Un agent qui alloue dynamiquement le capital entre plusieurs stratégies
> connues, faiblement corrélées, en fonction du régime de marché détecté ; qui
> réduit ou coupe l'exposition quand la performance se dégrade ; le tout sous
> des contraintes de risque dures et non contournables — et dont chaque décision
> est journalisée avec l'état du monde qui l'a produite.**

Ce que ça préserve de l'idée d'origine :
- ✅ L'agent fait ses propres choix (allocation, timing, activation/désactivation).
- ✅ On peut auditer *comment* il s'y est pris — c'est même le cœur du design.
- ✅ Le risque est structurellement borné.
- ✅ C'est mesurable et falsifiable.

Ce que ça abandonne :
- ❌ L'agent n'invente pas une famille de stratégie inconnue.
- ❌ Il n'y a pas de garantie de gain. Le résultat honnête possible est :
  « l'agent alloue moins bien qu'une pondération fixe » — et ce serait un
  résultat d'expérience valide, pas un échec du projet.

## 4. Architecture d'auditabilité (l'exigence « voir comment il s'y est pris »)

Pour pouvoir reconstituer le raisonnement après coup, il faut journaliser, à
chaque décision, un enregistrement immuable contenant :

```jsonc
{
  "timestamp": "2026-08-08T14:00:00Z",
  "decision_id": "uuid",
  "market_state": {           // l'état du monde tel que vu par l'agent
    "prices": {}, "indicators": {}, "regime_estimate": "range",
    "data_hash": "sha256:..."  // pour rejouer à l'identique
  },
  "portfolio_state": { "positions": [], "equity": 0, "drawdown": 0 },
  "candidate_actions": [],     // ce qui a été envisagé
  "chosen_action": {},
  "rationale": "texte libre de l'agent",
  "risk_checks": {             // ce que la couche de risque a imposé
    "passed": true, "clamped_size_from": 0, "clamped_size_to": 0,
    "rules_triggered": []
  },
  "model": { "id": "...", "prompt_version": "v3", "temperature": 0 },
  "execution": { "orders": [], "fills": [], "slippage_bps": 0 }
}
```

Deux exigences non évidentes :
1. **`data_hash`** : sans lui, on ne peut pas rejouer une décision à
   l'identique, donc on ne peut pas savoir si un changement de comportement
   vient du modèle ou des données.
2. **`risk_checks`** : distinguer ce que l'agent *voulait* faire de ce qu'il a
   été *autorisé* à faire. C'est ce qui permet de dire, à la fin, si la
   performance vient de l'agent ou des garde-fous.

**Mise en garde méthodologique** : le champ `rationale` est ce que l'agent *dit*
avoir fait. Ce n'est pas nécessairement la cause de sa décision. Pour une
attribution sérieuse, il faut compléter par des tests d'ablation (retirer une
feature et observer le changement de décision), pas se fier au texte.

## 5. Ce qu'on peut raisonnablement espérer

*(jugement, dérivé de ce qui précède)*

| Attente | Réaliste ? |
|---|---|
| Battre le buy-and-hold en rendement brut | Peu probable en marché haussier |
| Battre le buy-and-hold en **rendement ajusté du risque** | Plausible — c'est la cible |
| Réduire le drawdown maximal vs buy-and-hold | Plausible et mesurable |
| Générer un gain net après frais sur 6 mois à petit capital | Possible, mais **statistiquement non concluant** |
| Produire une trace auditable de la prise de décision | **Oui, garanti par construction** |
| Découvrir une stratégie inédite | Non |

## Points ouverts

- [ ] Récupérer les papiers complets (arXiv est bloqué par le proxy réseau de
      cet environnement ; passer par OpenReview / HuggingFace / miroirs).
- [ ] Définir un protocole d'ablation pour valider que les justifications de
      l'agent correspondent à ses déterminants réels.
