import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from pmu_agent.agent import AgentPMU          # noqa: E402
from pmu_agent.api.client import PmuClient    # noqa: E402

DATE = "2026-08-26"


@pytest.fixture
def fixtures_dir() -> Path:
    return RACINE / "fixtures"


@pytest.fixture
def agent(fixtures_dir) -> AgentPMU:
    """Agent branche sur les fixtures, sans acces reseau."""
    return AgentPMU(client=PmuClient(cache_dir=fixtures_dir, offline=True))


@pytest.fixture
def course_trot(agent):
    course, _ = agent.charger_course(DATE, 1, 4)
    return course


@pytest.fixture
def course_plat(agent):
    course, _ = agent.charger_course(DATE, 2, 3)
    return course
