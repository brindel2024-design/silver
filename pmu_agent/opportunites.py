"""Detection des paris de valeur sur l'ensemble d'une journee.

Le but n'est pas de trouver "le cheval qui va gagner a grosse cote" : un 20/1
gagne environ une fois sur vingt, quoi qu'on en dise. Le but est de trouver
les chevaux que le marche paie **plus que leur chance reelle**, parce que
c'est le seul avantage exploitable face au prelevement PMU.

Un candidat doit passer quatre filtres cumulatifs :

* une cote suffisamment elevee pour que le gain paie l'attente ;
* une chance reelle, pas un billet de loterie a 2 % ;
* une esperance nettement positive, marge d'erreur du modele comprise ;
* assez de donnees pour que cette esperance veuille dire quelque chose.

Le quatrieme est le plus important : sans lui, l'agent remonte les chevaux
qu'il ne connait pas et prend son ignorance pour un avantage.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable, List, Optional

from .analysis.market import cotes_incoherentes, mise_kelly
from .config import StakingParams
from .analysis.musique import musique_lisible
from .analysis.scoring import NotePartant, expliquer
from .models import Course
from .pronostic.engine import Pronostic


@dataclass
class CriteresValeur:
    """Filtres de selection d'un pari de valeur."""

    cote_min: float = 8.0
    """En dessous, ce n'est plus une "grosse cote"."""

    cote_max: float = 60.0
    """Au-dela, la cote traduit surtout une absence de chance."""

    p_min: float = 0.05
    """Chance minimale de gagner : sous 5 %, l'esperance est trop instable."""

    ev_min: float = 0.20
    """Esperance minimale. Volontairement plus exigeante que le seuil general
    (0.12) : sur une grosse cote, une petite erreur de probabilite deplace
    beaucoup l'esperance, il faut donc une marge."""

    couverture_min: float = 0.45
    """Part de criteres renseignes exigee sur le cheval."""

    confiance_min: float = 25.0
    """Confiance minimale du pronostic de la course."""

    limite: int = 20


@dataclass
class Opportunite:
    """Un cheval a grosse cote que le modele juge sous-estime."""

    course: Course
    note: NotePartant
    motifs: List[str] = field(default_factory=list)
    confiance_course: float = 0.0

    @property
    def score(self) -> float:
        """Esperance ponderee par la chance de se realiser.

        Entre +40 % sur un cheval a 6 % et +25 % sur un cheval a 15 %, le
        second vaut mieux : son esperance est plus sure.
        """
        return (self.note.ev or 0.0) * math.sqrt(max(self.note.p_finale, 0.0))

    def mise_conseillee(self, staking: Optional[StakingParams] = None) -> float:
        """Mise en Kelly fractionnaire, 0 si elle tombe sous le minimum PMU."""
        staking = staking or StakingParams()
        if not self.note.cote:
            return 0.0
        return mise_kelly(
            self.note.p_finale,
            self.note.cote,
            staking.bankroll,
            staking.kelly_fraction,
            staking.mise_max_pct,
            staking.mise_min,
        )

    def bankroll_necessaire(self, staking: Optional[StakingParams] = None) -> Optional[float]:
        """Bankroll a partir de laquelle ce pari se joue a la bonne taille.

        Sur une grosse cote, la fraction de Kelly est minuscule : miser le
        minimum PMU revient souvent a sur-miser plusieurs fois la taille
        optimale. Mieux vaut annoncer le capital que le pari suppose que
        laisser croire qu'il est jouable a 1,50 EUR.
        """
        staking = staking or StakingParams()
        if not self.note.cote or self.note.cote <= 1:
            return None
        b = self.note.cote - 1.0
        edge = self.note.p_finale * self.note.cote - 1.0
        if edge <= 0:
            return None
        kelly = (edge / b) * staking.kelly_fraction
        if kelly <= 0:
            return None
        return round(staking.mise_min / kelly, 0)


