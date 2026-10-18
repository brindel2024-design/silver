"""La calibration doit retrouver des coefficients qu'on lui a caches.

C'est le seul test qui vaille pour un ajustement : on fabrique des courses
selon des poids connus, et on verifie que l'agent les retrouve.
"""

import math
import random

import pytest

from conftest import DATE, RACINE
from pmu_agent.calibration import (
    CRITERES,
    EchantillonCourse,
    Profil,
    ajuster_coefficients,
    ajuster_melange,
    appliquer_profil,
    calibrer,
    collecter,
    echantillon_depuis_course,
    log_vraisemblance,
)
from pmu_agent.config import Settings


def _courses_synthetiques(w_vrai, nombre=600, seed=7):
    """Fabrique des courses tirees selon des coefficients connus."""
    rng = random.Random(seed)
    echantillons = []
    for i in range(nombre):
        n = rng.randint(8, 16)
        z = [[rng.gauss(0, 1) for _ in CRITERES] for _ in range(n)]
        # Standardisation intra-course, comme le fait l'agent.
        for j in range(len(CRITERES)):
            colonne = [ligne[j] for ligne in z]
            moyenne = sum(colonne) / n
            ecart = (sum((x - moyenne) ** 2 for x in colonne) / n) ** 0.5 or 1.0
            for ligne in z:
                ligne[j] = (ligne[j] - moyenne) / ecart
        scores = [sum(a * b for a, b in zip(ligne, w_vrai)) for ligne in z]
        maxi = max(scores)
        exps = [math.exp(s - maxi) for s in scores]
        total = sum(exps)
        probas = [e / total for e in exps]
        # Tirage du gagnant selon le modele.
        tirage = rng.random()
        cumul = 0.0
        gagnant = n - 1
        for idx, p in enumerate(probas):
            cumul += p
            if tirage <= cumul:
                gagnant = idx
                break
        # Cotes bruitees autour de la vraie probabilite, avec prelevement.
        cotes = [
            round(max(1.1, 1.0 / max(p * rng.uniform(0.75, 1.3), 0.004) / 1.20), 1)
            for p in probas
        ]
        echantillons.append(
            EchantillonCourse(code=f"R1C{i}", date="2026-01-01", z=z, cotes=cotes, gagnant=gagnant)
        )
    return echantillons


W_VRAI = [1.2, 0.0, 0.8, 0.0, 0.0, 0.0, -0.6, 0.5, 0.0, 0.0, 0.4, 0.0]


def test_l_ajustement_retrouve_les_coefficients_caches():
    echantillons = _courses_synthetiques(W_VRAI, nombre=800)
    w = ajuster_coefficients(echantillons[:600], regularisation=0.005, iterations=500)

    # Correlation forte entre coefficients appris et coefficients caches.
    moyenne_a = sum(w) / len(w)
    moyenne_b = sum(W_VRAI) / len(W_VRAI)
    cov = sum((a - moyenne_a) * (b - moyenne_b) for a, b in zip(w, W_VRAI))
    va = math.sqrt(sum((a - moyenne_a) ** 2 for a in w))
    vb = math.sqrt(sum((b - moyenne_b) ** 2 for b in W_VRAI))
    correlation = cov / (va * vb)
    assert correlation > 0.95, f"correlation trop faible : {correlation:.2f}"

    # Le critere le plus fort et le critere negatif sont bien identifies.
    assert w.index(max(w)) == W_VRAI.index(max(W_VRAI))
    assert w[6] < 0

    # Et le modele appris explique mieux que l'absence de modele.
    validation = echantillons[600:]
    assert log_vraisemblance(validation, w) > log_vraisemblance(validation, [0.0] * len(CRITERES))


def test_le_melange_retrouve_un_poids_raisonnable():
    echantillons = _courses_synthetiques(W_VRAI, nombre=500)
    w = ajuster_coefficients(echantillons, regularisation=0.005, iterations=300)
    tau, poids, score = ajuster_melange(echantillons, w)
    assert 0.85 <= tau <= 1.35
    assert 0.0 <= poids <= 1.0
    assert score < 0                       # une log-vraisemblance est negative


def test_profil_complet_et_validation_hors_echantillon():
    profil = calibrer(_courses_synthetiques(W_VRAI, nombre=500), part_validation=0.3)
    assert profil.courses_apprentissage + profil.courses_validation == 500
    assert set(profil.coefficients) == set(CRITERES)
    # Sur des donnees engendrees par le modele, le melange calibre doit battre
    # les poids par defaut, qui ne connaissent pas les vrais coefficients.
    assert profil.gain_sur_les_poids_par_defaut > 0
    assert "PROFIL CALIBRE" in profil.resume()


