# 09 — Cadre légal et fiscal (France)

*Dernière révision : 2026-08-08*

> ⚠️ **Ce document est une synthèse d'ingénierie, pas un conseil juridique ou
> fiscal.** Les règles évoluent et les situations individuelles diffèrent. Avant
> tout déploiement avec du capital réel, faire valider par un professionnel.
> Les éléments ci-dessous servent à concevoir le système (ce qu'il doit
> journaliser, ce qu'il doit produire), pas à établir une position fiscale.

## 1. Est-il légal de faire tourner un bot de trading pour son propre compte ?

**Oui.** Trader pour son compte propre, y compris de façon automatisée, est
licite en France. Les contraintes principales sont :

- **Les conditions d'utilisation de la plateforme** : la plupart autorisent
  explicitement le trading par API, mais imposent des limites de débit et
  interdisent certaines pratiques (manipulation de marché, wash trading,
  spoofing). Ces interdictions sont sérieuses et pénalement sanctionnées.
- **Utiliser une plateforme conforme** : le règlement européen **MiCA** est
  désormais pleinement applicable. En France, l'**AMF** et l'**ACPR**
  supervisent les prestataires (régime PSAN puis agrément MiCA). Utiliser une
  plateforme enregistrée/agréée est une protection concrète : conformité des
  services, sécurité des comptes, transparence des transactions.
- **La ligne rouge** : dès qu'on gère l'argent d'autrui ou qu'on fournit des
  conseils/signaux à des tiers contre rémunération, on entre dans le champ des
  activités réglementées (agrément requis). **Ce projet doit rester
  strictement pour compte propre.**

## 2. Fiscalité des actifs numériques (particulier, gestion privée)

| Élément | Règle |
|---|---|
| **Régime par défaut** | Prélèvement forfaitaire unique (« flat tax ») **30 %** — 12,8 % d'impôt sur le revenu + 17,2 % de prélèvements sociaux |
| **Option** | Possibilité d'opter pour le **barème progressif** de l'IR (globale, à évaluer selon la situation) |
| **Fait générateur** | La **conversion en monnaie ayant cours légal** (euro) ou l'achat d'un bien/service. **Les échanges crypto↔crypto ne déclenchent pas l'imposition** en gestion privée — point structurant pour un bot |
| **Base d'imposition** | Plus-value calculée sur la **valeur globale du portefeuille**, méthode proportionnelle (art. 150 VH bis CGI) — pas trade par trade |
| **Déclaration des comptes** | Obligation de déclarer les **comptes d'actifs numériques détenus à l'étranger** (formulaire 3916-bis). Amende en cas d'omission |
| **Échange automatique** | Depuis le **1er janvier 2026**, le partage automatique des données fiscales crypto est en vigueur (cadre **DAC8**) |

**Attention au caractère « habituel »** : une activité de trading exercée dans
des conditions analogues à celles d'un professionnel peut être requalifiée
(BIC), avec un régime différent. Les critères sont factuels (fréquence, outils,
part des revenus, organisation). Un bot à haute fréquence sur un capital
important est plus exposé à cette question qu'un système à quelques trades par
semaine. **Point à faire valider par un professionnel** si le projet dépasse le
stade expérimental.

## 3. Fiscalité des titres financiers (actions, ETF)

- Plus-values de cession de valeurs mobilières : **PFU 30 %** par défaut, option
  barème progressif possible.
- **PEA** : enveloppe fiscalement avantageuse après 5 ans, mais **inadaptée à un
  bot** (univers limité, pas d'API de trading automatisé chez la plupart des
  courtiers, délais de règlement).
- **CTO** (compte-titres ordinaire) : le cadre adapté si le projet passe un jour
  sur actions.

## 4. Conséquences concrètes sur la conception du système

C'est la partie qui compte pour le code :

1. **Journaliser chaque transaction de manière exhaustive et immuable** :
   horodatage UTC, paire, sens, quantité, prix, frais, plateforme, identifiant
   d'ordre. Sans cela, la reconstitution fiscale devient un cauchemar.
2. **Suivre la valeur globale du portefeuille** au moment de chaque cession vers
   l'euro — c'est ce qu'exige la méthode proportionnelle du 150 VH bis, et ce
   n'est pas reconstituable a posteriori si on ne l'a pas enregistré.
3. **Distinguer explicitement les cessions imposables** (→ euro / bien / service)
   des simples échanges crypto↔crypto.
4. **Enregistrer le prix d'acquisition en euros** de chaque entrée de fonds.
5. **Prévoir un export** annuel exploitable (CSV/JSON) pour la déclaration.
6. **Tenir la liste des plateformes utilisées**, pour le 3916-bis.
7. **Intégrer la fiscalité dans l'évaluation de la performance** : un rendement
   brut de 10 % devient ~7 % après PFU. Une stratégie marginalement rentable
   avant impôt ne l'est pas après.

*(jugement)* Le point 2 est le plus souvent négligé et le plus coûteux à
rattraper. Il doit être implémenté dès le départ, même en paper trading, pour
que le mécanisme soit rodé.

## 5. Points de vigilance

- **Plateformes non régulées** : au-delà du risque de contrepartie (FTX), elles
  compliquent les obligations déclaratives et n'offrent aucun recours.
- **Levier** : plafonné pour le retail en Europe sur les CFD/forex (ESMA). Le
  contourner via des plateformes offshore expose à des risques juridiques et de
  contrepartie disproportionnés. *(jugement : à exclure de ce projet.)*
- **Publier des signaux ou gérer pour des tiers** : franchit la ligne du
  réglementé. À ne pas faire, même à titre gratuit et informel, sans conseil.
- **Manipulation de marché** : le wash trading, le spoofing et le layering sont
  des infractions, y compris en crypto sous MiCA. Un bot mal conçu peut en
  produire involontairement (ordres qui se croisent entre deux de ses propres
  stratégies) — **à interdire explicitement au niveau de la couche de risque**.

## Points ouverts

- [ ] Vérifier les taux et seuils en vigueur à la date effective de déploiement.
- [ ] Faire valider le régime applicable par un professionnel avant tout passage
      en capital réel significatif.
- [ ] Implémenter le contrôle « self-cross » dans la couche de risque (doc 07).
