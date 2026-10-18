import json

import pytest

from pmu_agent.api.client import PmuApiError, PmuClient, date_pmu
from pmu_agent.backtest import backtester, derniers_jours
from pmu_agent.cli import main, parser_code, parser_reunions

DATE = "2026-08-26"


def test_conversion_de_date():
    assert date_pmu("2026-08-26") == "26082026"
    assert date_pmu("26082026") == "26082026"


def test_parser_code_course():
    assert parser_code("R1C4") == (1, 4)
    assert parser_code("r1c4") == (1, 4)
    assert parser_code("1-4") == (1, 4)
    with pytest.raises(Exception):
        parser_code("quinte")


def test_parser_reunions():
    assert parser_reunions("R1,R2") == [1, 2]
    assert parser_reunions(None) is None


def test_mode_hors_ligne_sans_cache(tmp_path):
    client = PmuClient(cache_dir=tmp_path, offline=True)
    with pytest.raises(PmuApiError):
        client.programme(DATE)


def test_agent_charge_une_course(agent):
    course, historiques = agent.charger_course(DATE, 1, 4)
    assert course.code == "R1C4"
    assert len(course.partants) == 16
    assert len(course.partants_courants) == 15       # un non-partant
    assert historiques is None


def test_agent_course_inexistante(agent):
    with pytest.raises(PmuApiError):
        agent.charger_course(DATE, 9, 9)


def test_quinte_du_jour(agent):
    course = agent.quinte_du_jour(DATE)
    assert course is not None and course.code == "R1C4"


def test_pronostics_journee(agent):
    pronostics = agent.pronostics_journee(DATE)
    assert len(pronostics) == 3                      # R1C1, R1C4, R2C3
    assert {p.course.code for p in pronostics} == {"R1C1", "R1C4", "R2C3"}
    # Les echantillons sont liberes : l'analyse d'une journee tient en memoire.
    assert all(p.evaluation.simulation.echantillons == [] for p in pronostics)


def test_pronostics_journee_filtre_par_reunion(agent):
    pronostics = agent.pronostics_journee(DATE, reunions=[2])
    assert [p.course.code for p in pronostics] == ["R2C3"]


def test_resultats_journee(agent):
    sorties = agent.resultats_journee(DATE)
    codes = [c.code for c, _ in sorties]
    assert codes == ["R1C1", "R1C4"]                 # R2C3 pas encore courue
    for course, arrivee in sorties:
        assert arrivee.ordre


def test_backtest_sur_la_journee(agent):
    resultat = backtester(agent, [DATE])
    assert resultat.courses == 2
    assert resultat.mises > 0
    assert resultat.calibration
    assert "BACKTEST" in resultat.resume()
    assert len(resultat.detail) == 2


def test_derniers_jours():
    jours = derniers_jours(3, fin="2026-08-26")
    assert jours == ["2026-08-23", "2026-08-24", "2026-08-25"]


from conftest import RACINE       # noqa: E402

BASE_ARGS = ["--offline", "--cache-dir", str(RACINE / "fixtures"), "--date", DATE]


def _lancer(capsys, *args) -> str:
    code = main(BASE_ARGS + list(args))
    assert code == 0
    return capsys.readouterr().out


def test_cli_programme(capsys):
    sortie = _lancer(capsys, "programme")
    assert "VINCENNES" in sortie and "R1C4" in sortie


def test_cli_programme_json(capsys):
    data = json.loads(_lancer(capsys, "programme", "--format", "json"))
    assert data["date"] == DATE and len(data["reunions"]) == 2


def test_cli_pronostic(capsys):
    sortie = _lancer(capsys, "pronostic", "R1C4", "--rapide")
    assert "PRIX DE L'ETOILE" in sortie and "COUP DE COEUR" in sortie


def test_cli_journee_court(capsys):
    sortie = _lancer(capsys, "journee")
    assert sortie.count("base") >= 3


def test_cli_quinte(capsys):
    sortie = _lancer(capsys, "quinte", "--rapide")
    assert "R1C4" in sortie


def test_cli_resultats(capsys):
    sortie = _lancer(capsys, "resultats", "R1C4", "--controle")
    assert "ARRIVEE" in sortie and "CONTROLE DU PRONOSTIC" in sortie


def test_cli_backtest(capsys):
    sortie = _lancer(capsys, "backtest", "--dates", DATE)
    assert "courses analysees" in sortie


def test_cli_cache(capsys):
    sortie = _lancer(capsys, "cache")
    assert "fichiers en cache" in sortie
