"""Modele de donnees normalise (independant du format brut de l'API PMU)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

# Disciplines normalisees
TROT = {"ATTELE", "MONTE"}
GALOP_PLAT = {"PLAT"}
OBSTACLE = {"HAIES", "STEEPLE_CHASE", "CROSS"}


@dataclass
class Partant:
    """Un cheval engage dans une course."""

    numero: int
    nom: str
    age: Optional[int] = None
    sexe: Optional[str] = None
    musique: str = ""
    driver: Optional[str] = None
    entraineur: Optional[str] = None
    proprietaire: Optional[str] = None

    non_partant: bool = False
    incident: Optional[str] = None

    # Palmares
    nombre_courses: Optional[int] = None
    nombre_victoires: Optional[int] = None
    nombre_places: Optional[int] = None
    gains_carriere: Optional[float] = None      # en euros
    gains_annee: Optional[float] = None
    gains_victoires: Optional[float] = None

    # Conditions de course
    handicap_distance: Optional[int] = None     # recul en metres (trot)
    handicap_poids: Optional[float] = None      # poids en kg (galop)
    handicap_valeur: Optional[float] = None     # valeur handicap
    place_corde: Optional[int] = None
    deferre: Optional[str] = None               # DEFERRE_ANTERIEURS, DEFERRE_POSTERIEURS, DEFERRE_ANTERIEURS_POSTERIEURS
    oeilleres: Optional[str] = None
    jument_pleine: bool = False
    inedit: bool = False
    engagement: bool = False
    supplement: Optional[float] = None

    # Reference de vitesse
    reduction_km: Optional[int] = None          # en millisecondes/km (trot)
    dernier_ecart_jours: Optional[int] = None

    # Marche
    cote: Optional[float] = None                # dernier rapport direct
    cote_reference: Optional[float] = None      # rapport de reference (matin)
    favori: bool = False

    # Statistiques entourage (si fournies via --stats)
    taux_driver: Optional[float] = None
    taux_entraineur: Optional[float] = None

    raw: Dict[str, Any] = field(default_factory=dict)

    @property
    def label(self) -> str:
        return f"{self.numero}. {self.nom}"


@dataclass
class Course:
    """Une course d'une reunion."""

    reunion: int
    numero: int
    libelle: str
    discipline: str
    distance: Optional[int] = None
    partants_declares: Optional[int] = None
    heure_depart: Optional[datetime] = None
    hippodrome: str = ""
    pays: str = "FRANCE"
    categorie: Optional[str] = None
    conditions: Optional[str] = None
    montant_prix: Optional[float] = None
    corde: Optional[str] = None
    parcours: Optional[str] = None
    depart_type: Optional[str] = None           # AUTOSTART / VOLTE / etc.
    statut: Optional[str] = None
    paris: List[str] = field(default_factory=list)
    ordre_arrivee: List[List[int]] = field(default_factory=list)

    partants: List[Partant] = field(default_factory=list)
    raw: Dict[str, Any] = field(default_factory=dict)

    @property
    def code(self) -> str:
        return f"R{self.reunion}C{self.numero}"

    @property
    def est_trot(self) -> bool:
        return self.discipline in TROT

    @property
    def est_obstacle(self) -> bool:
        return self.discipline in OBSTACLE

    @property
    def est_etrangere(self) -> bool:
        """Reunion hors de France : le flux PMU y est nettement plus pauvre."""
        return (self.pays or "FRANCE").strip().upper() not in {"FRANCE", ""}

    @property
    def partants_courants(self) -> List[Partant]:
        """Partants reellement au depart (non-partants exclus)."""
        return [p for p in self.partants if not p.non_partant]


@dataclass
class Reunion:
    numero: int
    hippodrome: str
    date: str
    pays: str = "FRANCE"
    specialite: Optional[str] = None
    nature: Optional[str] = None
    courses: List[Course] = field(default_factory=list)
    raw: Dict[str, Any] = field(default_factory=dict)

    @property
    def code(self) -> str:
        return f"R{self.numero}"


@dataclass
class Programme:
    date: str
    reunions: List[Reunion] = field(default_factory=list)

    def course(self, reunion: int, course: int) -> Optional[Course]:
        for r in self.reunions:
            if r.numero == reunion:
                for c in r.courses:
                    if c.numero == course:
                        return c
        return None

    def toutes_les_courses(self) -> List[Course]:
        return [c for r in self.reunions for c in r.courses]


@dataclass
class Rapport:
    """Un rapport (dividende) pour une combinaison et un type de pari."""

    pari: str
    combinaison: str
    dividende: float           # pour 1 euro
    mise_base: float = 1.0


@dataclass
class Arrivee:
    """Resultat officiel d'une course."""

    course: str
    ordre: List[int] = field(default_factory=list)
    non_partants: List[int] = field(default_factory=list)
    rapports: List[Rapport] = field(default_factory=list)
    definitif: bool = False

    def rapport(self, pari: str, combinaison: Optional[str] = None) -> Optional[Rapport]:
        for r in self.rapports:
            if r.pari.upper() == pari.upper() and (combinaison is None or r.combinaison == combinaison):
                return r
        return None
