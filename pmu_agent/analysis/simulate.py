"""Simulation de course (modele de Plackett-Luce).

A partir des probabilites de victoire, on tire des ordres d'arrivee complets.
C'est ce qui fait passer du "qui gagne" au "quelle combinaison jouer" :
probabilite de place, de couple, de trio, de quinte, sans formule fermee et
sans l'hypothese d'independance qui fausse les approximations classiques.

Le tirage utilise l'astuce de Gumbel : ajouter un bruit de Gumbel a log(p)
puis trier donne exactement un echantillon de Plackett-Luce.
"""

from __future__ import annotations

import math
import random
from collections import Counter
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

PROFONDEUR = 8
"""Nombre de places memorisees par tirage : suffit pour le Multi en 7."""


@dataclass
class Simulation:
    """Resultat agrege de N ordres d'arrivee simules."""

    tirages: int
    partants: int = 0
    p_gagnant: Dict[int, float] = field(default_factory=dict)
    p_top: Dict[int, Dict[int, float]] = field(default_factory=dict)
    echantillons: List[Tuple[int, ...]] = field(default_factory=list, repr=False)

    def p_topk(self, numero: int, k: int) -> float:
        return self.p_top.get(k, {}).get(numero, 0.0)

    def p_place(self, numero: int, partants: Optional[int] = None) -> float:
        """Probabilite d'etre "place" au sens PMU.

        Le PMU paie 2 places jusqu'a 7 partants, 3 places a partir de 8.
        """
        n = partants if partants is not None else self.partants
        return self.p_topk(numero, 2 if n < 8 else 3)

    def frequence(self, predicat) -> float:
        """Part des tirages qui verifient `predicat(ordre)`.

        C'est l'outil qui evalue n'importe quel ticket, meme complexe
        (champ reduit, 2sur4, Multi), sans formule dediee.
        """
        if not self.echantillons:
            return 0.0
        succes = sum(1 for ordre in self.echantillons if predicat(ordre))
        return succes / len(self.echantillons)

    def compter(self, cle) -> Counter:
        """Compte les occurrences de `cle(ordre)` sur tous les tirages."""
        compteur: Counter = Counter()
        for ordre in self.echantillons:
            k = cle(ordre)
            if k is not None:
                compteur[k] += 1
        return compteur

    def liberer(self) -> None:
        """Libere les echantillons (analyse d'une journee entiere)."""
        self.echantillons = []


def simuler(
    probabilites: Dict[int, float],
    tirages: int = 20000,
    seed: int = 20240101,
    profondeur: int = PROFONDEUR,
) -> Simulation:
    """Tire `tirages` ordres d'arrivee et agrege les frequences."""
    numeros = [n for n, p in probabilites.items() if p > 0]
    if not numeros:
        return Simulation(tirages=0)

    logs = {n: math.log(max(probabilites[n], 1e-12)) for n in numeros}
    rng = random.Random(seed)
    profondeur = min(profondeur, len(numeros))

    echantillons: List[Tuple[int, ...]] = []
    compte_gagnant: Counter = Counter()
    compte_top: Dict[int, Counter] = {k: Counter() for k in range(2, profondeur + 1)}

    log = math.log
    alea = rng.random
    for _ in range(tirages):
        # Gumbel(0,1) = -log(-log(U)) ; log(p) + Gumbel puis tri = Plackett-Luce
        bruits = [(logs[n] - log(-log(alea())), n) for n in numeros]
        bruits.sort(reverse=True)
        ordre = tuple(n for _, n in bruits[:profondeur])
        echantillons.append(ordre)
        compte_gagnant[ordre[0]] += 1
        for k in range(2, profondeur + 1):
            for n in ordre[:k]:
                compte_top[k][n] += 1

    return Simulation(
        tirages=tirages,
        partants=len(numeros),
        p_gagnant={n: c / tirages for n, c in compte_gagnant.items()},
        p_top={
            k: {n: c / tirages for n, c in compteur.items()}
            for k, compteur in compte_top.items()
        },
        echantillons=echantillons,
    )
