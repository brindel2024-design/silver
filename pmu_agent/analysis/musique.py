"""Lecture de la musique (la chaine de performances d'un cheval).

Exemples de musiques reelles :
    trot   : "1a 2a Da 3a 0a (24) 5a 1m"
    plat   : "3p 1p 5p (24) 2p"
    obstacle: "1h 4s Tc 2h"

Convention : le token le plus a gauche est la sortie la plus recente.
Lettre finale = discipline (a attele, m monte, p plat, h haies, s steeple,
c cross, o autre). Le reste = resultat : un chiffre (place), 0 (non classe
dans les 10), ou un code d'incident.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional

DISCIPLINES = {
    "a": "ATTELE",
    "m": "MONTE",
    "p": "PLAT",
    "h": "HAIES",
    "s": "STEEPLE_CHASE",
    "c": "CROSS",
    "o": "AUTRE",
}

# Codes d'incident et leur interpretation.
#   D  disqualifie (pour allure au trot) : faute, mais le cheval avait souvent
#      les moyens -> on ne le compte pas comme une contre-performance seche.
#   T  tombe, A  arrete, Rt retire, Abs absent, Np non partant : course a oublier.
INCIDENTS = {
    "D": "disqualifie",
    "DA": "disqualifie",
    "DAI": "disqualifie",
    "T": "tombe",
    "A": "arrete",
    "AR": "arrete",
    "RET": "retire",
    "R": "retrograde",
    "ABS": "absent",
    "NP": "non partant",
    "Q": "abandon",
    "DIST": "distance",
    "INT": "interrompu",
}

# Points attribues a chaque place. Une victoire vaut nettement plus qu'un
# accessit : c'est la capacite a gagner qu'on cherche a mesurer.
POINTS_PLACE = {1: 100.0, 2: 74.0, 3: 56.0, 4: 42.0, 5: 32.0, 6: 24.0, 7: 17.0, 8: 12.0, 9: 8.0}
POINTS_NON_CLASSE = 3.0
POINTS_DISQUALIFIE = 12.0     # sanction lourde mais non nulle
POINTS_COURSE_NULLE = None    # tombe / arrete / absent : exclu du calcul

RESULTATS = r"\d{1,2}|Dist|Abs|Ret|DAI|DA|NP|[DTARQ]"
TOKEN_RE = re.compile(rf"^(?P<res>{RESULTATS})(?P<disc>[amphsco])$", re.IGNORECASE)
# Segmentation : les musiques PMU collent parfois les tokens ("1a2a3a", "TaAa2a").
# Une classe [A-Za-z]{1,4} generique avalerait deux tokens d'un coup, d'ou
# l'enumeration explicite des codes de resultat.
SEGMENT_RE = re.compile(rf"\(\d{{2,4}}\)|(?:{RESULTATS})[amphsco]", re.IGNORECASE)
ANNEE_RE = re.compile(r"^\((\d{2,4})\)$")


@dataclass
class Performance:
    """Une ligne de musique."""

    place: Optional[int]        # 1..9, 0 = non classe, None = incident
    incident: Optional[str]     # code normalise ('D', 'T', ...) ou None
    discipline: str
    annee: Optional[int] = None
    brut: str = ""

    @property
    def gagnee(self) -> bool:
        return self.place == 1

    @property
    def placee(self) -> bool:
        return self.place is not None and 1 <= self.place <= 3

    @property
    def exploitable(self) -> bool:
        """Une course tombee/arretee/absente n'informe pas sur la valeur."""
        return self.incident not in {"T", "A", "RET", "ABS", "NP", "INT"}

    def points(self) -> Optional[float]:
        if not self.exploitable:
            return POINTS_COURSE_NULLE
        if self.incident in {"D", "DA", "DAI", "R", "Q", "DIST"}:
            return POINTS_DISQUALIFIE
        if self.place is None:
            return None
        if self.place == 0:
            return POINTS_NON_CLASSE
        return POINTS_PLACE.get(self.place, POINTS_NON_CLASSE)


