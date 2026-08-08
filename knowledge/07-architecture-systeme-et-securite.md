# 07 — Architecture système et sûreté de fonctionnement

*Dernière révision : 2026-08-08*

> Rappel de ce qui est en jeu : le 1er août 2012, Knight Capital a perdu
> **440 à 460 millions de dollars en 45 minutes** à cause d'ordres erronés, faute
> de kill-switch et de coupe-circuit automatique. L'entreprise n'y a pas survécu.
> Le montant change avec la taille du compte ; le mécanisme d'échec, non.

## 1. Principes directeurs

1. **L'exchange est la source de vérité.** L'état local est un cache, toujours
   suspect, à réconcilier.
2. **Le risque est une couche, pas une consigne.** Aucun composant décisionnel —
   agent LLM inclus — ne doit pouvoir émettre un ordre sans passer par le
   contrôle de risque.
3. **Fail-safe, pas fail-open.** En cas d'anomalie, l'état par défaut est
   « ne rien faire » (voire « tout fermer »), jamais « continuer ».
4. **Tout est idempotent.** Chaque ordre porte un identifiant client unique.
   Un rejeu ne doit jamais créer une position en double.
5. **Tout est journalisé.** Si ce n'est pas dans les logs, ça n'a pas eu lieu.

## 2. Architecture en couches

```
┌──────────────────────────────────────────────────────┐
│  DONNÉES        market data (WS + REST), historique   │
├──────────────────────────────────────────────────────┤
│  FEATURES       indicateurs, régime, normalisation    │
│                 (strictement causales : pas de futur) │
├──────────────────────────────────────────────────────┤
│  STRATÉGIES     S1 … Sn — émettent des *signaux*      │
├──────────────────────────────────────────────────────┤
│  AGENT          allocation entre stratégies, régime   │
│                 → produit une *intention*             │
├──────────────────────────────────────────────────────┤
│  ██ RISQUE ██   sizing, limites, veto  ◄── INFRANCHISSABLE
│                 → produit un *ordre autorisé*         │
├──────────────────────────────────────────────────────┤
│  EXÉCUTION      routage, post-only, retries, OCO      │
├──────────────────────────────────────────────────────┤
│  ÉTAT           positions, P&L, réconciliation        │
├──────────────────────────────────────────────────────┤
│  OBSERVABILITÉ  logs, métriques, alertes, kill-switch │
└──────────────────────────────────────────────────────┘
```

Le point structurant : **la couche RISQUE est en aval de l'agent et en amont de
l'exécution.** L'agent exprime une intention ; la couche de risque la réduit, la
refuse ou la laisse passer. Cette asymétrie est ce qui rend l'autonomie
acceptable.

Bénéfice secondaire : les mêmes couches STRATÉGIES / AGENT / RISQUE tournent en
backtest, en paper trading et en live. Seule la couche EXÉCUTION change
d'implémentation (simulateur / testnet / réel). C'est la condition pour que le
paper trading valide quelque chose.

## 3. Contrôles pré-trade (avant chaque envoi d'ordre)

Vérifications déterministes, dans cet ordre, en échec fermé :

| Contrôle | Rejette si… |
|---|---|
| **Fat finger** | Taille > N × taille médiane habituelle |
| **Notionnel max** | Valeur de l'ordre > plafond absolu (en €) |
| **Limite de position** | Position résultante > plafond par actif |
| **Exposition brute** | Somme des expositions > plafond portefeuille |
| **Exposition nette** | Directionnalité nette > plafond |
| **Cohérence de prix** | Prix limite s'écarte de > X % du mid actuel |
| **Fraîcheur des données** | Dernier tick plus vieux que N secondes |
| **Rate limiting** | Trop d'ordres sur la fenêtre glissante |
| **Solde disponible** | Fonds insuffisants (marge de sécurité incluse) |
| **Perte du jour** | Limite journalière déjà atteinte |
| **Drawdown** | Seuil de réduction/arrêt franchi |
| **Kill-switch** | Actif |

Ces contrôles doivent s'exécuter en quelques millisecondes et être **testés
unitairement**, y compris dans leurs cas limites.

## 4. Kill-switch

Un kill-switch est un mécanisme prédéfini, généralement automatisé, qui
**liquide immédiatement toutes les positions ouvertes et désactive l'activité de
trading** quand un seuil de perte est atteint.

Exigences :
- **Déclenchement automatique** sur : perte journalière, drawdown, anomalie de
  données, écart de réconciliation, taux d'erreur API, latence anormale.
- **Déclenchement manuel** trivial : un fichier, une commande, un bouton. Doit
  fonctionner même si le processus principal est bloqué.
