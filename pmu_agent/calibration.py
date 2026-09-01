"""Calibration du modele sur des resultats reels.

Les douze poids de handicapage livres par defaut sont un avis d'expert, pas
une mesure. La seule facon honnete de rendre l'agent plus performant est de
les **apprendre sur des courses deja courues**, puis de verifier que le gain
existe sur des courses que l'ajustement n'a pas vues.

Trois etages, ajustes dans cet ordre :

1. **Les coefficients des criteres**, par regression logistique
   conditionnelle. C'est le modele adapte a une course : chaque partant
   recoit un score `v_i = w . z_i`, et la probabilite de gagner est
   `exp(v_i) / somme_j exp(v_j)`. Maximiser la vraisemblance du gagnant
   observe revient exactement a chercher les poids qui auraient le mieux
   designe les gagnants du passe.
2. **L'exposant du marche** (tau) et **le poids du modele face au marche**,
   par recherche sur grille, en maximisant la vraisemblance du melange.
3. **La verification** sur un echantillon de validation que l'ajustement n'a
   jamais vu. Sans elle, on mesure sa propre memoire, pas sa performance.

Tout est en Python pur : la calibration d'une saison tient en quelques
secondes, aucune dependance supplementaire.
"""

from __future__ import annotations

import json
import logging
import math
import random
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from .analysis.scoring import z_scores_course
from .api.client import PmuApiError
from .config import CACHE_DIR, DEFAULT_SETTINGS, Weights
from .models import Course
from .normalize import participants_from_json

log = logging.getLogger(__name__)

CRITERES = list(DEFAULT_SETTINGS.weights.as_dict())
CHEMIN_PROFIL_DEFAUT = CACHE_DIR / "profil.json"

BORNE_Z = 3.0


@dataclass
class EchantillonCourse:
    """Une course passee, reduite a ce dont l'ajustement a besoin."""

    code: str
    date: str
    z: List[List[float]]              # partants x criteres, valeur manquante = 0
    cotes: List[Optional[float]]
    gagnant: int                      # index du gagnant dans les listes

    @property
    def partants(self) -> int:
        return len(self.z)


@dataclass
class Profil:
    """Coefficients appris, prets a etre reinjectes dans l'agent."""

    coefficients: Dict[str, float]
    tau: float = 1.06
    poids_modele: float = 0.35
    criteres: List[str] = field(default_factory=lambda: list(CRITERES))
    courses_apprentissage: int = 0
    courses_validation: int = 0
    dates: List[str] = field(default_factory=list)
    calibre_le: str = ""
    # Log-vraisemblance moyenne par course sur la validation (plus haut = mieux)
    score_modele: float = 0.0
    score_marche: float = 0.0
    score_melange: float = 0.0
    score_defaut: float = 0.0

    @property
    def gain_sur_le_marche(self) -> float:
        """Ecart de log-vraisemblance entre le melange et le marche seul.

        Positif = la calibration apporte quelque chose au-dela des cotes.
        """
        return self.score_melange - self.score_marche

    @property
    def gain_sur_les_poids_par_defaut(self) -> float:
        return self.score_melange - self.score_defaut

    def sauver(self, chemin: Optional[Path] = None) -> Path:
        chemin = Path(chemin or CHEMIN_PROFIL_DEFAUT)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return chemin

    @classmethod
    def charger(cls, chemin: Optional[Path] = None) -> "Profil":
        chemin = Path(chemin or CHEMIN_PROFIL_DEFAUT)
        if not chemin.exists():
            raise FileNotFoundError(f"aucun profil calibre en {chemin}")
        data = json.loads(chemin.read_text(encoding="utf-8"))
        connus = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in data.items() if k in connus})

    def resume(self) -> str:
        lignes = [
            "PROFIL CALIBRE",
            "=" * 66,
            f"  calibre le               : {self.calibre_le[:19] or '-'}",
            f"  courses d'apprentissage  : {self.courses_apprentissage}",
            f"  courses de validation    : {self.courses_validation}",
            f"  exposant du marche (tau) : {self.tau:.2f}",
            f"  poids du modele          : {self.poids_modele:.2f}",
            "",
            "  COEFFICIENTS APPRIS  (positif = le critere aide a gagner)",
        ]
        for critere, valeur in sorted(
            self.coefficients.items(), key=lambda kv: abs(kv[1]), reverse=True
        ):
            barre = "#" * min(int(abs(valeur) * 20), 30)
            lignes.append(f"    {critere:<22} {valeur:+.3f}  {barre}")
        lignes += [
            "",
            "  QUALITE SUR LA VALIDATION  (log-vraisemblance par course,",
            "                              moins negatif = meilleur)",
            f"    marche seul            : {self.score_marche:+.4f}",
            f"    poids par defaut       : {self.score_defaut:+.4f}",
            f"    modele calibre seul    : {self.score_modele:+.4f}",
            f"    melange calibre        : {self.score_melange:+.4f}",
            "",
            f"    gain sur le marche seul      : {self.gain_sur_le_marche:+.4f}",
            f"    gain sur les poids par defaut: {self.gain_sur_les_poids_par_defaut:+.4f}",
        ]
        if self.gain_sur_le_marche <= 0:
            lignes.append("")
            lignes.append(
                "  Le melange calibre ne bat pas les cotes seules sur la validation."
            )
            lignes.append(
                "  C'est un resultat, pas un bug : allonger la periode de calibration"
            )
            lignes.append(
                "  avant d'accorder du poids au modele (--poids-modele 0.1)."
            )
        return "\n".join(lignes)


