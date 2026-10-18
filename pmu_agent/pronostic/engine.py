"""Passage de l'evaluation chiffree au pronostic redige."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from ..analysis.musique import musique_lisible
from ..analysis.market import cotes_incoherentes
from ..analysis.scoring import Evaluation, NotePartant, evaluer_course, expliquer
from ..config import DEFAULT_SETTINGS, Settings
from ..models import Course
from .tickets import Ticket, construire_tickets, cout_total

ROLES = ["base", "association", "association", "chance", "chance", "outsider", "outsider", "tocard"]

LIBELLE_DEFERRE = {
    "D4": "deferre des quatre pieds",
    "DA": "deferre des anterieurs",
    "DP": "deferre des posterieurs",
    "RA": "referre des anterieurs",
    "RP": "referre des posterieurs",
    "PA": "protege des anterieurs",
    "PP": "protege des posterieurs",
}


@dataclass
class Selection:
    note: NotePartant
    role: str
    commentaire: str

    @property
    def numero(self) -> int:
        return self.note.numero

    @property
    def nom(self) -> str:
        return self.note.nom


@dataclass
class Pronostic:
    course: Course
    evaluation: Evaluation
    selections: List[Selection]
    coup_de_coeur: Optional[Selection]
    coeur_de_valeur: bool = False
    """Vrai quand le coup de coeur est reellement sous-cote par le marche."""
    tickets: List[Ticket] = field(default_factory=list)
    value_bets: List[NotePartant] = field(default_factory=list)
    confiance: float = 0.0
    ouverture: float = 0.0
    scenario: str = ""
    avertissements: List[str] = field(default_factory=list)

    @property
    def base(self) -> Optional[Selection]:
        return self.selections[0] if self.selections else None

    @property
    def budget(self) -> float:
        return cout_total(self.tickets)

    def numeros(self) -> List[int]:
        return [s.numero for s in self.selections]


# ---------------------------------------------------------------- redaction


def _commentaire_partant(note: NotePartant, course: Course, rang: int) -> str:
    """Redige le commentaire d'un cheval a partir de ses criteres."""
    p = note.partant
    morceaux: List[str] = []

    lisible = musique_lisible(p.musique, profondeur=4)
    if lisible != "aucune reference":
        morceaux.append(f"sur ses 4 dernieres sorties : {lisible}")
    elif p.inedit:
        morceaux.append("court pour la premiere fois, aucune reference publique")

    explication = expliquer(note)
    if explication["forts"]:
        morceaux.append("atouts : " + ", ".join(a.lower() for a in explication["forts"]))
    if explication["faibles"]:
        morceaux.append("reserves : " + ", ".join(a.lower() for a in explication["faibles"]))

    if course.est_trot and p.deferre:
        morceaux.append(LIBELLE_DEFERRE.get(p.deferre, p.deferre))
    if course.est_trot and p.handicap_distance:
        morceaux.append(f"rendant {p.handicap_distance} m")
    if not course.est_trot and p.handicap_poids:
        morceaux.append(f"{p.handicap_poids:g} kg")
    if p.dernier_ecart_jours is not None and p.dernier_ecart_jours > 90:
        morceaux.append(f"rentree apres {p.dernier_ecart_jours} jours")

    if note.tendance in {"baisse", "forte baisse"}:
        morceaux.append(f"cote en {note.tendance}, le marche le soutient")
    elif note.tendance in {"hausse", "forte hausse"}:
        morceaux.append(f"cote en {note.tendance}, argent qui se detourne")

    # Une esperance flatteuse sur un cheval dont on ignore tout ne dit rien de
    # sa valeur : elle mesure notre trou de donnee, pas un avantage.
    if (
        note.ev is not None
        and note.ev > 0.15
        and rang > 0
        and note.couverture >= 0.40
    ):
        morceaux.append("paye au-dessus de sa vraie valeur")

    if not morceaux:
        return (
            "aucune reference exploitable : ni musique lisible, ni gains "
            "rapportables a un nombre de courses ; le modele ne peut ni le "
            "retenir ni l'ecarter"
        )
    if note.couverture < 0.25:
        morceaux.append("donnees tres partielles, note peu fiable")
    return " ; ".join(morceaux)


def _entropie_normalisee(probabilites: List[float]) -> float:
    """0 = un favori ecrasant, 1 = course totalement ouverte."""
    probs = [p for p in probabilites if p > 0]
    if len(probs) < 2:
        return 0.0
    h = -sum(p * math.log(p) for p in probs)
    return h / math.log(len(probs))


