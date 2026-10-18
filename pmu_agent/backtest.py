"""Backtest : rejouer des journees passees pour mesurer le modele.

Un pronostic ne vaut que ce que vaut sa mesure. Ce module rejoue des courses
terminees (depuis le cache local ou l'API) et produit trois choses :

* la reussite brute : base gagnante, base placee, selection dans les cinq ;
* le rendement : mises engagees contre gains reels, ticket par ticket ;
* la calibration : quand le modele annonce 20 %, cela arrive-t-il 20 % du
  temps ? Un modele non calibre ne peut pas detecter de valeur.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date as date_type, datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .agent import AgentPMU
from .api.client import PmuApiError
from .models import Arrivee, Course
from .normalize import arrivee_from_json, participants_from_json
from .pronostic.engine import Pronostic, construire_pronostic
from .pronostic.tickets import paris_disponibles
from .pronostic.verification import evaluer_tickets

log = logging.getLogger(__name__)

TRANCHES = [(0.0, 0.05), (0.05, 0.10), (0.10, 0.20), (0.20, 0.35), (0.35, 1.01)]


@dataclass
class ResultatBacktest:
    courses: int = 0
    base_gagnante: int = 0
    base_placee: int = 0
    selection_dans_cinq: int = 0
    partants_dans_cinq: int = 0
    mises: float = 0.0
    gains: float = 0.0
    tickets_joues: int = 0
    tickets_gagnants: int = 0
    calibration: Dict[str, Dict[str, float]] = field(default_factory=dict)
    detail: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def taux_base_gagnante(self) -> float:
        return self.base_gagnante / self.courses if self.courses else 0.0

    @property
    def taux_base_placee(self) -> float:
        return self.base_placee / self.courses if self.courses else 0.0

    @property
    def roi(self) -> float:
        return (self.gains - self.mises) / self.mises if self.mises else 0.0

    def resume(self) -> str:
        lignes = [
            "BACKTEST",
            "=" * 60,
            f"  courses analysees        : {self.courses}",
            f"  base gagnante            : {self.base_gagnante} ({self.taux_base_gagnante * 100:.1f} %)",
            f"  base placee              : {self.base_placee} ({self.taux_base_placee * 100:.1f} %)",
        ]
        if self.partants_dans_cinq:
            lignes.append(
                f"  selection dans les cinq  : {self.selection_dans_cinq}/{self.partants_dans_cinq} "
                f"({self.selection_dans_cinq / self.partants_dans_cinq * 100:.1f} %)"
            )
        if self.mises:
            lignes += [
                f"  tickets joues / gagnants : {self.tickets_joues} / {self.tickets_gagnants}",
                f"  mises                    : {self.mises:.2f} EUR",
                f"  gains                    : {self.gains:.2f} EUR",
                f"  resultat net             : {self.gains - self.mises:+.2f} EUR (ROI {self.roi * 100:+.1f} %)",
            ]
        if self.calibration:
            lignes.append("")
            lignes.append("  CALIBRATION (probabilite annoncee vs realisee)")
            for tranche, valeurs in self.calibration.items():
                lignes.append(
                    f"    {tranche:<12} annonce {valeurs['annonce'] * 100:5.1f} % | "
                    f"realise {valeurs['realise'] * 100:5.1f} % | n={int(valeurs['effectif'])}"
                )
        return "\n".join(lignes)


def _ordre_tranche(tranche: str) -> float:
    """Trie les tranches par borne basse, et non par ordre alphabetique."""
    try:
        return float(tranche.split("-")[0])
    except ValueError:
        return 999.0


def _tranche(p: float) -> str:
    for bas, haut in TRANCHES:
        if bas <= p < haut:
            return f"{bas * 100:.0f}-{haut * 100:.0f}%"
    return "?"


def backtester(
    agent: AgentPMU,
    dates: Iterable[str],
    reunions: Optional[Iterable[int]] = None,
    quinte_seulement: bool = False,
    jouer_les_tickets: bool = True,
) -> ResultatBacktest:
    """Rejoue les journees demandees et agrege les performances."""
    resultat = ResultatBacktest()
    cumul_calibration: Dict[str, List[float]] = {}
    cumul_realise: Dict[str, List[float]] = {}
    cibles = set(reunions) if reunions else None

    for date in dates:
        try:
            programme = agent.programme(date)
        except PmuApiError as exc:
            log.warning("programme du %s indisponible : %s", date, exc)
            continue

        for reunion in programme.reunions:
            if cibles and reunion.numero not in cibles:
                continue
            for course in reunion.courses:
                if not course.ordre_arrivee:
                    continue                      # course non courue
                if quinte_seulement and "QUINTE_PLUS" not in paris_disponibles(course):
                    continue
                try:
                    course.partants = participants_from_json(
                        agent.client.participants(date, reunion.numero, course.numero)
                    )
                    rapports = agent.client.rapports_definitifs(
                        date, reunion.numero, course.numero
                    )
                except PmuApiError as exc:
                    log.debug("%s %s ignoree : %s", date, course.code, exc)
                    continue
                if not course.partants_courants:
                    continue

                arrivee = arrivee_from_json(course, rapports)
                if not arrivee.ordre:
                    continue

                pronostic = construire_pronostic(course, settings=agent.settings)
                _cumuler(
                    resultat,
                    pronostic,
                    arrivee,
                    course,
                    date,
                    cumul_calibration,
                    cumul_realise,
                    jouer_les_tickets,
                )
                pronostic.evaluation.simulation.liberer()

    resultat.calibration = {
        tranche: {
            "annonce": sum(cumul_calibration[tranche]) / len(cumul_calibration[tranche]),
            "realise": sum(cumul_realise[tranche]) / len(cumul_realise[tranche]),
            "effectif": float(len(cumul_calibration[tranche])),
        }
        for tranche in sorted(cumul_calibration, key=_ordre_tranche)
        if cumul_calibration[tranche]
    }
    return resultat


def _cumuler(
    resultat: ResultatBacktest,
    pronostic: Pronostic,
    arrivee: Arrivee,
    course: Course,
    date: str,
    cumul_calibration: Dict[str, List[float]],
    cumul_realise: Dict[str, List[float]],
    jouer_les_tickets: bool,
) -> None:
    ordre = arrivee.ordre
    resultat.courses += 1
    base = pronostic.base.numero if pronostic.base else None
    gagnante = bool(ordre) and base == ordre[0]
    placee = base in ordre[:3]
    resultat.base_gagnante += int(gagnante)
    resultat.base_placee += int(placee)

    selection = [s.numero for s in pronostic.selections]
    resultat.selection_dans_cinq += len(set(selection) & set(ordre[:5]))
    resultat.partants_dans_cinq += min(len(selection), 5)

    for note in pronostic.evaluation.notes:
        tranche = _tranche(note.p_finale)
        cumul_calibration.setdefault(tranche, []).append(note.p_finale)
        cumul_realise.setdefault(tranche, []).append(1.0 if ordre and note.numero == ordre[0] else 0.0)

    gains = 0.0
    details: List[Dict[str, Any]] = []
    if jouer_les_tickets and pronostic.tickets:
        gains, details = evaluer_tickets(pronostic.tickets, arrivee, course)
        resultat.mises += pronostic.budget
        resultat.gains += gains
        resultat.tickets_joues += len(pronostic.tickets)
        resultat.tickets_gagnants += sum(1 for d in details if d["gagnant"])

    resultat.detail.append(
        {
            "date": date,
            "course": course.code,
            "hippodrome": course.hippodrome,
            "base": base,
            "arrivee": ordre[:5],
            "base_gagnante": gagnante,
            "base_placee": placee,
            "mise": round(pronostic.budget, 2),
            "gain": round(gains, 2),
        }
    )


def derniers_jours(nombre: int, fin: Optional[str] = None) -> List[str]:
    """Liste de dates ISO, du plus ancien au plus recent."""
    dernier = datetime.strptime(fin, "%Y-%m-%d").date() if fin else date_type.today()
    return [
        (dernier - timedelta(days=i)).strftime("%Y-%m-%d")
        for i in range(nombre, 0, -1)
    ]