- **Persistant** : l'état « arrêté » survit à un redémarrage. Un bot qui
  redémarre et reprend le trading après un kill est un bug critique.
- **Réarmement manuel obligatoire**, jamais automatique.
- **Testé régulièrement**, et notamment **avec des positions ouvertes** — c'est
  le seul test qui compte.

*(jugement)* Distinguer deux niveaux : `HALT` (plus de nouveaux ordres, on garde
les positions et leurs stops) et `FLATTEN` (on liquide tout). `FLATTEN` en
panique peut coûter très cher pendant un flash crash ; `HALT` est souvent le bon
premier réflexe, `FLATTEN` étant réservé aux anomalies système.

## 5. Réconciliation

À intervalle régulier (et systématiquement au démarrage) :

1. Récupérer positions, ordres ouverts et soldes **depuis l'exchange**.
2. Comparer à l'état interne.
3. Tout écart entre quantité envoyée et quantité acquittée déclenche une alerte
   de réconciliation.
4. En cas de divergence : **`HALT` immédiat**, alerte, résolution humaine.

Ne jamais « corriger silencieusement » l'état local pour qu'il colle. La
divergence est le symptôme ; l'ignorer est ce qui transforme un incident en
catastrophe.

## 6. Modes dégradés

| Événement | Comportement attendu |
|---|---|
| WebSocket coupé | Basculer sur REST, `HALT` si > N secondes sans données |
| REST en erreur / rate-limited | Backoff exponentiel, `HALT` si persistant |
| Données incohérentes (prix nul, saut aberrant) | Rejeter le tick, `HALT` si répétition |
| Redémarrage du processus | Reprendre en `HALT`, réconcilier, réarmement manuel |
| Exchange en maintenance | `HALT`, ne pas empiler d'ordres |
| Modèle/agent indisponible ou trop lent | Ne rien faire (les stops déjà déposés protègent) |

**Règle transversale** : les stops doivent être **déposés côté exchange**, pas
maintenus en mémoire. Si le bot meurt, les protections survivent.

## 7. Sécurité

- **Clés API** : permissions *lecture + trading* uniquement. **Jamais retrait.**
  Non négociable.
- **Whitelist IP** sur la clé.
- **Secrets hors du dépôt** : variables d'environnement ou gestionnaire de
  secrets. Un `.gitignore` correct et un scan de secrets dans la CI.
- **Clés séparées** par environnement (testnet / prod).
- **Capital cantonné** : ne conserver sur la plateforme que le capital de
  trading, le reste en cold storage ou hors plateforme.
- **2FA** sur le compte, et alertes de connexion activées.

## 8. Observabilité

Minimum vital :
- **Logs structurés** (JSON), horodatés UTC, avec `decision_id` corrélant
  décision → ordres → fills.
- **Métriques** : équité, drawdown, exposition, latence, taux de remplissage,
  slippage réalisé vs attendu, taux d'erreur API.
- **Alertes** (Telegram/e-mail) sur : kill-switch, écart de réconciliation,
  drawdown, absence de heartbeat.
- **Heartbeat** : un signal périodique. *L'absence de nouvelle est une mauvaise
  nouvelle* — un bot silencieux doit déclencher une alerte.
- **Comparaison live vs backtest** en continu : si la distribution des
  rendements live diverge de la simulation, un biais non identifié existe.

## 9. Choix techniques proposés

*(jugement — à valider)*

| Besoin | Proposition | Raison |
|---|---|---|
| Langage | Python 3.12+ | Écosystème quant, `ccxt`, pandas/polars |
| Accès exchanges | `ccxt` (+ SDK natif si besoin) | Abstraction multi-plateformes |
| Données | Parquet + DuckDB | Simple, rapide, sans serveur |
| Backtest | Moteur maison event-driven | Le code doit être partagé avec le live ; les frameworks tiers encouragent le look-ahead |
| Config | Fichiers YAML versionnés | Reproductibilité : une config = un run |
| Exécution | Docker + systemd/compose sur VPS | Redémarrage propre, isolation |
| Tests | pytest, avec tests sur les contrôles de risque en priorité | C'est la couche critique |

Note sur le backtest maison : c'est plus de travail, mais la contrainte
« le même code de stratégie tourne en backtest et en live » est ce qui empêche
la classe entière des divergences simulation/réalité. *(jugement)*

## Points ouverts

- [ ] Écrire la spécification formelle de la couche RISQUE (entrées, sorties,
      invariants) avant toute autre ligne de code.
- [ ] Définir le format exact des logs de décision (voir doc 06 §4).
