"""Confrontation des tickets a l'arrivee reelle (gains effectifs)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..models import Arrivee, Course, Rapport
from .tickets import Ticket, _predicat

# Correspondance entre nos types de paris et les libelles de rapports du PMU.
ALIAS_PARIS = {
    "SIMPLE_GAGNANT": ("SIMPLE_GAGNANT", "E_SIMPLE_GAGNANT"),
    "SIMPLE_PLACE": ("SIMPLE_PLACE", "E_SIMPLE_PLACE"),
    "COUPLE_GAGNANT": ("COUPLE_GAGNANT", "E_COUPLE_GAGNANT", "COUPLE"),
    "COUPLE_PLACE": ("COUPLE_PLACE", "E_COUPLE_PLACE"),
    "COUPLE_ORDRE": ("COUPLE_ORDRE", "E_COUPLE_ORDRE"),
    "TRIO": ("TRIO", "E_TRIO"),
    "TIERCE": ("TIERCE", "E_TIERCE"),
    "QUARTE_PLUS": ("QUARTE_PLUS", "E_QUARTE_PLUS", "QUARTE"),
    "QUINTE_PLUS": ("QUINTE_PLUS", "E_QUINTE_PLUS", "QUINTE"),
    "DEUX_SUR_QUATRE": ("DEUX_SUR_QUATRE", "E_DEUX_SUR_QUATRE"),
    "MULTI": ("MULTI", "E_MULTI", "MULTI_EN_4"),
    "PICK5": ("PICK5", "E_PICK5"),
}


def _combinaison_cle(combinaison: str) -> frozenset:
    morceaux = [m for m in combinaison.replace(" ", "").split("-") if m.isdigit()]
    return frozenset(int(m) for m in morceaux)


def rapport_pour(
    arrivee: Arrivee, pari: str, combinaisons: Sequence[Tuple[int, ...]]
) -> Optional[Rapport]:
    """Retrouve le rapport officiel correspondant a un ticket gagnant."""
    alias = ALIAS_PARIS.get(pari, (pari,))
    candidats = [r for r in arrivee.rapports if r.pari.upper() in alias]
    if not candidats:
        return None
    cles = {frozenset(c) for c in combinaisons}
    for r in candidats:
        if _combinaison_cle(r.combinaison) in cles:
            return r
    # Le PMU ne publie que la combinaison gagnante : si le ticket est gagnant
    # et qu'un seul rapport existe pour ce pari, c'est celui-la.
    if len(candidats) == 1:
        return candidats[0]
    return None


def ticket_gagnant(ticket: Ticket, arrivee: Arrivee, nb_partants: int) -> bool:
    if len(arrivee.ordre) < 1:
        return False
    predicat = _predicat(ticket.pari, ticket.combinaisons, nb_partants)
    try:
        return bool(predicat(arrivee.ordre))
    except IndexError:
        return False


def evaluer_tickets(
    tickets: Sequence[Ticket], arrivee: Arrivee, course: Course
) -> Tuple[float, List[Dict[str, Any]]]:
    """Calcule les gains reels d'une liste de tickets.

    Returns:
        (gains totaux, detail par ticket)
    """
    nb_partants = len(course.partants_courants) or len(course.partants)
    gains = 0.0
    details: List[Dict[str, Any]] = []
    for t in tickets:
        gagnant = ticket_gagnant(t, arrivee, nb_partants)
        gain = 0.0
        rapport = None
        if gagnant:
            rapport = rapport_pour(arrivee, t.pari, t.combinaisons)
            if rapport:
                base = rapport.mise_base or 1.0
                gain = rapport.dividende * (t.mise_unitaire / base)
            elif t.pari == "SIMPLE_GAGNANT":
                # Repli sur la cote connue au depart.
                partant = next(
                    (p for p in course.partants if p.numero == t.combinaisons[0][0]), None
                )
                if partant and partant.cote:
                    gain = partant.cote * t.mise_unitaire
        gains += gain
        details.append(
            {
                "ticket": f"{t.nom} {t.libelle}",
                "pari": t.pari,
                "cout": t.cout,
                "gagnant": gagnant,
                "gain": round(gain, 2),
                "rapport": rapport.dividende if rapport else None,
            }
        )
    return round(gains, 2), details
