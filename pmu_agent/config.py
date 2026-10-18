"""Configuration globale de l'agent (poids du modèle, paramètres de marché, mises)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import TYPE_CHECKING, Dict, Optional

if TYPE_CHECKING:      # evite un import circulaire avec calibration.py
    from .calibration import Profil

# Racine du cache local (programmes, partants, arrivées, rapports).
CACHE_DIR = Path(os.environ.get("PMU_AGENT_CACHE", Path.home() / ".cache" / "pmu-agent"))

# Version de l'API turfinfo utilisee par les clients officiels.
API_VERSION = os.environ.get("PMU_AGENT_API_VERSION", "61")
API_BASE = os.environ.get(
    "PMU_AGENT_API_BASE", "https://online.turfinfo.api.pmu.fr/rest/client"
)

USER_AGENT = os.environ.get(
    "PMU_AGENT_UA",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0 Safari/537.36",
)


@dataclass
class Weights:
    """Poids des criteres de handicapage.

    Chaque critere est ramene a un z-score sur le champ de partants, puis
    combine. Un critere indisponible pour un cheval est exclu du calcul *et*
    de la normalisation : la note reste comparable meme quand la donnee manque.
    """

    forme: float = 1.00           # musique ponderee par recence
    regularite: float = 0.55      # taux de places sur la carriere / la saison
    gains_moyens: float = 0.75    # gains carriere rapportes au nombre de courses
    gains_annee: float = 0.45     # gains de l'annee en cours (forme longue)
    reussite_discipline: float = 0.35
    aptitude_distance: float = 0.40
    engagement: float = 0.35      # recul, poids, valeur handicap, corde
    ferrure: float = 0.45         # deferre (trot) : signal d'intention tres fort
    fraicheur: float = 0.30       # jours depuis la derniere sortie
    entourage: float = 0.50       # stats driver/jockey + entraineur
    vitesse: float = 0.55         # reduction kilometrique / temps de reference
    mouvement: float = 0.60       # variation de cote entre reference et direct
    experience: float = 0.20      # nombre de courses (penalise les inedits)

    def as_dict(self) -> Dict[str, float]:
        return asdict(self)


@dataclass
class MarketParams:
    """Traitement des cotes."""

    tau: float = 1.06
    """Exposant de la methode de puissance : p_i ~ (1/cote_i)^tau.

    tau > 1 corrige le biais favori/tocard (les grosses cotes sont
    structurellement surjouees, leur probabilite implicite est trop haute).
    """

    poids_modele: float = 0.35
    """Poids du modele dans le melange log-lineaire avec le marche.

    Le marche PMU est efficient : il reste la meilleure source unique. Le
    modele sert a detecter les ecarts, pas a le remplacer.
    """

    seuil_value: float = 0.12
    """Esperance minimale (EV par euro mise) pour signaler un pari de valeur."""

    couverture_pleine: float = 0.50
    """Couverture de criteres a partir de laquelle le modele pese de tout son
    poids face au marche.

    En dessous, son poids est reduit proportionnellement : un modele qui ne
    sait presque rien produit une distribution quasi uniforme, et melanger de
    l'uniforme a un marche informe gonfle mecaniquement les outsiders. Ce
    n'est pas de la valeur, c'est de l'ignorance qui remonte."""

    couverture_min_valeur: float = 0.40
    """Part minimale de criteres renseignes pour qu'un cheval soit eligible a
    un pari de valeur ou au coup de coeur.

    Un cheval sans musique ni gains exploitables recoit une note neutre : le
    modele ne l'aime pas, il l'ignore. Prendre cette neutralite pour un
    avantage sur le marche revient a parier sur son propre trou de donnee."""


@dataclass
class StakingParams:
    """Gestion de bankroll."""

    bankroll: float = 100.0
    kelly_fraction: float = 0.25   # Kelly fractionnaire : 1/4 de Kelly
    mise_max_pct: float = 0.05     # jamais plus de 5 % de la bankroll sur un pari
    mise_min: float = 1.0          # mise unitaire minimale PMU
    budget_course_pct: float = 0.10
    """Part de la bankroll engageable sur une seule course, a defaut de budget
    explicite. Au-dela, on ne parie plus : on collectionne des tickets."""


@dataclass
class Settings:
    profil: Optional["Profil"] = None
    """Profil de coefficients appris sur des resultats reels (calibration).

    Quand il est charge, il remplace `weights`, `market.tau` et
    `market.poids_modele` : ces valeurs viennent alors des donnees et non
    d'un reglage a la main."""

    weights: Weights = field(default_factory=Weights)
    market: MarketParams = field(default_factory=MarketParams)
    staking: StakingParams = field(default_factory=StakingParams)
    simulations: int = 20000       # tirages Plackett-Luce
    seed: int = 20240101           # rend chaque pronostic reproductible


DEFAULT_SETTINGS = Settings()