def test_calibration_refusee_sur_trop_peu_de_courses():
    with pytest.raises(ValueError, match="au moins 20"):
        calibrer(_courses_synthetiques(W_VRAI, nombre=10))


def test_sauvegarde_et_rechargement(tmp_path):
    profil = calibrer(_courses_synthetiques(W_VRAI, nombre=200))
    chemin = profil.sauver(tmp_path / "profil.json")
    recharge = Profil.charger(chemin)
    assert recharge.coefficients == profil.coefficients
    assert recharge.tau == profil.tau and recharge.poids_modele == profil.poids_modele
    with pytest.raises(FileNotFoundError):
        Profil.charger(tmp_path / "absent.json")


def test_le_profil_change_les_pronostics(course_trot):
    from pmu_agent.analysis.scoring import evaluer_course

    avant = evaluer_course(course_trot)
    profil = Profil(
        # Un profil qui ne regarde que la forme, rien d'autre.
        coefficients={c: (2.0 if c == "forme" else 0.0) for c in CRITERES},
        tau=1.06,
        poids_modele=1.0,
    )
    settings = appliquer_profil(Settings(), profil)
    apres = evaluer_course(course_trot, settings=settings)

    assert settings.market.poids_modele == 1.0
    assert [n.numero for n in apres.notes] != [n.numero for n in avant.notes]
    # Le classement suit exactement la forme, seul critere retenu.
    formes = {n.numero: (n.features["forme"] or 0) for n in apres.notes}
    assert apres.notes[0].numero == max(formes, key=formes.get)


def test_echantillon_depuis_une_vraie_course(agent):
    course, _ = agent.charger_course(DATE, 1, 4)
    echantillon = echantillon_depuis_course(course, date=DATE)
    assert echantillon is not None
    assert echantillon.partants == len(course.partants_courants)
    assert len(echantillon.z[0]) == len(CRITERES)
    # Le gagnant de la fixture est le 7.
    numeros = [p.numero for p in course.partants_courants]
    assert numeros[echantillon.gagnant] == 7


def test_course_non_courue_ignoree(agent):
    course, _ = agent.charger_course(DATE, 2, 3)     # pas encore courue
    assert echantillon_depuis_course(course) is None


def test_collecte_sur_la_journee(agent):
    echantillons = collecter(agent, [DATE])
    assert {e.code for e in echantillons} == {"R1C1", "R1C4"}


def test_cli_utilise_le_profil(tmp_path, capsys):
    """Bout en bout : calibrer, enregistrer, et le profil sert vraiment."""
    from pmu_agent.cli import main

    profil = calibrer(_courses_synthetiques(W_VRAI, nombre=300))
    chemin = profil.sauver(tmp_path / "profil.json")

    base = ["--offline", "--cache-dir", str(RACINE / "fixtures"), "--date", DATE]
    assert main(base + ["--profil", str(chemin), "pronostic", "R1C4", "--rapide"]) == 0
    sortie = capsys.readouterr()
    assert "profil calibre actif" in sortie.err
    avec_profil = sortie.out

    assert main(base + ["--sans-profil", "pronostic", "R1C4", "--rapide"]) == 0
    sortie = capsys.readouterr()
    assert "profil calibre actif" not in sortie.err
    assert sortie.out != avec_profil          # le profil change bien le pronostic


def test_cli_profil_absent(tmp_path, capsys):
    from pmu_agent.cli import main

    assert main(["--profil", str(tmp_path / "rien.json"), "profil"]) == 1
    assert "aucun profil calibre" in capsys.readouterr().out


def test_cli_calibrer_refuse_un_echantillon_trop_court(capsys):
    from pmu_agent.cli import main

    code = main(
        ["--offline", "--cache-dir", str(RACINE / "fixtures"), "--date", DATE,
         "calibrer", "--dates", DATE, "--essai"]
    )
    assert code == 2
    assert "au moins 20" in capsys.readouterr().err


def test_les_options_priment_sur_le_profil(tmp_path, capsys):
    """--poids-modele doit rester le dernier mot du joueur."""
    from pmu_agent.cli import construire_parser
    from pmu_agent.cli import _agent

    profil = calibrer(_courses_synthetiques(W_VRAI, nombre=200))
    chemin = profil.sauver(tmp_path / "profil.json")
    args = construire_parser().parse_args(
        ["--profil", str(chemin), "--poids-modele", "0.9", "programme"]
    )
    agent = _agent(args)
    assert agent.settings.market.poids_modele == 0.9
    assert agent.settings.profil is not None
