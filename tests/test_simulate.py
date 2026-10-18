import math

from pmu_agent.analysis.simulate import simuler


def test_les_frequences_simulees_retrouvent_les_probabilites():
    probas = {1: 0.40, 2: 0.30, 3: 0.20, 4: 0.10}
    sim = simuler(probas, tirages=40000, seed=1)
    for numero, p in probas.items():
        assert abs(sim.p_gagnant[numero] - p) < 0.01


def test_place_plus_probable_que_gagnant():
    sim = simuler({i: 1 / 10 for i in range(1, 11)}, tirages=5000, seed=2)
    for numero in range(1, 11):
        assert sim.p_place(numero) > sim.p_gagnant[numero]


def test_seuil_des_places_paye_selon_le_champ():
    petit = simuler({i: 1 / 6 for i in range(1, 7)}, tirages=4000, seed=3)
    grand = simuler({i: 1 / 12 for i in range(1, 13)}, tirages=4000, seed=3)
    # 6 partants : deux places payees ; 12 partants : trois places.
    assert math.isclose(petit.p_place(1), petit.p_topk(1, 2))
    assert math.isclose(grand.p_place(1), grand.p_topk(1, 3))


def test_reproductible():
    a = simuler({1: 0.5, 2: 0.3, 3: 0.2}, tirages=1000, seed=42)
    b = simuler({1: 0.5, 2: 0.3, 3: 0.2}, tirages=1000, seed=42)
    assert a.p_gagnant == b.p_gagnant


def test_frequence_sur_predicat_arbitraire():
    sim = simuler({1: 0.5, 2: 0.3, 3: 0.2}, tirages=20000, seed=5)
    tous_les_ordres = sim.frequence(lambda o: set(o[:3]) == {1, 2, 3})
    assert math.isclose(tous_les_ordres, 1.0)     # 3 partants : le trio est certain
    gagne_1 = sim.frequence(lambda o: o[0] == 1)
    assert abs(gagne_1 - 0.5) < 0.02


def test_liberer_vide_les_echantillons():
    sim = simuler({1: 0.6, 2: 0.4}, tirages=100, seed=1)
    assert sim.echantillons
    sim.liberer()
    assert sim.echantillons == []
    assert sim.frequence(lambda o: True) == 0.0


def test_course_sans_probabilites():
    sim = simuler({}, tirages=100)
    assert sim.tirages == 0 and sim.p_gagnant == {}
