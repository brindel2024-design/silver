"""Agent d'analyse et de pronostics sur les courses hippiques PMU.

Exemple :
    from pmu_agent import AgentPMU
    agent = AgentPMU()
    pronostic = agent.pronostic("2026-08-26", reunion=1, course=3)
    print(pronostic.base.nom, pronostic.confiance)
"""

from .agent import AgentPMU, aujourdhui
from .config import DEFAULT_SETTINGS, Settings, StakingParams, Weights
from .models import Arrivee, Course, Partant, Programme, Reunion

__version__ = "1.0.0"

__all__ = [
    "AgentPMU",
    "aujourdhui",
    "Settings",
    "Weights",
    "StakingParams",
    "DEFAULT_SETTINGS",
    "Course",
    "Partant",
    "Programme",
    "Reunion",
    "Arrivee",
]
