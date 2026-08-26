import json

from pmu_agent.models import Course, Partant
from pmu_agent.normalize import (
    arrivee_from_json,
    normaliser_pari,
    participants_from_json,
    partant_from_json,
    programme_from_json,
)


def test_gains_convertis_depuis_les_centimes():
    partant = partant_from_json(
        {"numPmu": 5, "nom": "TEST", "gainsParticipant": {"gainsCarriere": 12345600}}
    )
    assert partant.gains_carriere == 123456.0


def test_deferrage_normalise():
    assert partant_from_json(
        {"numPmu": 1, "nom": "A", "deferre": "DEFERRE_ANTERIEURS_POSTERIEURS"}
    ).deferre == "D4"
    assert partant_from_json({"numPmu": 1, "nom": "A"}).deferre is None


def test_statut_non_partant():
    p = partant_from_json({"numPmu": 3, "nom": "A", "statut": "NON_PARTANT"})
    assert p.non_partant is True


def test_programme_complet(fixtures_dir):
    data = json.loads((fixtures_dir / "programme__26082026.json").read_text())
    programme = programme_from_json(data)
    assert programme.date == "2026-08-26"
    assert [r.numero for r in programme.reunions] == [1, 2]
    course = programme.course(1, 4)
    assert course.code == "R1C4"
    assert course.hippodrome == "VINCENNES"
    assert course.distance == 2700
    assert course.est_trot
    assert "E_QUINTE_PLUS" in course.paris


def test_arrivee_et_rapports(fixtures_dir):
    data = json.loads((fixtures_dir / "programme__26082026.json").read_text())
    programme = programme_from_json(data)
    course = programme.course(1, 4)
    course.partants = participants_from_json(
        json.loads((fixtures_dir / "programme__26082026__R1__C4__participants.json").read_text())
    )
    rapports = json.loads(
        (fixtures_dir / "programme__26082026__R1__C4__rapports-definitifs.json").read_text()
    )
    arrivee = arrivee_from_json(course, rapports)
    assert arrivee.ordre == [7, 3, 12, 1, 9]
    assert arrivee.non_partants == [13]
    # Un gros rapport de Quinte+ ne doit pas etre pris pour des centimes.
    quinte = arrivee.rapport("QUINTE_PLUS")
    assert quinte.dividende == 3820.5
    assert arrivee.rapport("SIMPLE_GAGNANT", "7").dividende == 6.4


def test_detection_des_centimes():
    course = Course(reunion=1, numero=1, libelle="x", discipline="ATTELE")
    course.partants = [Partant(numero=7, nom="GAGNANT", cote=6.4)]
    course.ordre_arrivee = [[7], [3]]
    rapports = [
        {"typePari": "E_SIMPLE_GAGNANT", "rapports": [{"combinaison": "7", "dividendePourUnEuro": 640}]},
        {"typePari": "E_TRIO", "rapports": [{"combinaison": "7-3-1", "dividendePourUnEuro": 4150}]},
    ]
    arrivee = arrivee_from_json(course, rapports)
    # 640 pour une cote de 6.4 : le flux est en centimes, tout est recale.
    assert arrivee.rapport("SIMPLE_GAGNANT").dividende == 6.4
    assert arrivee.rapport("TRIO").dividende == 41.5


def test_normaliser_pari_prefixe_seulement():
    assert normaliser_pari("E_SIMPLE_PLACE") == "SIMPLE_PLACE"
