"""Construction des tickets de jeu et chiffrage du cout / des chances.

Chaque ticket est evalue sur les ordres d'arrivee simules : la probabilite
affichee est la part des simulations ou le ticket est gagnant, combinaisons
multiples comprises. Aucune formule approchee, donc pas d'hypothese
d'independance entre les places.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from ..analysis.scoring import Evaluation, NotePartant
from ..analysis.market import mise_kelly
from ..config import StakingParams

# Mises de base PMU (en euros) et taille des combinaisons.
PARIS_SPEC: Dict[str, Dict[str, object]] = {
    "SIMPLE_GAGNANT": {"mise": 1.5, "taille": 1, "nom": "Simple Gagnant"},
    "SIMPLE_PLACE": {"mise": 1.5, "taille": 1, "nom": "Simple Place"},
    "COUPLE_GAGNANT": {"mise": 1.5, "taille": 2, "nom": "Couple Gagnant"},
    "COUPLE_PLACE": {"mise": 1.5, "taille": 2, "nom": "Couple Place"},
    "COUPLE_ORDRE": {"mise": 1.5, "taille": 2, "nom": "Couple Ordre"},
    "TRIO": {"mise": 1.0, "taille": 3, "nom": "Trio"},
    "TIERCE": {"mise": 1.0, "taille": 3, "nom": "Tierce"},
    "QUARTE_PLUS": {"mise": 1.3, "taille": 4, "nom": "Quarte+"},
    "QUINTE_PLUS": {"mise": 2.0, "taille": 5, "nom": "Quinte+"},
    "DEUX_SUR_QUATRE": {"mise": 3.0, "taille": 2, "nom": "2 sur 4"},
    "MULTI": {"mise": {4: 3.0, 5: 15.0, 6: 45.0, 7: 105.0}, "nom": "Multi"},
    "PICK5": {"mise": 1.0, "taille": 5, "nom": "Pick 5"},
}


@dataclass
class Ticket:
    pari: str
    libelle: str
    combinaisons: List[Tuple[int, ...]]
    mise_unitaire: float
    cout: float
    probabilite: float
    commentaire: str = ""
    rapport_seuil: Optional[float] = None
    """Rapport minimal pour que le ticket soit rentable a long terme."""

    @property
    def nom(self) -> str:
        return str(PARIS_SPEC.get(self.pari, {}).get("nom", self.pari))

    def rendu(self) -> str:
        if len(self.combinaisons) == 1:
            combi = " - ".join(str(n) for n in self.combinaisons[0])
        else:
            chevaux = sorted({n for c in self.combinaisons for n in c})
            combi = " - ".join(str(n) for n in chevaux)
        return combi


# --------------------------------------------------------------- predicats


def _top(ordre: Sequence[int], k: int) -> set:
    return set(ordre[:k])


def _predicat(pari: str, combinaisons: List[Tuple[int, ...]], nb_partants: int) -> Callable:
    """Condition de gain d'un ticket, evaluee sur un ordre d'arrivee simule."""
    ensembles = [frozenset(c) for c in combinaisons]
    premiers = [c[0] for c in combinaisons]

    if pari == "SIMPLE_GAGNANT":
        cibles = set(premiers)
        return lambda o: o[0] in cibles
    if pari == "SIMPLE_PLACE":
        k = 2 if nb_partants < 8 else 3
        cibles = set(premiers)
        return lambda o: bool(cibles & _top(o, k))
    if pari == "COUPLE_GAGNANT":
        return lambda o: any(e <= _top(o, 2) for e in ensembles)
    if pari == "COUPLE_ORDRE":
        couples = {(c[0], c[1]) for c in combinaisons}
        return lambda o: (o[0], o[1]) in couples
    if pari == "COUPLE_PLACE":
        k = 2 if nb_partants < 8 else 3
        return lambda o: any(e <= _top(o, k) for e in ensembles)
    if pari in {"TRIO", "TIERCE"}:
        return lambda o: frozenset(o[:3]) in ensembles
    if pari == "QUARTE_PLUS":
        return lambda o: frozenset(o[:4]) in ensembles
    if pari in {"QUINTE_PLUS", "PICK5"}:
        return lambda o: frozenset(o[:5]) in ensembles
    if pari == "DEUX_SUR_QUATRE":
        return lambda o: any(e <= _top(o, 4) for e in ensembles)
    if pari == "MULTI":
        # Le Multi est gagnant "en 4" quand les 4 premiers sont dans la selection.
        selection = ensembles[0]
        return lambda o: _top(o, 4) <= selection
    return lambda o: False


def _mise_unitaire(pari: str, taille_selection: int = 0) -> float:
    spec = PARIS_SPEC.get(pari, {})
    mise = spec.get("mise", 1.0)
    if isinstance(mise, dict):
        return float(mise.get(taille_selection, max(mise.values())))
    return float(mise)


def construire_ticket(
    pari: str,
    combinaisons: Iterable[Tuple[int, ...]],
    evaluation: Evaluation,
    commentaire: str = "",
    libelle: Optional[str] = None,
) -> Optional[Ticket]:
    """Chiffre un ticket : cout, probabilite de reussite, rapport d'equilibre."""
    combis = [tuple(c) for c in combinaisons]
    if not combis:
        return None
    nb_partants = len(evaluation.course.partants_courants)
    if pari == "MULTI":
        taille = len(set(combis[0]))
        mise_u = _mise_unitaire(pari, taille)
        cout = mise_u
        nb_combis = 1
    else:
        mise_u = _mise_unitaire(pari)
        nb_combis = len(combis)
        cout = mise_u * nb_combis

    proba = evaluation.simulation.frequence(_predicat(pari, combis, nb_partants))
    seuil = (cout / proba) if proba > 0 else None

    if libelle is None:
        chevaux = sorted({n for c in combis for n in c})
        libelle = " - ".join(str(n) for n in chevaux)
        if nb_combis > 1:
            libelle += f" ({nb_combis} combinaisons)"

    return Ticket(
        pari=pari,
        libelle=libelle,
        combinaisons=combis,
        mise_unitaire=round(mise_u, 2),
        cout=round(cout, 2),
        probabilite=proba,
        commentaire=commentaire,
        rapport_seuil=round(seuil, 2) if seuil else None,
    )


