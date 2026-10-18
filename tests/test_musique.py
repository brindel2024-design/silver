from pmu_agent.analysis.musique import (
    analyse_musique,
    musique_lisible,
    parse_musique,
)


def test_parse_musique_trot_avec_annee():
    perfs = parse_musique("1a 2a Da 3a 0a (24) 5a 1m")
    assert [p.brut for p in perfs] == ["1a", "2a", "Da", "3a", "0a", "5a", "1m"]
    assert perfs[0].place == 1 and perfs[0].discipline == "ATTELE"
    assert perfs[2].incident == "D" and perfs[2].place is None
    assert perfs[5].annee == 2024          # les tokens apres (24) portent l'annee
    assert perfs[6].discipline == "MONTE"


def test_parse_musique_collee_et_disciplines_galop():
    perfs = parse_musique("3p1p5p(24)2p")
    assert [p.place for p in perfs] == [3, 1, 5, 2]
    assert all(p.discipline == "PLAT" for p in perfs)
    obstacles = parse_musique("1h 4s Tc 2h")
    assert [p.discipline for p in obstacles] == ["HAIES", "STEEPLE_CHASE", "CROSS", "HAIES"]
    assert obstacles[2].incident == "T"


def test_musique_vide_ou_illisible():
    assert parse_musique("") == []
    resume = analyse_musique("")
    assert resume["forme"] is None and resume["sorties"] == 0.0


def test_courses_non_exploitables_exclues():
    # Tombe et arrete ne disent rien de la valeur : seule la 3e sortie compte.
    resume = analyse_musique("Ta Aa 2a", "ATTELE")
    assert resume["sorties"] == 3.0
    assert resume["regularite"] == 1.0     # une seule course exploitable, placee


def test_forme_recente_pese_plus_que_l_ancienne():
    en_forme = analyse_musique("1a 1a 2a 8a 8a 8a", "ATTELE")["forme"]
    en_baisse = analyse_musique("8a 8a 8a 2a 1a 1a", "ATTELE")["forme"]
    assert en_forme > en_baisse


def test_discipline_du_jour_privilegiee():
    # Musique mixte : gagnant a l'attele, mauvais au monte.
    vu_de_l_attele = analyse_musique("1a 8m", "ATTELE")["forme"]
    vu_du_monte = analyse_musique("1a 8m", "MONTE")["forme"]
    assert vu_de_l_attele > vu_du_monte


def test_tokens_colles_sans_espace():
    # "TaAa2a" ne doit pas etre lu comme un seul token illisible.
    perfs = parse_musique("TaAa2a")
    assert [p.brut.lower() for p in perfs] == ["ta", "aa", "2a"]


def test_disqualification_penalise_sans_annuler():
    propre = analyse_musique("2a 2a 2a", "ATTELE")["forme"]
    fautif = analyse_musique("Da 2a 2a", "ATTELE")["forme"]
    assert 0 < fautif < propre
    assert analyse_musique("Da 2a 2a", "ATTELE")["disqualifications"] == 1.0


def test_musique_lisible():
    assert musique_lisible("1a 2a Da 0a") == "1er, 2e, disqualifie, non classe"
    assert musique_lisible("") == "aucune reference"