def _motifs(note: NotePartant, course: Course) -> List[str]:
    """Pourquoi le modele aime ce cheval plus que le marche."""
    motifs: List[str] = []
    explication = expliquer(note, limite=2)
    if explication["forts"]:
        motifs.extend(a.lower() for a in explication["forts"])

    lisible = musique_lisible(note.partant.musique, profondeur=3)
    if lisible != "aucune reference":
        motifs.append(f"derniere sorties : {lisible}")
    if course.est_trot and note.partant.deferre in {"D4", "DA", "DP"}:
        motifs.append("deferre")
    if note.tendance in {"baisse", "forte baisse"}:
        motifs.append(f"cote en {note.tendance}")
    return motifs


def detecter(
    pronostics: Iterable[Pronostic],
    criteres: Optional[CriteresValeur] = None,
) -> List[Opportunite]:
    """Extrait les paris de valeur d'une liste de pronostics deja calcules."""
    criteres = criteres or CriteresValeur()
    trouvees: List[Opportunite] = []

    for pronostic in pronostics:
        course = pronostic.course
        # Un marche incoherent rend toute esperance illisible.
        if cotes_incoherentes(course):
            continue
        if pronostic.confiance < criteres.confiance_min:
            continue
        # Si le modele s'est efface faute de donnees, ses ecarts au marche ne
        # sont pas des opinions : ce sont des trous.
        reglage = pronostic.evaluation.settings.market
        if pronostic.evaluation.poids_modele_effectif < reglage.poids_modele * 0.6:
            continue

        for note in pronostic.evaluation.notes:
            if not note.cote or note.ev is None:
                continue
            if not (criteres.cote_min <= note.cote <= criteres.cote_max):
                continue
            if note.p_finale < criteres.p_min:
                continue
            if note.ev < criteres.ev_min:
                continue
            if note.couverture < criteres.couverture_min:
                continue
            trouvees.append(
                Opportunite(
                    course=course,
                    note=note,
                    motifs=_motifs(note, course),
                    confiance_course=pronostic.confiance,
                )
            )

    trouvees.sort(key=lambda o: o.score, reverse=True)
    return trouvees[: criteres.limite]


def scanner_journee(
    agent,
    date: Optional[str] = None,
    reunions: Optional[Iterable[int]] = None,
    criteres: Optional[CriteresValeur] = None,
    a_venir: bool = True,
    maintenant: Optional[datetime] = None,
) -> List[Opportunite]:
    """Analyse toutes les courses du jour et en extrait les paris de valeur.

    Args:
        a_venir: ne garder que les courses qui n'ont pas encore ete courues.
            Une opportunite sur une course terminee n'en est pas une.
    """
    pronostics = agent.pronostics_journee(date=date, reunions=reunions)
    if a_venir:
        instant = maintenant or datetime.now(timezone.utc)
        pronostics = [
            p for p in pronostics
            if not p.course.ordre_arrivee
            and (p.course.heure_depart is None or p.course.heure_depart > instant)
        ]
    return detecter(pronostics, criteres)