# ------------------------------------------------------- generation par pari


def normaliser_pari(code: object) -> str:
    """'E_QUINTE_PLUS' -> 'QUINTE_PLUS'.

    Le prefixe 'E_' de l'API ne doit etre retire qu'en tete : un replace
    global transformerait 'E_SIMPLE_GAGNANT' en 'SIMPLGAGNANT'.
    """
    texte = str(code or "").upper()
    return texte[2:] if texte.startswith("E_") else texte


def paris_disponibles(course) -> set:
    """Paris reellement ouverts sur une course (d'apres le programme)."""
    return {normaliser_pari(p) for p in (course.paris or []) if p}


def _paris_disponibles(evaluation: Evaluation) -> set:
    return paris_disponibles(evaluation.course)


def cote_place_estimee(cote_gagnant: Optional[float], nb_partants: int) -> Optional[float]:
    """Estimation de la cote placee a partir de la cote gagnante.

    Regle d'atelier utilisee par les parieurs : la cote placee vaut environ
    1 + (cote - 1) x k, avec k ~ 0.30 quand trois chevaux sont payes et
    k ~ 0.45 quand il n'y en a que deux.
    """
    if not cote_gagnant or cote_gagnant <= 1:
        return None
    k = 0.45 if nb_partants < 8 else 0.30
    return round(1.0 + (cote_gagnant - 1.0) * k, 2)