def _scenario(evaluation: Evaluation, ouverture: float) -> str:
    course = evaluation.course
    nb = len(course.partants_courants)
    phrases: List[str] = []

    nature = "trot" if course.est_trot else ("obstacle" if course.est_obstacle else "plat")
    distance = f"{course.distance} m" if course.distance else "distance inconnue"
    lieu = f" a {course.hippodrome}" if course.hippodrome else ""
    if course.est_etrangere:
        lieu += f" ({course.pays.title()})"
    phrases.append(
        f"{course.libelle or course.code}{lieu} : {nb} partants, {nature}, {distance}"
    )

    if course.est_trot:
        reculs = [p.handicap_distance for p in course.partants_courants if p.handicap_distance]
        if reculs:
            phrases.append(
                f"course a echelonnement ({max(reculs)} m de recul maximum) : "
                "les chevaux de premiere ligne partent avec un avantage reel"
            )
        else:
            phrases.append("depart groupe : la place au premier tournant pesera lourd")
        deferres = [p for p in course.partants_courants if p.deferre in {"D4", "DA", "DP"}]
        if deferres:
            phrases.append(
                f"{len(deferres)} chevaux deferres, dont "
                + ", ".join(str(p.numero) for p in deferres[:6])
            )
    else:
        if course.distance and course.distance <= 1400:
            phrases.append("parcours de vitesse : la corde et la position d'entree de ligne droite sont determinantes")
        elif course.distance and course.distance >= 2400:
            phrases.append("parcours de fond : le rythme et la tenue de distance departageront")

    if ouverture < 0.55:
        phrases.append("lot desequilibre, un favori se detache nettement")
    elif ouverture < 0.80:
        phrases.append("course lisible autour d'un noyau de trois a quatre chevaux")
    else:
        phrases.append("course tres ouverte : privilegier les paris de champ aux paris secs")

    return ". ".join(phrases) + "."


def _confiance(evaluation: Evaluation, ouverture: float) -> float:
    """Indice de confiance 0-100 sur le pronostic lui-meme.

    Il baisse quand la course est ouverte, quand les donnees manquent, et
    quand le marche n'est pas encore forme (pas de cotes).
    """
    if not evaluation.notes:
        return 0.0
    top = evaluation.notes[0].p_finale
    couverture = sum(n.couverture for n in evaluation.notes) / len(evaluation.notes)
    base = 100.0 * (0.55 * min(top / 0.35, 1.0) + 0.25 * (1.0 - ouverture) + 0.20 * couverture)
    if not evaluation.a_des_cotes:
        base *= 0.80        # sans marche, le pronostic est plus fragile
    if evaluation.course.est_etrangere:
        base *= 0.90        # donnees plus pauvres, entourage moins lisible
    return round(max(0.0, min(100.0, base)), 1)


def _choisir_coup_de_coeur(
    notes: List[NotePartant],
    seuil_value: float = 0.12,
    couverture_min: float = 0.40,
) -> Tuple[Optional[NotePartant], bool]:
    """Le cheval que l'on aime plus que le marche.

    Ce n'est pas le favori : c'est la meilleure esperance de gain parmi les
    chances reelles, autrement dit un cheval dont la cote paie plus que sa
    probabilite d'arriver.

    Returns:
        (le cheval, vrai s'il s'agit d'un vrai pari de valeur). Le plus
        souvent aucun partant n'a d'esperance positive : le prelevement PMU
        suffit a rendre toute la course perdante. On designe alors le meilleur
        rapport chance / cote, en le disant clairement.
    """
    # Si personne n'est suffisamment documente, il n'y a pas de coup de coeur :
    # designer quand meme un cheval reviendrait a tirer au sort.
    if notes and not any(n.couverture >= couverture_min for n in notes):
        return None, False

    candidats = [
        n for n in notes[:8]
        if n.cote
        and n.ev is not None
        and n.p_finale >= 0.05
        and n.cote >= 3.5
        and n.couverture >= couverture_min
    ]
    valeur = [n for n in candidats if (n.ev or 0) >= seuil_value]
    if valeur:
        # Esperance ponderee par la chance : entre deux paris de valeur, on
        # prefere celui qui a le plus de chances de se realiser.
        return max(valeur, key=lambda n: (n.ev or 0) * math.sqrt(n.p_finale)), True
    if candidats:
        # Toutes les esperances sont negatives : ponderer par la chance
        # inverserait le classement. On prend la moins mauvaise, telle quelle.
        return max(candidats, key=lambda n: n.ev or 0), False
    avec_ecart = [n for n in notes[:6] if n.ecart_marche is not None]
    if avec_ecart:
        return max(avec_ecart, key=lambda n: n.ecart_marche or 0), False
    if len(notes) > 1:
        return notes[1], False
    return (notes[0] if notes else None), False


