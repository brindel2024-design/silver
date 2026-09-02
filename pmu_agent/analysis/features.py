"""Extraction des criteres de handicapage pour chaque partant.

Chaque critere renvoie une valeur *brute* orientee "plus c'est haut, mieux
c'est", ou None quand la donnee n'est pas disponible. La normalisation
(z-score sur le champ de partants) est faite dans scoring.py.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from ..models import Course, Partant
from .musique import analyse_musique, parse_musique

FEATURE_LABELS = {
    "forme": "Forme (musique ponderee)",
    "regularite": "Regularite",
    "gains_moyens": "Gains moyens par course",
    "gains_annee": "Gains de l'annee",
    "reussite_discipline": "Reussite dans la discipline",
    "aptitude_distance": "Aptitude a la distance",
    "engagement": "Engagement (recul, poids, corde)",
    "ferrure": "Ferrure / deferrage",
    "fraicheur": "Fraicheur",
    "entourage": "Driver / entraineur",
    "vitesse": "Reference chronometrique",
    "mouvement": "Mouvement de cote",
    "experience": "Experience",
}

_DEFERRE_SCORE = {
    "D4": 1.0,    # deferre des quatre pieds : intention maximale
    "DA": 0.55,
    "DP": 0.45,
    "RA": -0.35,  # reference : le cheval remet les fers, souvent moins vise
    "RP": -0.30,
    "PA": 0.10,
    "PP": 0.10,
}


def _log1p_eur(valeur: Optional[float]) -> Optional[float]:
    if valeur is None:
        return None
    return math.log1p(max(valeur, 0.0))


def _famille(discipline: str) -> str:
    if discipline in {"ATTELE", "MONTE"}:
        return "TROT"
    if discipline in {"HAIES", "STEEPLE_CHASE", "CROSS"}:
        return "OBSTACLE"
    return "PLAT"


def _forme(partant: Partant, course: Course) -> Dict[str, Optional[float]]:
    return analyse_musique(partant.musique, discipline_cible=course.discipline)


def _regularite(partant: Partant, musique: Dict[str, Optional[float]]) -> Optional[float]:
    """Combine la regularite recente (musique) et celle de la carriere."""
    parts: List[float] = []
    poids: List[float] = []
    if musique.get("regularite") is not None:
        parts.append(float(musique["regularite"]))
        poids.append(0.65)
    if partant.nombre_courses:
        places = (partant.nombre_places or 0) + (partant.nombre_victoires or 0)
        parts.append(min(places / partant.nombre_courses, 1.0))
        poids.append(0.35)
    if not parts:
        return None
    return sum(p * w for p, w in zip(parts, poids)) / sum(poids)


def _gains_moyens(partant: Partant) -> Optional[float]:
    if partant.gains_carriere is None:
        return None
    courses = partant.nombre_courses or 0
    if courses <= 0:
        return None
    return _log1p_eur(partant.gains_carriere / courses)


def _reussite_discipline(partant: Partant, course: Course) -> Optional[float]:
    """Part des sorties reussies dans la discipline du jour."""
    perfs = [p for p in parse_musique(partant.musique) if p.exploitable]
    memes = [p for p in perfs if p.discipline == course.discipline]
    if len(memes) < 2:
        return None
    places = sum(1 for p in memes if p.placee)
    return places / len(memes)


def _aptitude_distance(
    partant: Partant, course: Course, historique: Optional[List[Dict[str, Any]]]
) -> Optional[float]:
    """Reussite sur une distance comparable (+/- 12 %), depuis l'historique detaille."""
    if not historique or not course.distance:
        return None
    proches = []
    for ligne in historique:
        dist = ligne.get("distance")
        place = ligne.get("place")
        if not dist or place is None:
            continue
        if abs(float(dist) - course.distance) / course.distance <= 0.12:
            proches.append(int(place))
    if len(proches) < 2:
        return None
    places = sum(1 for p in proches if 1 <= p <= 3)
    return places / len(proches)