def construire_tickets(
    evaluation: Evaluation,
    selection: List[NotePartant],
    coup_de_coeur: Optional[NotePartant] = None,
    staking: Optional[StakingParams] = None,
    budget: Optional[float] = None,
) -> List[Ticket]:
    """Propose une batterie de tickets coherente avec la selection.

    La logique est celle d'un joueur discipline : un pari sec sur la meilleure
    chance quand le marche la sous-estime, des paris de rendement (couple
    place, trio) sur le noyau dur, et un champ elargi sur les paris a grosse
    cote ou l'ecart de gain justifie de couvrir plus large.
    """
    staking = staking or StakingParams()
    dispo = _paris_disponibles(evaluation)
    nb_partants = len(evaluation.course.partants_courants)
    tickets: List[Ticket] = []

    if not selection:
        return tickets

    numeros = [n.numero for n in selection]
    base = selection[0]

    def ouvert(pari: str) -> bool:
        # Sans liste de paris dans le programme, on ne bride pas les propositions.
        return not dispo or pari in dispo

    # 1. Simple gagnant : uniquement quand le modele voit de la valeur.
    if ouvert("SIMPLE_GAGNANT"):
        meilleur = max(
            (n for n in selection if n.cote and n.ev is not None),
            key=lambda n: n.ev,
            default=None,
        )
        if meilleur is not None and meilleur.ev is not None and meilleur.ev > 0:
            mise = mise_kelly(
                meilleur.p_finale,
                meilleur.cote,
                staking.bankroll,
                staking.kelly_fraction,
                staking.mise_max_pct,
                staking.mise_min,
            )
            if mise > 0:
                t = construire_ticket(
                    "SIMPLE_GAGNANT",
                    [(meilleur.numero,)],
                    evaluation,
                    commentaire=(
                        f"cote {meilleur.cote:.1f} pour une chance estimee a "
                        f"{meilleur.p_finale * 100:.0f} % : esperance +{meilleur.ev * 100:.0f} %"
                    ),
                )
                if t:
                    t.cout = mise
                    t.mise_unitaire = mise
                    tickets.append(t)

    # 2. Simple place : le filet de securite sur la base ou le coup de coeur.
    if ouvert("SIMPLE_PLACE"):
        cible = coup_de_coeur or base
        cote_p = cote_place_estimee(cible.cote, nb_partants)
        t = construire_ticket(
            "SIMPLE_PLACE",
            [(cible.numero,)],
            evaluation,
            commentaire=(
                f"{cible.p_place * 100:.0f} % de chances d'etre place"
                + (f", cote placee estimee {cote_p:.2f}" if cote_p else "")
            ),
        )
        if t:
            tickets.append(t)

    # 3. Couple place : deux chevaux du noyau dur.
    if ouvert("COUPLE_PLACE") and nb_partants >= 6 and len(selection) >= 3:
        noyau = selection[:3]
        combis = [tuple(sorted(c)) for c in combinations([n.numero for n in noyau], 2)]
        t = construire_ticket(
            "COUPLE_PLACE",
            combis,
            evaluation,
            commentaire="les trois meilleures chances associees deux a deux",
        )
        if t:
            tickets.append(t)

    # 3 bis. Couple gagnant : les deux premiers, dans n'importe quel ordre.
    # Rapport bien plus eleve que le couple place, pour une frequence bien
    # plus basse : on ne l'elargit pas au-dela de trois chevaux, sinon le cout
    # mange le gain.
    if ouvert("COUPLE_GAGNANT") and nb_partants >= 5 and len(selection) >= 2:
        noyau = [n.numero for n in selection[:3]]
        sec = tuple(sorted(noyau[:2]))
        combis = [tuple(sorted(c)) for c in combinations(noyau, 2)]
        ticket_sec = construire_ticket("COUPLE_GAGNANT", [sec], evaluation)
        t = construire_ticket(
            "COUPLE_GAGNANT",
            combis,
            evaluation,
            commentaire=(
                "les trois premieres chances associees deux a deux ; en sec, "
                f"{sec[0]} - {sec[1]}"
                + (
                    f" ({ticket_sec.probabilite * 100:.1f} % pour "
                    f"{ticket_sec.cout:.2f} EUR)"
                    if ticket_sec
                    else ""
                )
            ),
        )
        if t:
            tickets.append(t)

    # 4. Trio : base obligatoire, champ sur les suivants.
    if ouvert("TRIO") and nb_partants >= 8 and len(selection) >= 4:
        champ = [n.numero for n in selection[1:5]]
        combis = [
            tuple(sorted((base.numero,) + c)) for c in combinations(champ, 2)
        ]
        t = construire_ticket(
            "TRIO",
            combis,
            evaluation,
            commentaire=f"{base.numero} en base, champ sur {', '.join(str(c) for c in champ)}",
            libelle=f"{base.numero} + champ {' - '.join(str(c) for c in champ)}",
        )
        if t:
            tickets.append(t)

    # 5. Tierce / Quarte+ / Quinte+ : champ reduit sur la selection.
    plan_ordre = [
        ("TIERCE", 3, 5),
        ("QUARTE_PLUS", 4, 6),
        ("QUINTE_PLUS", 5, 7),
        ("PICK5", 5, 7),
    ]
    for pari, taille, largeur in plan_ordre:
        if not ouvert(pari) or nb_partants < taille + 3 or len(selection) < taille:
            continue
        retenus = numeros[: min(largeur, len(numeros))]
        combis = [tuple(c) for c in combinations(retenus, taille)]
        if not combis:
            continue
        ordre_conseille = " - ".join(str(n) for n in numeros[:taille])
        t = construire_ticket(
            pari,
            combis,
            evaluation,
            commentaire=(
                f"champ reduit de {len(retenus)} chevaux ; ordre conseille : {ordre_conseille}"
            ),
            libelle=f"{' - '.join(str(n) for n in retenus)} ({len(combis)} combinaisons)",
        )
        if t:
            tickets.append(t)

    # 6. 2 sur 4 : le pari le plus regulier des grands champs.
    if ouvert("DEUX_SUR_QUATRE") and nb_partants >= 12 and len(selection) >= 3:
        retenus = numeros[:4]
        combis = [tuple(sorted(c)) for c in combinations(retenus, 2)]
        t = construire_ticket(
            "DEUX_SUR_QUATRE",
            combis,
            evaluation,
            commentaire="deux de nos quatre premieres chances dans les quatre premiers",
        )
        if t:
            tickets.append(t)

    # 7. Multi : on prend la largeur qui offre le meilleur rapport cout / chance.
    if ouvert("MULTI") and nb_partants >= 12 and len(selection) >= 4:
        candidats = []
        for taille in (4, 5, 6, 7):
            if len(numeros) < taille:
                break
            t = construire_ticket(
                "MULTI",
                [tuple(numeros[:taille])],
                evaluation,
                commentaire=f"Multi en {taille}",
                libelle=" - ".join(str(n) for n in numeros[:taille]),
            )
            if t and t.probabilite > 0:
                candidats.append(t)
        if candidats:
            # On garde la largeur dont le rapport d'equilibre est le plus bas.
            meilleur = min(candidats, key=lambda t: t.rapport_seuil or float("inf"))
            tickets.append(meilleur)

    if budget:
        tickets = _ajuster_au_budget(tickets, budget)
    return tickets


def _ajuster_au_budget(tickets: List[Ticket], budget: float) -> List[Ticket]:
    """Garde les tickets les plus efficients tant que le budget le permet."""
    tries = sorted(tickets, key=lambda t: (t.rapport_seuil or float("inf")))
    retenus: List[Ticket] = []
    total = 0.0
    for t in tries:
        if total + t.cout <= budget + 1e-9:
            retenus.append(t)
            total += t.cout
    ordre = {id(t): i for i, t in enumerate(tickets)}
    return sorted(retenus, key=lambda t: ordre[id(t)])


def cout_total(tickets: Sequence[Ticket]) -> float:
    return round(sum(t.cout for t in tickets), 2)
