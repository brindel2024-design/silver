import json
from datetime import datetime, timezone

import pytest

from conftest import DATE, RACINE
from pmu_agent.config import Settings, StakingParams
from pmu_agent.local import charger_fichier
from pmu_agent.opportunites import (
    CriteresValeur,
    detecter,
    rendre_opportunites,
    scanner_journee,
)
from pmu_agent.pronostic.engine import construire_pronostic


def test_scanner_remonte_les_grosses_cotes_sous_estimees(agent):
    opportunites = scanner_journee(agent, DATE, a_venir=False)
    assert opportunites
    for o in opportunites:
        assert o.note.cote >= 8.0            # grosse cote
        assert o.note.ev >= 0.20             # esperance nettement positive
        assert o.note.p_finale >= 0.05       # chance reelle
        assert o.note.couverture >= 0.45     # cheval documente
        assert o.motifs                      # et une raison lisible


def test_tri_par_esperance_ponderee_par_la_chance(agent):
    opportunites = scanner_journee(agent, DATE, a_venir=False)
    scores = [o.score for o in opportunites]
    assert scores == sorted(scores, reverse=True)


def test_criteres_plus_stricts_reduisent_la_liste(agent):
    large = scanner_journee(agent, DATE, a_venir=False, criteres=CriteresValeur())
    etroit = scanner_journee(
        agent, DATE, a_venir=False, criteres=CriteresValeur(cote_min=25.0, ev_min=0.40)
    )
    assert len(etroit) < len(large)
    assert all(o.note.cote >= 25.0 for o in etroit)


def test_les_courses_deja_courues_sont_exclues(agent):
    # R1C1 et R1C4 ont une arrivee dans les fixtures, R2C3 non.
    a_venir = scanner_journee(agent, DATE, a_venir=True, maintenant=datetime(2026, 8, 26, 6, 0, tzinfo=timezone.utc))
    assert all(o.course.code == "R2C3" for o in a_venir)


def test_marche_incoherent_ecarte_la_course():
    """Sans marche fiable, l'esperance n'a pas de sens : on ne propose rien."""
    course = charger_fichier(RACINE / "exemples" / "R2C2_vincennes_2ans.csv")
    for partant in course.partants:
        if partant.cote:
            partant.cote *= 8          # casse le livre : retour theorique > 100 %
    p = construire_pronostic(course)
    assert detecter([p]) == []


def test_cheval_non_documente_jamais_retenu():
    """Le filtre de couverture est le garde-fou principal du scanner."""
    from pmu_agent.models import Course, Partant

    course = Course(reunion=1, numero=1, libelle="x", discipline="ATTELE", distance=2100)
    course.partants = [
        Partant(numero=1, nom="CONNU", musique="1a 2a 1a", nombre_courses=12,
                gains_carriere=90000.0, cote=2.4),
        Partant(numero=2, nom="CONNU B", musique="3a 2a 4a", nombre_courses=14,
                gains_carriere=60000.0, cote=4.0),
        Partant(numero=3, nom="CONNU C", musique="5a 4a 6a", nombre_courses=15,
                gains_carriere=30000.0, cote=6.0),
        # Aucune reference, grosse cote : le candidat "de valeur" apparent.
        Partant(numero=4, nom="FANTOME", cote=25.0),
    ]
    p = construire_pronostic(course)
    assert 4 not in [o.note.numero for o in detecter([p], CriteresValeur(confiance_min=0.0))]


def test_rendu_texte_et_json(agent):
    opportunites = scanner_journee(agent, DATE, a_venir=False)
    texte = rendre_opportunites(opportunites, date=DATE)
    assert "PARIS DE VALEUR" in texte and "MOTIFS" in texte
    data = json.loads(rendre_opportunites(opportunites, format="json"))
    assert len(data) == len(opportunites)
    assert {"course", "cheval", "cote", "ev", "motifs"} <= set(data[0])


def test_rendu_quand_rien_n_est_detecte():
    texte = rendre_opportunites([])
    assert "Aucun pari de valeur" in texte
    # Et pas d'invitation a assouplir les criteres jusqu'a en trouver.
    assert "abaisse" in texte


def test_mise_annoncee_selon_la_bankroll(agent):
    opportunites = scanner_journee(agent, DATE, a_venir=False)
    petite = StakingParams(bankroll=100.0)
    grosse = StakingParams(bankroll=500.0)
    o = opportunites[0]
    assert o.mise_conseillee(grosse) > o.mise_conseillee(petite)
    # Sur une grosse cote, Kelly tombe sous le minimum PMU : on l'annonce.
    if o.mise_conseillee(petite) == 0:
        assert o.bankroll_necessaire(petite) > petite.bankroll
        assert "bankroll" in rendre_opportunites(opportunites, staking=petite)


def test_cli_valeur(capsys):
    from pmu_agent.cli import main

    code = main(
        ["--offline", "--cache-dir", str(RACINE / "fixtures"), "--date", DATE,
         "valeur", "--toutes", "--cote-min", "10"]
    )
    assert code == 0
    sortie = capsys.readouterr().out
    assert "PARIS DE VALEUR" in sortie