def appliquer_profil(settings, profil: Profil):
    """Injecte un profil calibre dans des reglages.

    Le profil remplace les trois choses qu'il a apprises : les coefficients
    des criteres, l'exposant du marche et le poids du modele face a lui.
    Le reste des reglages (bankroll, seuils de valeur, simulations) est
    laisse intact : ce sont des choix de joueur, pas des mesures.
    """
    settings.profil = profil
    settings.market.tau = profil.tau
    settings.market.poids_modele = profil.poids_modele
    return settings


# ----------------------------------------------------------- jeu de donnees


def echantillon_depuis_course(course: Course, date: str = "") -> Optional[EchantillonCourse]:
    """Reduit une course terminee a sa matrice de criteres et son gagnant."""
    partants = course.partants_courants
    if len(partants) < 4 or not course.ordre_arrivee:
        return None

    gagnant_numero: Optional[int] = None
    for rang in course.ordre_arrivee:
        valeurs = rang if isinstance(rang, list) else [rang]
        for v in valeurs:
            try:
                gagnant_numero = int(v)
            except (TypeError, ValueError):
                continue
            break
        if gagnant_numero is not None:
            break
    if gagnant_numero is None:
        return None

    numeros, z_par_critere = z_scores_course(course, criteres=CRITERES)
    if gagnant_numero not in numeros:
        return None                       # gagnant declare non-partant : incoherent

    matrice: List[List[float]] = []
    for n in numeros:
        ligne = []
        for critere in CRITERES:
            z = z_par_critere[critere].get(n)
            ligne.append(0.0 if z is None else max(min(z, BORNE_Z), -BORNE_Z))
        matrice.append(ligne)

    par_numero = {p.numero: p for p in partants}
    cotes = [
        (par_numero[n].cote or par_numero[n].cote_reference) if n in par_numero else None
        for n in numeros
    ]

    return EchantillonCourse(
        code=course.code,
        date=date,
        z=matrice,
        cotes=cotes,
        gagnant=numeros.index(gagnant_numero),
    )


def collecter(
    agent, dates: Iterable[str], reunions: Optional[Iterable[int]] = None
) -> List[EchantillonCourse]:
    """Construit le jeu de calibration a partir de journees deja courues."""
    cibles = set(reunions) if reunions else None
    echantillons: List[EchantillonCourse] = []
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
                    continue
                try:
                    course.partants = participants_from_json(
                        agent.client.participants(date, reunion.numero, course.numero)
                    )
                except PmuApiError as exc:
                    log.debug("%s %s ignoree : %s", date, course.code, exc)
                    continue
                echantillon = echantillon_depuis_course(course, date=date)
                if echantillon:
                    echantillons.append(echantillon)
    return echantillons


