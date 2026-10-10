# Entraîneur de visée — île Fortnite (UEFN)

Un appareil Verse qui transforme ton île en stand d'entraînement à la visée.

## Fonctionnement

- Le joueur appuie sur un bouton : une manche chronométrée commence (30 s par défaut).
- Une cible se lève au hasard, jamais deux fois de suite la même.
- Elle reste levée 1,5 s : **centre = 2 points**, **touche = 1 point**, sinon elle compte comme **ratée**.
- Le HUD affiche le temps, le score, les cibles touchées et ratées, puis le résultat final.

## Installation dans UEFN

1. Copie `Verse/aim_trainer_device.verse` dans le dossier Verse de ton projet (ou crée un appareil Verse et colle le code).
2. Clique sur **Verse → Build Verse Code**.
3. Place sur ton île :
   - un **Bouton** (Button Device) ;
   - plusieurs **Cibles de stand de tir** (Shooting Range Target) ;
   - un **Appareil de message HUD** (HUD Message Device).
4. Glisse `aim_trainer_device` depuis le Content Browser sur l'île.
5. Dans ses propriétés, assigne le bouton, les cibles (tableau `Targets`) et le HUD.
6. Règle `RoundDuration` (secondes) et `TargetLifetime` (difficulté : plus petit = plus dur).

## Conseils

- Varie les distances et hauteurs des cibles pour travailler les flicks et le suivi.
- Donne une arme au joueur avec un **Item Granter** près du bouton.
- Si une cible ne se relève pas après avoir été abattue, vérifie dans ses options qu'elle peut être réinitialisée (le script appelle `Reset()` puis `PopUp()`).
