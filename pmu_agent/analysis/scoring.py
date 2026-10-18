"""Notation des partants et calcul des probabilites.

Chaine complete :
    criteres bruts -> z-scores sur le champ -> note ponderee -> probabilite
    modele -> melange avec le marche -> simulation d'ordres d'arrivee.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from statistics import mean, pstdev
from typing import Any, Dict, List, Optional, Tuple

from ..config import Settings, DEFAULT_SETTINGS
from ..models import Course, Partant
from .features import FEATURE_LABELS, extraire_features
from .market import (
    esperance,
    melange_log_lineaire,
    probabilites_marche,
    tendance_cote,
)
from .simulate import Simulation, simuler

# Temperature du passage note -> probabilite. Calibree pour qu'un favori net
# (z ~ +2) sorte autour de 30-35 % dans un champ de 14, ce qui correspond aux
# frequences observees sur les courses francaises.
BETA = 1.05


@dataclass
class NotePartant:
    partant: Partant
    z: float                                   # note standardisee
    note: float                                # note lisible sur 100
    features: Dict[str, Optional[float]] = field(default_factory=dict)
    contributions: Dict[str, float] = field(default_factory=dict)
    p_modele: float = 0.0
    p_marche: Optional[float] = None
    p_finale: float = 0.0
    p_place: float = 0.0
    cote: Optional[float] = None
    ev: Optional[float] = None
    tendance: Optional[str] = None
    couverture: float = 0.0                    # part des criteres renseignes

    @property
    def numero(self) -> int:
        return self.partant.numero

    @property
    def nom(self) -> str:
        return self.partant.nom

    @property
    def ecart_marche(self) -> Optional[float]:
        """p_modele - p_marche : positif = le modele aime plus que le marche."""
        if self.p_marche is None:
            return None
        return self.p_modele - self.p_marche


@dataclass
class Evaluation:
    course: Course
    notes: List[NotePartant]
    simulation: Simulation
    couverture: Dict[str, float] = field(default_factory=dict)
    poids_modele_effectif: float = 0.0
    """Poids reellement accorde au modele, apres reduction pour donnees
    manquantes. Egal a MarketParams.poids_modele quand la couverture suffit."""
    settings: Settings = field(default_factory=lambda: DEFAULT_SETTINGS)

    def par_numero(self, numero: int) -> Optional[NotePartant]:
        for n in self.notes:
            if n.numero == numero:
                return n
        return None

    @property
    def a_des_cotes(self) -> bool:
        return any(n.cote for n in self.notes)


def _z_scores(valeurs: Dict[int, Optional[float]]) -> Dict[int, Optional[float]]:
    """Standardise un critere sur le champ de partants.

    Les valeurs manquantes restent None : elles seront exclues du calcul et de
    la normalisation, pour ne pas penaliser un cheval a cause d'un trou de
    donnee.
    """
    connues = [v for v in valeurs.values() if v is not None]
    if len(connues) < 2:
        return {n: None for n in valeurs}
    moyenne = mean(connues)
    ecart = pstdev(connues)
    if ecart == 0:
        return {n: (0.0 if v is not None else None) for n, v in valeurs.items()}
    return {
        n: ((v - moyenne) / ecart if v is not None else None) for n, v in valeurs.items()
    }


def _softmax(scores: Dict[int, float], beta: float = BETA) -> Dict[int, float]:
    if not scores:
        return {}
    maxi = max(scores.values())
    exps = {n: math.exp(beta * (s - maxi)) for n, s in scores.items()}
    total = sum(exps.values())
    return {n: v / total for n, v in exps.items()}


def z_scores_course(
    course: Course,
    historiques: Optional[Dict[int, List[Any]]] = None,
    criteres: Optional[List[str]] = None,
) -> Tuple[List[int], Dict[str, Dict[int, Optional[float]]]]:
    """Criteres standardises sur le champ de partants d'une course.

    Expose la matrice utilisee par l'evaluation, pour que la calibration
    apprenne ses coefficients sur exactement les memes entrees que celles
    servant ensuite au pronostic.

    Returns:
        (numeros des partants, {critere: {numero: z ou None}})
    """
    criteres = criteres or list(DEFAULT_SETTINGS.weights.as_dict())
    features = extraire_features(course, historiques=historiques)
    numeros = list(features.keys())
    return numeros, {
        critere: _z_scores({n: features[n].get(critere) for n in numeros})
        for critere in criteres
    }


def evaluer_course(
    course: Course,
    settings: Optional[Settings] = None,
    historiques: Optional[Dict[int, List[Dict[str, Any]]]] = None,
) -> Evaluation:
    """Note tous les partants et produit les probabilites de la course."""
    settings = settings or DEFAULT_SETTINGS
    profil = settings.profil
    poids = profil.coefficients if profil else settings.weights.as_dict()

    features = extraire_features(course, historiques=historiques)
    numeros = list(features.keys())

    # z-score critere par critere
    z_par_critere: Dict[str, Dict[int, Optional[float]]] = {}
    for critere in poids:
        z_par_critere[critere] = _z_scores({n: features[n].get(critere) for n in numeros})

    couverture = {
        critere: (
            sum(1 for n in numeros if z_par_critere[critere][n] is not None) / len(numeros)
            if numeros
            else 0.0
        )
        for critere in poids
    }

    total_poids = sum(abs(w) for w in poids.values()) or 1.0
    z_global: Dict[int, float] = {}
    contributions: Dict[int, Dict[str, float]] = {}
    couverture_partant: Dict[int, float] = {}
    for n in numeros:
        somme = 0.0
        somme_poids = 0.0
        contrib: Dict[str, float] = {}
        for critere, w in poids.items():
            z = z_par_critere[critere][n]
            if z is None:
                # Sous profil appris, un critere absent vaut la moyenne du
                # champ (z = 0) : c'est l'hypothese sur laquelle il a ete
                # ajuste. Sans profil, il est exclu de la normalisation.
                continue
            # Bornage : un critere extreme ne doit pas ecraser tous les autres.
            z = max(min(z, 3.0), -3.0)
            somme += w * z
            somme_poids += abs(w)
            contrib[critere] = w * z
        if profil:
            z_global[n] = somme
        else:
            # La note reste comparable meme si un cheval a moins de criteres connus.
            z_global[n] = somme / somme_poids if somme_poids else 0.0
        contributions[n] = contrib
        couverture_partant[n] = somme_poids / total_poids

    beta = 1.0 if profil else BETA
    p_modele = _softmax(z_global, beta)
    p_marche = probabilites_marche(course, settings.market)

    # Le modele ne pese son plein poids que s'il connait vraiment les chevaux.
    couverture_moyenne = (
        sum(couverture_partant.values()) / len(couverture_partant)
        if couverture_partant
        else 0.0
    )
    credit = min(1.0, couverture_moyenne / settings.market.couverture_pleine) if settings.market.couverture_pleine else 1.0
    poids_effectif = settings.market.poids_modele * credit
    p_finale = melange_log_lineaire(p_modele, p_marche, poids_effectif)

    simulation = simuler(
        p_finale, tirages=settings.simulations, seed=settings.seed
    )

    nb_partants = len(course.partants_courants)
    notes: List[NotePartant] = []
    par_numero = {p.numero: p for p in course.partants_courants}
    zs = list(z_global.values())
    z_min, z_max = (min(zs), max(zs)) if zs else (0.0, 1.0)
    etendue = (z_max - z_min) or 1.0

    for n in numeros:
        partant = par_numero[n]
        cote = partant.cote or partant.cote_reference
        pf = p_finale.get(n, 0.0)
        notes.append(
            NotePartant(
                partant=partant,
                z=z_global[n],
                note=round(20.0 + 75.0 * (z_global[n] - z_min) / etendue, 1),
                features=features[n],
                contributions=contributions[n],
                p_modele=p_modele.get(n, 0.0),
                p_marche=p_marche.get(n) if p_marche else None,
                p_finale=pf,
                p_place=simulation.p_place(n, nb_partants),
                cote=cote,
                ev=esperance(pf, cote),
                tendance=tendance_cote(partant),
                couverture=couverture_partant[n],
            )
        )

    notes.sort(key=lambda x: x.p_finale, reverse=True)
    return Evaluation(
        course=course,
        notes=notes,
        simulation=simulation,
        couverture=couverture,
        poids_modele_effectif=round(poids_effectif, 4),
        settings=settings,
    )


def expliquer(note: NotePartant, limite: int = 3) -> Dict[str, List[str]]:
    """Traduit les contributions en points forts / points faibles lisibles."""
    tries = sorted(note.contributions.items(), key=lambda kv: kv[1], reverse=True)
    forts = [FEATURE_LABELS.get(k, k) for k, v in tries if v > 0.25][:limite]
    faibles = [FEATURE_LABELS.get(k, k) for k, v in reversed(tries) if v < -0.25][:limite]
    return {"forts": forts, "faibles": faibles}