def _engagement(partant: Partant, course: Course) -> Optional[float]:
    """Note d'engagement : ce que les conditions de course coutent ou offrent."""
    score = 0.0
    vu = False

    if course.est_trot:
        recul = partant.handicap_distance or 0
        if recul and course.distance:
            # Un recul de 25 m sur 2700 m coute environ 1 seconde : lourd.
            score -= min(recul / 25.0, 3.0) * 0.45
            vu = True
        elif partant.handicap_distance is not None:
            vu = True
    else:
        if partant.handicap_poids:
            # En handicap, chaque kilo au-dessus de la moyenne du lot penalise.
            poids_lot = [p.handicap_poids for p in course.partants_courants if p.handicap_poids]
            if len(poids_lot) >= 3:
                moyenne = sum(poids_lot) / len(poids_lot)
                score -= (partant.handicap_poids - moyenne) * 0.12
                vu = True
        if partant.handicap_valeur:
            valeurs = [p.handicap_valeur for p in course.partants_courants if p.handicap_valeur]
            if len(valeurs) >= 3:
                moyenne = sum(valeurs) / len(valeurs)
                ecart = (partant.handicap_valeur - moyenne)
                score += ecart * 0.06     # la valeur mesure la classe du cheval
                vu = True
        if partant.place_corde and course.distance and course.distance <= 1600:
            # Sur les parcours courts, une corde interieure est un avantage reel.
            n = max(len(course.partants_courants), 1)
            score += (1.0 - (partant.place_corde - 1) / max(n - 1, 1)) * 0.35 - 0.175
            vu = True

    if partant.supplement:
        score += 0.30                     # engage a prix fort : le camp y croit
        vu = True
    if partant.jument_pleine:
        score -= 0.25
        vu = True

    return score if vu else None


def _ferrure(partant: Partant, course: Course) -> Optional[float]:
    """Le deferrage est le signal d'intention le plus lisible au trot."""
    if not course.est_trot:
        return None
    if partant.deferre is None:
        return 0.0
    return _DEFERRE_SCORE.get(partant.deferre, 0.0)


def _fraicheur(partant: Partant) -> Optional[float]:
    """Courbe d'ecart : 14-40 jours est la fenetre ideale."""
    jours = partant.dernier_ecart_jours
    if jours is None:
        return None
    if jours < 7:
        return -0.6                       # revient trop vite
    if jours <= 13:
        return 0.2
    if jours <= 40:
        return 1.0
    if jours <= 75:
        return 0.35
    if jours <= 150:
        return -0.3                       # rentree
    return -0.8                           # longue absence


def _entourage(partant: Partant) -> Optional[float]:
    taux = [t for t in (partant.taux_driver, partant.taux_entraineur) if t is not None]
    if not taux:
        return None
    return sum(taux) / len(taux)


def _vitesse(partant: Partant, course: Course) -> Optional[float]:
    """Reduction kilometrique au trot (ms/km) : plus bas = plus rapide."""
    if partant.reduction_km:
        return -float(partant.reduction_km)
    return None


def _mouvement(partant: Partant) -> Optional[float]:
    """Variation de la cote entre le rapport de reference et le direct.

    L'argent qui arrive tard est de l'argent informe : une cote qui se
    resserre franchement en dit souvent plus que le papier, et c'est parfois
    la seule information disponible quand les musiques manquent.

    Positif = la cote a baisse (cheval soutenu). On prend le logarithme du
    rapport pour que doubler et diviser par deux pesent symetriquement.

    A noter : ce critere mesure le *changement* de la cote, la la ou la
    probabilite de marche mesure son *niveau*. Les deux ne font donc pas
    double emploi, mais le poids reste modere pour ne pas laisser le marche
    peser deux fois dans le melange final.
    """
    if not partant.cote or not partant.cote_reference:
        return None
    if partant.cote <= 1.0 or partant.cote_reference <= 1.0:
        return None
    return math.log(partant.cote_reference / partant.cote)


def _experience(partant: Partant) -> Optional[float]:
    if partant.inedit:
        return 0.0
    if partant.nombre_courses is None:
        return None
    return math.log1p(partant.nombre_courses)


def extraire_features(
    course: Course,
    historiques: Optional[Dict[int, List[Dict[str, Any]]]] = None,
) -> Dict[int, Dict[str, Optional[float]]]:
    """Calcule tous les criteres pour tous les partants d'une course.

    Args:
        course: la course, partants inclus.
        historiques: performances detaillees par numero de partant
            (chaque ligne : {"distance": int, "place": int, "hippodrome": str}).

    Returns:
        {numero: {critere: valeur ou None}}
    """
    historiques = historiques or {}
    resultat: Dict[int, Dict[str, Optional[float]]] = {}
    for partant in course.partants_courants:
        musique = _forme(partant, course)
        resultat[partant.numero] = {
            "forme": musique.get("forme"),
            "regularite": _regularite(partant, musique),
            "gains_moyens": _gains_moyens(partant),
            "gains_annee": _log1p_eur(partant.gains_annee),
            "reussite_discipline": _reussite_discipline(partant, course),
            "aptitude_distance": _aptitude_distance(partant, course, historiques.get(partant.numero)),
            "engagement": _engagement(partant, course),
            "ferrure": _ferrure(partant, course),
            "fraicheur": _fraicheur(partant),
            "entourage": _entourage(partant),
            "vitesse": _vitesse(partant, course),
            "mouvement": _mouvement(partant),
            "experience": _experience(partant),
        }
    return resultat