# ------------------------------------------------------------- ajustement


def _logsumexp(valeurs: Sequence[float]) -> float:
    maxi = max(valeurs)
    return maxi + math.log(sum(math.exp(v - maxi) for v in valeurs))


def _probabilites(z: List[List[float]], w: List[float]) -> List[float]:
    scores = [sum(zi * wi for zi, wi in zip(ligne, w)) for ligne in z]
    total = _logsumexp(scores)
    return [math.exp(s - total) for s in scores]


def log_vraisemblance(
    echantillons: Sequence[EchantillonCourse], w: Sequence[float]
) -> float:
    """Log-vraisemblance moyenne du gagnant observe, par course."""
    if not echantillons:
        return 0.0
    total = 0.0
    for e in echantillons:
        p = _probabilites(e.z, list(w))
        total += math.log(max(p[e.gagnant], 1e-12))
    return total / len(echantillons)


def ajuster_coefficients(
    echantillons: Sequence[EchantillonCourse],
    regularisation: float = 0.02,
    iterations: int = 400,
    pas: float = 0.15,
) -> List[float]:
    """Regression logistique conditionnelle, par descente de gradient (Adam).

    La vraisemblance d'une course est celle d'un choix parmi les partants :
    exactement la structure d'une arrivee. La regularisation L2 empeche un
    critere rare de prendre un poids demesure sur un petit echantillon.
    """
    k = len(CRITERES)
    w = [0.0] * k
    if not echantillons:
        return w

    m = [0.0] * k
    v = [0.0] * k
    beta1, beta2, eps = 0.9, 0.999, 1e-8

    for t in range(1, iterations + 1):
        gradient = [0.0] * k
        for e in echantillons:
            p = _probabilites(e.z, w)
            attendu = [0.0] * k
            for ligne, pi in zip(e.z, p):
                for j in range(k):
                    attendu[j] += pi * ligne[j]
            observe = e.z[e.gagnant]
            for j in range(k):
                gradient[j] += observe[j] - attendu[j]
        n = len(echantillons)
        for j in range(k):
            gradient[j] = gradient[j] / n - regularisation * w[j]
            m[j] = beta1 * m[j] + (1 - beta1) * gradient[j]
            v[j] = beta2 * v[j] + (1 - beta2) * gradient[j] ** 2
            m_corrige = m[j] / (1 - beta1 ** t)
            v_corrige = v[j] / (1 - beta2 ** t)
            w[j] += pas * m_corrige / (math.sqrt(v_corrige) + eps)
    return w


def _probabilites_marche(cotes: Sequence[Optional[float]], tau: float) -> Optional[List[float]]:
    bruts = []
    for c in cotes:
        bruts.append((1.0 / c) ** tau if c and c > 1.0 else 0.0)
    total = sum(bruts)
    if total <= 0:
        return None
    return [b / total for b in bruts]


def _melanger(modele: Sequence[float], marche: Sequence[float], poids: float) -> List[float]:
    eps = 1e-9
    bruts = [
        (max(pm, eps) ** poids) * (max(pk, eps) ** (1.0 - poids))
        for pm, pk in zip(modele, marche)
    ]
    total = sum(bruts)
    return [b / total for b in bruts] if total else list(modele)


