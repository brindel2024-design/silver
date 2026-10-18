import math

from pmu_agent.analysis.market import (
    esperance,
    melange_log_lineaire,
    mise_kelly,
    probabilites_marche,
    retirer_le_prelevement,
    tendance_cote,
)
from pmu_agent.models import Partant


def test_le_prelevement_est_retire():
    # 1/2 + 1/3 + 1/6 = 1.0 ... mais 1/2+1/4+1/5+1/10 = 1.05 : 5 % de marge.
    cotes = {1: 2.0, 2: 4.0, 3: 5.0, 4: 10.0}
    probas = retirer_le_prelevement(cotes, tau=1.0)
    assert math.isclose(sum(probas.values()), 1.0, abs_tol=1e-9)
    assert probas[1] > probas[2] > probas[3] > probas[4]


def test_biais_favori_tocard():
    cotes = {1: 2.0, 2: 30.0}
    neutre = retirer_le_prelevement(cotes, tau=1.0)
    corrige = retirer_le_prelevement(cotes, tau=1.15)
    # tau > 1 rabote la probabilite implicite des grosses cotes.
    assert corrige[2] < neutre[2]
    assert corrige[1] > neutre[1]


def test_cotes_invalides_ignorees():
    assert retirer_le_prelevement({1: 0.0, 2: 1.0}) == {}


def test_melange_log_lineaire_borne_par_les_deux_sources():
    modele = {1: 0.6, 2: 0.4}
    marche = {1: 0.2, 2: 0.8}
    melange = melange_log_lineaire(modele, marche, 0.5)
    assert math.isclose(sum(melange.values()), 1.0, abs_tol=1e-9)
    assert marche[1] < melange[1] < modele[1]


def test_melange_avec_une_seule_source():
    modele = {1: 0.7, 2: 0.3}
    assert melange_log_lineaire(modele, {}, 0.35) == modele
    assert melange_log_lineaire({}, modele, 0.35) == modele


def test_esperance_et_kelly():
    assert esperance(0.5, 3.0) == 0.5              # +50 % par euro mise
    assert esperance(0.2, 3.0) < 0
    assert esperance(0.5, None) is None
    # Pari perdant : aucune mise.
    assert mise_kelly(0.2, 3.0, bankroll=100) == 0.0
    # Pari gagnant : mise positive, plafonnee a 5 % de la bankroll.
    mise = mise_kelly(0.5, 3.0, bankroll=100, fraction=0.25, plafond_pct=0.05)
    assert 0 < mise <= 5.0


def test_tendance_cote():
    assert tendance_cote(Partant(numero=1, nom="A", cote=6.0, cote_reference=10.0)) == "forte baisse"
    assert tendance_cote(Partant(numero=1, nom="A", cote=15.0, cote_reference=10.0)) == "forte hausse"
    assert tendance_cote(Partant(numero=1, nom="A", cote=10.0, cote_reference=10.0)) == "stable"
    assert tendance_cote(Partant(numero=1, nom="A")) is None


def test_probabilites_marche_sur_une_vraie_course(course_trot):
    probas = probabilites_marche(course_trot)
    assert math.isclose(sum(probas.values()), 1.0, abs_tol=1e-9)
    # Les non-partants ne recoivent pas de probabilite.
    assert all(not p.non_partant for p in course_trot.partants if p.numero in probas)


def test_overround_detecte_un_marche_impossible():
    from pmu_agent.analysis.market import cotes_incoherentes, overround
    from pmu_agent.models import Course, Partant

    def _course(cotes):
        c = Course(reunion=5, numero=5, libelle="x", discipline="ATTELE")
        c.partants = [Partant(numero=n, nom=f"C{n}", cote=v) for n, v in cotes.items()]
        return c

    # Marche normal : ~18 % de prelevement.
    normal = {1: 16, 2: 9.1, 3: 34, 4: 7, 5: 5.2, 6: 15, 8: 6.1, 9: 19, 10: 3.7, 11: 11}
    assert 1.05 < overround(normal) < 1.45
    assert cotes_incoherentes(_course(normal)) is None

    # Un 5,2 releve 52 : la somme tombe sous 1, ce qui est impossible.
    fausse = {**normal, 5: 52}
    assert overround(fausse) < 1.05
    message = cotes_incoherentes(_course(fausse))
    assert message and "taux de retour" in message

    # Rapports pris pour des cotes : somme beaucoup trop haute.
    absurde = {n: 2.0 for n in range(1, 8)}
    assert cotes_incoherentes(_course(absurde)) is not None

    # Trop peu de cotes pour conclure quoi que ce soit.
    assert overround({1: 3.0, 2: 4.0}) is None
