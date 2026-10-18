"""Agent PMU : orchestration complete (donnees -> analyse -> pronostic)."""

from __future__ import annotations

import logging
from datetime import date as date_type
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .analysis.scoring import Evaluation, evaluer_course
from .api.client import PmuApiError, PmuClient
from .config import DEFAULT_SETTINGS, Settings
from .models import Arrivee, Course, Programme
from .normalize import (
    arrivee_from_json,
    participants_from_json,
    programme_from_json,
)
from .pronostic.engine import Pronostic, construire_pronostic
from .pronostic.tickets import paris_disponibles

log = logging.getLogger(__name__)


def aujourdhui() -> str:
    return date_type.today().strftime("%Y-%m-%d")


class AgentPMU:
    """Point d'entree unique : programme, analyse, pronostics, resultats."""

    def __init__(
        self,
        client: Optional[PmuClient] = None,
        settings: Optional[Settings] = None,
    ) -> None:
        self.client = client or PmuClient()
        self.settings = settings or DEFAULT_SETTINGS

    # -------------------------------------------------------------- donnees

    def programme(self, date: Optional[str] = None) -> Programme:
        date = date or aujourdhui()
        return programme_from_json(self.client.programme(date))

    def charger_course(
        self, date: str, reunion: int, course: int, avec_historique: bool = False
    ) -> Tuple[Course, Optional[Dict[int, List[Dict[str, Any]]]]]:
        """Charge une course et ses partants, prete a etre analysee."""
        programme = self.programme(date)
        objet = programme.course(reunion, course)
        if objet is None:
            raise PmuApiError(f"course R{reunion}C{course} introuvable au {date}")
        objet.partants = participants_from_json(
            self.client.participants(date, reunion, course)
        )
        historiques = None
        if avec_historique:
            historiques = self._historiques(date, reunion, course)
        return objet, historiques

    def _historiques(
        self, date: str, reunion: int, course: int
    ) -> Optional[Dict[int, List[Dict[str, Any]]]]:
        """Extrait les performances detaillees (distance et place par sortie)."""
        try:
            data = self.client.performances(date, reunion, course)
        except PmuApiError as exc:
            log.debug("performances indisponibles pour R%sC%s : %s", reunion, course, exc)
            return None
        resultat: Dict[int, List[Dict[str, Any]]] = {}
        for participant in (data or {}).get("participants", []) or []:
            numero = participant.get("numPmu")
            if numero is None:
                continue
            lignes: List[Dict[str, Any]] = []
            for ligne in participant.get("coursesCourues", []) or []:
                place = ligne.get("place")
                if isinstance(place, dict):
                    place = place.get("place")
                lignes.append(
                    {
                        "distance": ligne.get("distance"),
                        "place": place,
                        "hippodrome": (ligne.get("hippodrome") or {}).get("libelleCourt"),
                        "discipline": ligne.get("discipline"),
                        "date": ligne.get("date"),
                    }
                )
            if lignes:
                resultat[int(numero)] = lignes
        return resultat or None

    # ------------------------------------------------------------ pronostic

    def evaluer(self, course: Course, historiques=None) -> Evaluation:
        return evaluer_course(course, settings=self.settings, historiques=historiques)

    def pronostic(
        self,
        date: Optional[str] = None,
        reunion: int = 1,
        course: int = 1,
        budget: Optional[float] = None,
        avec_historique: bool = True,
        taille_selection: int = 8,
    ) -> Pronostic:
        """Pronostic complet sur une course."""
        date = date or aujourdhui()
        objet, historiques = self.charger_course(
            date, reunion, course, avec_historique=avec_historique
        )
        return construire_pronostic(
            objet,
            settings=self.settings,
            historiques=historiques,
            budget=budget,
            taille_selection=taille_selection,
        )

    def pronostics_journee(
        self,
        date: Optional[str] = None,
        reunions: Optional[Iterable[int]] = None,
        budget_par_course: Optional[float] = None,
        avec_historique: bool = False,
        alleger: bool = True,
    ) -> List[Pronostic]:
        """Analyse toutes les courses d'une journee (ou d'une selection de reunions).

        `alleger` libere les echantillons de simulation apres chaque course :
        indispensable pour tenir la memoire sur un programme de 100+ courses.
        """
        date = date or aujourdhui()
        programme = self.programme(date)
        cibles = set(reunions) if reunions else None
        pronostics: List[Pronostic] = []
        for reunion in programme.reunions:
            if cibles and reunion.numero not in cibles:
                continue
            for course in reunion.courses:
                try:
                    course.partants = participants_from_json(
                        self.client.participants(date, reunion.numero, course.numero)
                    )
                    if not course.partants_courants:
                        continue
                    historiques = (
                        self._historiques(date, reunion.numero, course.numero)
                        if avec_historique
                        else None
                    )
                    p = construire_pronostic(
                        course,
                        settings=self.settings,
                        historiques=historiques,
                        budget=budget_par_course,
                    )
                    if alleger:
                        p.evaluation.simulation.liberer()
                    pronostics.append(p)
                except PmuApiError as exc:
                    log.warning("course %s ignoree : %s", course.code, exc)
        return pronostics

    # ------------------------------------------------------------ resultats

    def resultat(
        self, date: Optional[str] = None, reunion: int = 1, course: int = 1
    ) -> Tuple[Course, Arrivee]:
        """Arrivee officielle et rapports d'une course."""
        date = date or aujourdhui()
        objet, _ = self.charger_course(date, reunion, course)
        try:
            rapports = self.client.rapports_definitifs(date, reunion, course)
        except PmuApiError as exc:
            log.debug("rapports indisponibles : %s", exc)
            rapports = []
        return objet, arrivee_from_json(objet, rapports)

    def resultats_journee(
        self, date: Optional[str] = None, reunions: Optional[Iterable[int]] = None
    ) -> List[Tuple[Course, Arrivee]]:
        date = date or aujourdhui()
        programme = self.programme(date)
        cibles = set(reunions) if reunions else None
        sorties: List[Tuple[Course, Arrivee]] = []
        for reunion in programme.reunions:
            if cibles and reunion.numero not in cibles:
                continue
            for course in reunion.courses:
                if not course.ordre_arrivee:
                    continue
                try:
                    objet, arrivee = self.resultat(date, reunion.numero, course.numero)
                    sorties.append((objet, arrivee))
                except PmuApiError as exc:
                    log.warning("resultat %s indisponible : %s", course.code, exc)
        return sorties

    # -------------------------------------------------------------- confort

    def quinte_du_jour(self, date: Optional[str] = None) -> Optional[Course]:
        """Retrouve la course support du Quinte+ (l'evenement de la journee)."""
        programme = self.programme(date or aujourdhui())
        for course in programme.toutes_les_courses():
            if "QUINTE_PLUS" in paris_disponibles(course):
                return course
        return None