def _avertissements(evaluation: Evaluation) -> List[str]:
    messages: List[str] = []
    course = evaluation.course
    nb = len(course.partants_courants)
    if nb < 6:
        messages.append(f"petit champ ({nb} partants) : les rapports seront faibles")
    if not evaluation.a_des_cotes:
        messages.append(
            "aucune cote disponible : pronostic etabli sur le papier seul, "
            "a reverifier apres formation du marche"
        )
    manquants = [k for k, v in evaluation.couverture.items() if v < 0.25]
    if len(manquants) >= 5:
        messages.append(
            "donnees partielles sur cette course (" + ", ".join(manquants[:5]) + ")"
        )
    reglage = evaluation.settings.market
    if (
        evaluation.a_des_cotes
        and evaluation.poids_modele_effectif < reglage.poids_modele * 0.6
    ):
        messages.append(
            "trop peu de donnees pour que l'analyse apporte quelque chose : "
            f"le modele ne pese plus que {evaluation.poids_modele_effectif * 100:.0f} % "
            f"face au marche (contre {reglage.poids_modele * 100:.0f} % normalement). "
            "Ce classement est celui des cotes, pas un pronostic"
        )

    incoherence = cotes_incoherentes(course)
    if incoherence:
        messages.append(incoherence)

    if course.est_etrangere:
        messages.append(
            f"reunion etrangere ({course.pays.title()}) : le flux PMU y est plus "
            "pauvre (ferrure, chronos et performances detaillees souvent absents) "
            "et les non-partants tardent a remonter ; pronostic a prendre avec "
            "plus de reserve qu'une course francaise"
        )

    non_partants = [p.numero for p in course.partants if p.non_partant]
    if non_partants:
        messages.append(
            "non-partants exclus du calcul : " + ", ".join(str(n) for n in non_partants)
        )
    return messages


def construire_pronostic(
    course: Course,
    settings: Optional[Settings] = None,
    historiques: Optional[Dict[int, List[Dict[str, Any]]]] = None,
    taille_selection: int = 8,
    budget: Optional[float] = None,
    evaluation: Optional[Evaluation] = None,
) -> Pronostic:
    """Analyse complete d'une course et pronostic pret a jouer."""
    settings = settings or DEFAULT_SETTINGS
    evaluation = evaluation or evaluer_course(course, settings=settings, historiques=historiques)
    if budget is None:
        budget = round(settings.staking.bankroll * settings.staking.budget_course_pct, 2)

    notes = evaluation.notes[: min(taille_selection, len(evaluation.notes))]
    ouverture = _entropie_normalisee([n.p_finale for n in evaluation.notes])

    selections: List[Selection] = []
    for i, note in enumerate(notes):
        role = ROLES[i] if i < len(ROLES) else "outsider"
        if note.cote and note.cote >= 20 and role not in {"base"}:
            role = "tocard"
        selections.append(
            Selection(note=note, role=role, commentaire=_commentaire_partant(note, course, i))
        )

    coup, coeur_de_valeur = _choisir_coup_de_coeur(
        evaluation.notes,
        seuil_value=settings.market.seuil_value,
        couverture_min=settings.market.couverture_min_valeur,
    )
    coup_selection = None
    if coup is not None:
        coup_selection = next(
            (s for s in selections if s.numero == coup.numero),
            Selection(note=coup, role="coup de coeur", commentaire=_commentaire_partant(coup, course, 1)),
        )

    value_bets = [
        n for n in evaluation.notes
        if n.ev is not None
        and n.ev >= settings.market.seuil_value
        and n.p_finale >= 0.04
        and n.couverture >= settings.market.couverture_min_valeur
    ]

    avertissements = _avertissements(evaluation)

    tickets = construire_tickets(
        evaluation,
        notes,
        coup_de_coeur=coup,
        staking=settings.staking,
        budget=budget,
    )

    if not value_bets:
        avertissements.append(
            "aucun pari de valeur sur cette course : toutes les cotes paient "
            "moins que la chance reelle, prelevement PMU compris"
        )

    return Pronostic(
        course=course,
        evaluation=evaluation,
        selections=selections,
        coup_de_coeur=coup_selection,
        coeur_de_valeur=coeur_de_valeur,
        tickets=tickets,
        value_bets=value_bets,
        confiance=_confiance(evaluation, ouverture),
        ouverture=round(ouverture, 3),
        scenario=_scenario(evaluation, ouverture),
        avertissements=avertissements,
    )
