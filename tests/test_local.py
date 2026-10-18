import json

import pytest

from conftest import RACINE
from pmu_agent.local import ErreurSaisie, charger_fichier
from pmu_agent.pronostic.engine import construire_pronostic

EXEMPLE = RACINE / "exemples" / "R3C1_saisie_manuelle.csv"


def test_chargement_csv_avec_entete_en_commentaire():
    course = charger_fichier(EXEMPLE)
    assert course.code == "R3C1"
    assert course.hippodrome == "CABOURG"
    assert course.discipline == "ATTELE"
    assert course.distance == 2850
    assert len(course.partants) == 14
    assert course.partants_declares == 14


def test_types_convertis_depuis_le_csv():
    course = charger_fichier(EXEMPLE)
    java = next(p for p in course.partants if p.numero == 1)
    assert java.nom == "JAVA DES MOULINS"
    assert java.cote == 3.4
    assert java.gains_carriere == 168000.0
    assert java.nombre_courses == 31
    assert java.deferre == "D4"
    assert java.handicap_distance == 0
    recule = next(p for p in course.partants if p.numero == 9)
    assert recule.handicap_distance == 25


def test_les_options_priment_sur_le_fichier():
    course = charger_fichier(EXEMPLE, {"code": "R5C2", "distance": 2100})
    assert course.code == "R5C2" and course.distance == 2100
    assert course.hippodrome == "CABOURG"       # non surcharge : conserve


def test_pronostic_complet_depuis_une_saisie_manuelle():
    course = charger_fichier(EXEMPLE)
    p = construire_pronostic(course, budget=10.0)
    assert p.base is not None and p.coup_de_coeur is not None
    assert len(p.selections) == 8
    assert p.budget <= 10.0
    assert p.tickets


def test_chargement_json(tmp_path):
    fichier = tmp_path / "course.json"
    fichier.write_text(
        json.dumps(
            {
                "course": {"code": "R2C5", "discipline": "PLAT", "distance": 1600},
                "partants": [
                    {"numero": 1, "nom": "ALPHA", "musique": "1p 2p", "cote": 3.0},
                    {"numero": 2, "nom": "BETA", "musique": "4p 5p", "cote": 8.0},
                    {"numero": 3, "nom": "GAMMA", "musique": "2p 3p", "cote": 5.0},
                ],
            }
        ),
        encoding="utf-8",
    )
    course = charger_fichier(fichier)
    assert course.code == "R2C5" and course.discipline == "PLAT"
    assert [p.nom for p in course.partants] == ["ALPHA", "BETA", "GAMMA"]


def test_alias_de_colonnes(tmp_path):
    fichier = tmp_path / "c.csv"
    fichier.write_text(
        "num;cheval;musique;cote;gains;courses;np\n"
        "1;ALPHA;1a 2a;3.0;120000;20;\n"
        "2;BETA;5a 6a;9.0;40000;18;oui\n"
        "3;GAMMA;2a 1a;4.0;90000;22;\n",
        encoding="utf-8",
    )
    course = charger_fichier(fichier)
    assert [p.numero for p in course.partants] == [1, 2, 3]
    assert course.partants[0].gains_carriere == 120000.0
    assert course.partants[1].non_partant is True
    assert len(course.partants_courants) == 2


def test_erreurs_de_saisie(tmp_path):
    with pytest.raises(ErreurSaisie):
        charger_fichier(tmp_path / "absent.csv")

    vide = tmp_path / "vide.csv"
    vide.write_text("# code: R1C1\n", encoding="utf-8")
    with pytest.raises(ErreurSaisie):
        charger_fichier(vide)

    sans_numero = tmp_path / "x.csv"
    sans_numero.write_text("nom,cote\nALPHA,3.0\n", encoding="utf-8")
    with pytest.raises(ErreurSaisie):
        charger_fichier(sans_numero)

    illisible = tmp_path / "y.csv"
    illisible.write_text("numero,nom,cote\n1,ALPHA,tres bonne\n", encoding="utf-8")
    with pytest.raises(ErreurSaisie):
        charger_fichier(illisible)


def test_code_de_course_invalide(tmp_path):
    fichier = tmp_path / "z.csv"
    fichier.write_text("# code: quinte\nnumero,nom\n1,ALPHA\n", encoding="utf-8")
    with pytest.raises(ErreurSaisie):
        charger_fichier(fichier)


def test_cli_local(capsys):
    from pmu_agent.cli import main

    assert main(["local", str(EXEMPLE), "--budget", "8"]) == 0
    sortie = capsys.readouterr().out
    assert "R3C1" in sortie and "COUP DE COEUR" in sortie


def test_format_texte_colle(tmp_path):
    fichier = tmp_path / "colle.txt"
    fichier.write_text(
        "# code: R2C2\n"
        "# discipline: ATTELE\n"
        "# distance: 2175\n"
        "1 GAIDAR 1a2a3a1a 4.5\n"
        "2. HERMES DU CHENE 5a4a0a6a 12\n"
        "3 IDYLLE DU VIVIER\n",
        encoding="utf-8",
    )
    course = charger_fichier(fichier)
    assert course.code == "R2C2" and course.distance == 2175
    assert [p.numero for p in course.partants] == [1, 2, 3]
    assert course.partants[1].nom == "HERMES DU CHENE"      # nom en plusieurs mots
    assert course.partants[1].musique == "5a4a0a6a"
    assert course.partants[1].cote == 12.0
    # Ligne minimale : ni musique ni cote.
    assert course.partants[2].nom == "IDYLLE DU VIVIER"
    assert course.partants[2].cote is None


def test_format_texte_ligne_illisible(tmp_path):
    fichier = tmp_path / "casse.txt"
    fichier.write_text("GAIDAR 4.5\n", encoding="utf-8")
    with pytest.raises(ErreurSaisie):
        charger_fichier(fichier)


def test_pronostic_depuis_un_copier_coller(tmp_path):
    fichier = tmp_path / "c.txt"
    fichier.write_text(
        "# code: R2C2\n# discipline: ATTELE\n# distance: 2175\n"
        + "".join(
            f"{i} CHEVAL{i} {'1a2a3a' if i % 2 else '5a6a0a'} {3.0 + i}\n"
            for i in range(1, 9)
        ),
        encoding="utf-8",
    )
    course = charger_fichier(fichier)
    p = construire_pronostic(course)
    assert p.base is not None and p.tickets