def ajuster_melange(
    echantillons: Sequence[EchantillonCourse],
    w: Sequence[float],
    taus: Sequence[float] = tuple(0.90 + 0.02 * i for i in range(21)),
    poids: Sequence[float] = tuple(0.05 * i for i in range(21)),
) -> Tuple[float, float, float]:
    """Cherche (tau, poids du modele) qui maximisent la vraisemblance.

    Recherche sur grille : la surface est lisse et a deux dimensions, une
    optimisation plus savante n'apporterait rien de plus.

    Returns:
        (tau, poids du modele, log-vraisemblance atteinte)
    """
    avec_cotes = [e for e in echantillons if any(c for c in e.cotes)]
    if not avec_cotes:
        return 1.06, 1.0, log_vraisemblance(echantillons, w)

    meilleur = (1.06, 0.35, -float("inf"))
    modeles = {id(e): _probabilites(e.z, list(w)) for e in avec_cotes}
    for tau in taus:
        marches = {}
        for e in avec_cotes:
            marches[id(e)] = _probabilites_marche(e.cotes, tau)
        for pm in poids:
            total = 0.0
            comptes = 0
            for e in avec_cotes:
                marche = marches[id(e)]
                if marche is None:
                    continue
                melange = _melanger(modeles[id(e)], marche, pm)
                total += math.log(max(melange[e.gagnant], 1e-12))
                comptes += 1
            if comptes:
                score = total / comptes
                if score > meilleur[2]:
                    meilleur = (tau, pm, score)
    return meilleur


def _score_melange(
    echantillons: Sequence[EchantillonCourse],
    w: Sequence[float],
    tau: float,
    poids: float,
) -> float:
    total, comptes = 0.0, 0
    for e in echantillons:
        marche = _probabilites_marche(e.cotes, tau)
        modele = _probabilites(e.z, list(w))
        melange = _melanger(modele, marche, poids) if marche else modele
        total += math.log(max(melange[e.gagnant], 1e-12))
        comptes += 1
    return total / comptes if comptes else 0.0


def _score_marche(echantillons: Sequence[EchantillonCourse], tau: float) -> float:
    total, comptes = 0.0, 0
    for e in echantillons:
        marche = _probabilites_marche(e.cotes, tau)
        if marche is None:
            continue
        total += math.log(max(marche[e.gagnant], 1e-12))
        comptes += 1
    return total / comptes if comptes else 0.0


def _poids_par_defaut() -> List[float]:
    """Les poids livres par defaut, ramenes a l'echelle du modele appris."""
    defauts = Weights().as_dict()
    somme = sum(defauts.values()) or 1.0
    from .analysis.scoring import BETA

    return [BETA * defauts[c] / somme for c in CRITERES]


def calibrer(
    echantillons: Sequence[EchantillonCourse],
    part_validation: float = 0.25,
    regularisation: float = 0.02,
    iterations: int = 400,
    seed: int = 20240101,
) -> Profil:
    """Ajuste un profil complet et le mesure sur des courses jamais vues."""
    if len(echantillons) < 20:
        raise ValueError(
            f"calibration impossible : {len(echantillons)} courses exploitables, "
            "il en faut au moins 20 (et plusieurs centaines pour un profil fiable)"
        )

    melanges = list(echantillons)
    random.Random(seed).shuffle(melanges)
    coupe = max(1, int(len(melanges) * (1.0 - part_validation)))
    apprentissage, validation = melanges[:coupe], melanges[coupe:]

    w = ajuster_coefficients(
        apprentissage, regularisation=regularisation, iterations=iterations
    )
    tau, poids, _ = ajuster_melange(apprentissage, w)

    profil = Profil(
        coefficients={c: round(v, 4) for c, v in zip(CRITERES, w)},
        tau=round(tau, 3),
        poids_modele=round(poids, 3),
        courses_apprentissage=len(apprentissage),
        courses_validation=len(validation),
        dates=sorted({e.date for e in echantillons if e.date}),
        calibre_le=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        score_modele=round(log_vraisemblance(validation, w), 4),
        score_marche=round(_score_marche(validation, tau), 4),
        score_melange=round(_score_melange(validation, w, tau, poids), 4),
        score_defaut=round(
            _score_melange(
                validation,
                _poids_par_defaut(),
                DEFAULT_SETTINGS.market.tau,
                DEFAULT_SETTINGS.market.poids_modele,
            ),
            4,
        ),
    )
    return profil
