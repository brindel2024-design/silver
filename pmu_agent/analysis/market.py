"""Lecture du marche : des cotes vers des probabilites exploitables."""

from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Tuple

from ..config import MarketParams
from ..models import Course, Partant


def retirer_le_prelevement(cotes: Dict[int, float], tau: float = 1.06) -> Dict[int, float]:
    """Transforme des cotes en probabilites qui somment a 1.

    La somme des 1/cote depasse toujours 1 : c'est le prelevement du PMU
    (~15 a 25 % selon le pari). On le retire par la methode de puissance
    p_i ~ (1/cote_i)^tau plutot qu'au prorata : avec tau > 1, on corrige en
    meme temps le biais favori/tocard (les grosses cotes sont surjouees, donc
    leur probabilite implicite brute est surestimee).
    """
    bruts = {}
    for numero, cote in cotes.items():
        if cote and cote > 1.0:
            bruts[numero] = (1.0 / cote) ** tau
    total = sum(bruts.values())
    if total <= 0:
        return {}
    return {n: v / total for n, v in bruts.items()}


# Un marche PMU restitue entre 70 et 87 % des mises selon le pari : la somme
# des probabilites implicites tient donc dans cette fourchette large.
OVERROUND_MIN = 1.05
OVERROUND_MAX = 1.45


def overround(cotes: Dict[int, float]) -> Optional[float]:
    """Somme des probabilites implicites (1 = marche sans prelevement).

    C'est le controle de coherence le plus simple d'un jeu de cotes : il ne
    peut pas valoir 1. En dessous de 1.05, des cotes manquent ou l'une d'elles
    est mal relevee (un 5,2 lu 52 suffit) ; au-dessus de 1.45, on melange des
    cotes de paris differents ou des rapports qui ne sont pas des cotes.
    """
    valides = [c for c in cotes.values() if c and c > 1.0]
    if len(valides) < 3:
        return None
    return sum(1.0 / c for c in valides)


def cotes_incoherentes(course: Course) -> Optional[str]:
    """Retourne un message si le marche releve ne tient pas debout."""
    total = overround(cotes_course(course))
    if total is None:
        return None
    if total < OVERROUND_MIN:
        return (
            f"marche incoherent : les cotes impliquent un taux de retour de "
            f"{100 / total:.0f} %, or le PMU en restitue 70 a 87 %. Il manque "
            "des partants, ou une cote est mal relevee (un 5,2 lu 52 suffit)"
        )
    if total > OVERROUND_MAX:
        return (
            f"marche incoherent : les cotes impliquent un taux de retour de "
            f"{100 / total:.0f} %, trop bas meme pour le PMU. Cotes de paris "
            "differents melangees, ou rapports pris pour des cotes"
        )
    return None


def cotes_course(course: Course) -> Dict[int, float]:
    """Recupere la meilleure cote disponible pour chaque partant."""
    cotes: Dict[int, float] = {}
    for p in course.partants_courants:
        cote = p.cote or p.cote_reference
        if cote and cote > 1.0:
            cotes[p.numero] = float(cote)
    return cotes


def probabilites_marche(
    course: Course, params: Optional[MarketParams] = None
) -> Dict[int, float]:
    """Probabilites de victoire implicites du marche, prelevement retire."""
    params = params or MarketParams()
    return retirer_le_prelevement(cotes_course(course), tau=params.tau)


def melange_log_lineaire(
    modele: Dict[int, float], marche: Dict[int, float], poids_modele: float
) -> Dict[int, float]:
    """Combine deux jeux de probabilites : p ~ p_modele^w * p_marche^(1-w).

    Le melange log-lineaire (et non arithmetique) est celui qui convient a des
    probabilites de course : il preserve les rapports de vraisemblance et ne
    laisse pas une source seule ressusciter un cheval que l'autre a elimine.
    """
    if not marche:
        return dict(modele)
    if not modele:
        return dict(marche)
    numeros = set(modele) | set(marche)
    epsilon = 1e-6
    bruts = {}
    for n in numeros:
        pm = max(modele.get(n, epsilon), epsilon)
        pk = max(marche.get(n, epsilon), epsilon)
        bruts[n] = (pm ** poids_modele) * (pk ** (1.0 - poids_modele))
    total = sum(bruts.values())
    return {n: v / total for n, v in bruts.items()} if total else {}


def esperance(probabilite: float, cote: Optional[float]) -> Optional[float]:
    """Esperance de gain par euro mise (EV). 0.15 = +15 % a long terme."""
    if not cote or cote <= 1.0:
        return None
    return probabilite * cote - 1.0


def mise_kelly(
    probabilite: float,
    cote: float,
    bankroll: float,
    fraction: float = 0.25,
    plafond_pct: float = 0.05,
    mise_min: float = 1.0,
) -> float:
    """Mise conseillee, Kelly fractionnaire plafonne.

    Kelly complet est trop volatil sur des paris a faible frequence de gain :
    on n'en joue qu'une fraction, et on plafonne l'exposition par pari.
    """
    b = cote - 1.0
    if b <= 0:
        return 0.0
    edge = probabilite * cote - 1.0
    if edge <= 0:
        return 0.0
    kelly = edge / b
    mise = bankroll * kelly * fraction
    mise = min(mise, bankroll * plafond_pct)
    if mise < mise_min:
        return 0.0
    return round(mise, 2)


def tendance_cote(partant: Partant) -> Optional[str]:
    """Compare la cote directe a la cote de reference du matin.

    Un cheval qui baisse fortement est soutenu par de l'argent informe :
    c'est un signal a part entiere, independant du papier.
    """
    if not partant.cote or not partant.cote_reference:
        return None
    variation = (partant.cote - partant.cote_reference) / partant.cote_reference
    if variation <= -0.20:
        return "forte baisse"
    if variation <= -0.08:
        return "baisse"
    if variation >= 0.25:
        return "forte hausse"
    if variation >= 0.10:
        return "hausse"
    return "stable"