def rendre_opportunites(
    opportunites: List[Opportunite],
    format: str = "texte",
    date: str = "",
    staking: Optional[StakingParams] = None,
) -> str:
    """Mise en forme du tableau des opportunites."""
    staking = staking or StakingParams()
    if format == "json":
        import json

        return json.dumps(
            [
                {
                    "course": o.course.code,
                    "hippodrome": o.course.hippodrome,
                    "heure": o.course.heure_depart.strftime("%H:%M") if o.course.heure_depart else None,
                    "numero": o.note.numero,
                    "cheval": o.note.nom,
                    "cote": o.note.cote,
                    "p_modele": round(o.note.p_modele, 4),
                    "p_marche": round(o.note.p_marche, 4) if o.note.p_marche is not None else None,
                    "p_finale": round(o.note.p_finale, 4),
                    "p_place": round(o.note.p_place, 4),
                    "ev": round(o.note.ev, 4) if o.note.ev is not None else None,
                    "score": round(o.score, 4),
                    "mise_conseillee": o.mise_conseillee(staking),
                    "bankroll_necessaire": o.bankroll_necessaire(staking),
                    "confiance_course": o.confiance_course,
                    "motifs": o.motifs,
                }
                for o in opportunites
            ],
            ensure_ascii=False,
            indent=2,
        )

    if not opportunites:
        return (
            "Aucun pari de valeur detecte sur cette journee.\n"
            "C'est le resultat le plus frequent : le prelevement PMU suffit a\n"
            "rendre la quasi-totalite des courses perdantes en esperance.\n"
            "Assouplir --cote-min ou --ev-min ne cree pas de valeur, cela abaisse\n"
            "seulement la barre."
        )

    lignes = [
        f"PARIS DE VALEUR{f' DU {date}' if date else ''}  ({len(opportunites)} detectes)",
        "=" * 100,
        f"  {'Course':<7} {'Heure':>5} {'Hippodrome':<14} {'#':<3} {'Cheval':<20} "
        f"{'Cote':>5} {'Chance':>7} {'Marche':>7} {'EV':>6} {'Mise':>6}",
        "  " + "-" * 98,
    ]
    trop_petites: List[Opportunite] = []
    for o in opportunites:
        n = o.note
        heure = o.course.heure_depart.strftime("%H:%M") if o.course.heure_depart else "--:--"
        mise = o.mise_conseillee(staking)
        if mise > 0:
            colonne_mise = f"{mise:>5.2f}E"
        else:
            colonne_mise = f"{'-':>6}"
            trop_petites.append(o)
        lignes.append(
            f"  {o.course.code:<7} {heure:>5} {(o.course.hippodrome or '')[:14]:<14} "
            f"{n.numero:<3} {n.nom[:20]:<20} {n.cote:>5.1f} "
            f"{n.p_finale * 100:>6.1f}% {(n.p_marche or 0) * 100:>6.1f}% "
            f"{n.ev * 100:>+5.0f}% {colonne_mise}"
        )
    lignes.append("")
    lignes.append("MOTIFS")
    for o in opportunites:
        if o.motifs:
            lignes.append(
                f"  {o.course.code} {o.note.numero}. {o.note.nom} : " + " ; ".join(o.motifs)
            )
    lignes.append("")
    lignes.append(
        f"  Chance = probabilite estimee par l'agent. Marche = probabilite implicite\n"
        f"  des cotes. EV = esperance par euro mise. Mise = Kelly fractionnaire pour\n"
        f"  une bankroll de {staking.bankroll:.0f} EUR (--bankroll pour la changer)."
    )
    if trop_petites:
        lignes.append("")
        lignes.append(
            f"  Mise \"-\" : la taille optimale tombe sous la mise minimale de "
            f"{staking.mise_min:.2f} EUR."
        )
        for o in trop_petites[:5]:
            necessaire = o.bankroll_necessaire(staking)
            if necessaire:
                lignes.append(
                    f"     {o.course.code} {o.note.numero}. {o.note.nom} : "
                    f"il faudrait environ {necessaire:.0f} EUR de bankroll pour "
                    "jouer ce pari a la bonne taille"
                )
        lignes.append(
            "     Les jouer quand meme au minimum revient a sur-miser plusieurs\n"
            "     fois la taille optimale : c'est ainsi qu'on ruine un avantage reel."
        )
    lignes.append("")
    lignes.append(
        "  Une grosse cote reste une grosse cote : un cheval a 15/1 detecte ici\n"
        "  perd encore neuf fois sur dix. Un avantage a l'esperance ne se recolte\n"
        "  que sur un grand nombre de paris, jamais sur un seul."
    )
    return "\n".join(lignes)