def parse_musique(musique: str) -> List[Performance]:
    """Decoupe une musique en performances, de la plus recente a la plus ancienne."""
    if not musique:
        return []
    perfs: List[Performance] = []
    annee_courante: Optional[int] = None
    tokens = SEGMENT_RE.findall(musique.replace(" ", ""))
    for tok in tokens:
        an = ANNEE_RE.match(tok)
        if an:
            val = int(an.group(1))
            annee_courante = 2000 + val if val < 100 else val
            continue
        m = TOKEN_RE.match(tok)
        if not m:
            continue
        res = m.group("res").upper()
        disc = DISCIPLINES.get(m.group("disc").lower(), "AUTRE")
        if res.isdigit():
            perfs.append(
                Performance(place=int(res), incident=None, discipline=disc, annee=annee_courante, brut=tok)
            )
        else:
            code = "D" if res.startswith("D") and res not in {"DIST"} else res
            perfs.append(
                Performance(place=None, incident=code, discipline=disc, annee=annee_courante, brut=tok)
            )
    return perfs


def analyse_musique(
    musique: str,
    discipline_cible: Optional[str] = None,
    decroissance: float = 0.82,
    profondeur: int = 8,
) -> Dict[str, Optional[float]]:
    """Resume chiffre d'une musique.

    Args:
        discipline_cible: discipline de la course du jour. Les performances
            realisees dans la meme discipline pesent davantage (un trotteur
            brillant au monte n'est pas forcement le meme cheval a l'attele).
        decroissance: facteur de ponderation par recence (0.82 => la 5e sortie
            pese ~45 % de la derniere).
        profondeur: nombre de sorties prises en compte.

    Returns:
        forme (0-100), regularite, taux_victoire, disqualifications, sorties.
    """
    perfs = parse_musique(musique)[:profondeur]
    if not perfs:
        return {
            "forme": None,
            "regularite": None,
            "taux_victoire": None,
            "disqualifications": 0.0,
            "sorties": 0.0,
            "derniere": None,
        }

    total_points = 0.0
    total_poids = 0.0
    exploitables = 0
    placees = 0
    victoires = 0
    disqualifications = 0

    for i, perf in enumerate(perfs):
        pts = perf.points()
        if pts is None:
            continue
        poids = decroissance ** i
        if discipline_cible and perf.discipline == discipline_cible:
            poids *= 1.25
        elif discipline_cible and _famille(perf.discipline) != _famille(discipline_cible):
            poids *= 0.6      # trot vs galop : peu transposable
        total_points += pts * poids
        total_poids += poids
        exploitables += 1
        if perf.placee:
            placees += 1
        if perf.gagnee:
            victoires += 1
        if perf.incident in {"D", "DA", "DAI", "R", "Q", "DIST"}:
            disqualifications += 1

    if total_poids == 0:
        return {
            "forme": None,
            "regularite": None,
            "taux_victoire": None,
            "disqualifications": 0.0,
            "sorties": float(len(perfs)),
            "derniere": None,
        }

    derniere = perfs[0].points()
    return {
        "forme": total_points / total_poids,
        "regularite": placees / exploitables if exploitables else None,
        "taux_victoire": victoires / exploitables if exploitables else None,
        "disqualifications": float(disqualifications),
        "sorties": float(len(perfs)),
        "derniere": derniere,
    }


def _famille(discipline: str) -> str:
    if discipline in {"ATTELE", "MONTE"}:
        return "TROT"
    if discipline in {"HAIES", "STEEPLE_CHASE", "CROSS"}:
        return "OBSTACLE"
    if discipline == "PLAT":
        return "PLAT"
    return "AUTRE"


def musique_lisible(musique: str, profondeur: int = 6) -> str:
    """Rend la musique en clair, pour les commentaires."""
    perfs = parse_musique(musique)[:profondeur]
    if not perfs:
        return "aucune reference"
    morceaux = []
    for p in perfs:
        if p.incident:
            morceaux.append(INCIDENTS.get(p.incident, p.incident).lower())
        elif p.place == 0:
            morceaux.append("non classe")
        elif p.place == 1:
            morceaux.append("1er")
        else:
            morceaux.append(f"{p.place}e")
    return ", ".join(morceaux)
