import json

from pmu_agent.pronostic.engine import construire_pronostic
from pmu_agent.pronostic.render import (
    pronostic_en_dict,
    rendre_pronostic,
    rendre_resultat,
)
from pmu_agent.config import Settings


def test_pronostic_complet_sur_le_trot(course_trot):
    p = construire_pronostic(course_trot)
    assert p.base is not None
    assert len(p.selections) == 8
    assert p.coup_de_coeur is not None
    assert 0 <= p.confiance <= 100
    assert 0 <= p.ouverture <= 1
    assert p.tickets, "des jeux doivent etre proposes sur un Quinte+"
    assert p.budget <= 100 * 0.10 + 1e-9      # budget par defaut : 10 % de la bankroll
    assert all(s.commentaire for s in p.selections)
    assert "non-partants exclus" in " ".join(p.avertissements)


def test_le_coup_de_coeur_est_un_pari_de_valeur(course_trot):
    p = construire_pronostic(course_trot)
    coeur = p.coup_de_coeur.note
    assert coeur.cote and coeur.cote >= 3.5
    # On l'aime plus que le marche : c'est la definition retenue.
    assert coeur.ev is not None and coeur.ev > 0
    assert p.coeur_de_valeur is True


def test_coup_de_coeur_quand_aucun_pari_n_a_d_esperance_positive(course_trot):
    # Cotes divisees par trois : plus aucune esperance positive dans la course.
    for partant in course_trot.partants:
        if partant.cote:
            partant.cote = max(1.1, partant.cote / 3.0)
            partant.cote_reference = partant.cote
    p = construire_pronostic(course_trot)
    assert p.coeur_de_valeur is False
    assert p.value_bets == []
    assert any("aucun pari de valeur" in a for a in p.avertissements)
    # La moins mauvaise esperance, sans ponderation qui inverserait le classement.
    meilleur = max(
        (n for n in p.evaluation.notes[:8] if n.cote and n.cote >= 3.5 and n.p_finale >= 0.05),
        key=lambda n: n.ev,
    )
    assert p.coup_de_coeur.numero == meilleur.numero
    assert "pas un pari de valeur" in rendre_pronostic(p, "texte")


def test_pronostic_sans_cote(course_trot):
    for partant in course_trot.partants:
        partant.cote = None
        partant.cote_reference = None
    p = construire_pronostic(course_trot)
    assert p.selections
    assert any("aucune cote" in a for a in p.avertissements)
    assert p.confiance > 0


def test_petit_champ_signale():
    from pmu_agent.models import Course, Partant

    course = Course(reunion=1, numero=1, libelle="Prix court", discipline="ATTELE", distance=2000)
    course.partants = [
        Partant(numero=i, nom=f"CHEVAL {i}", musique="1a 2a 3a", cote=2.0 + i)
        for i in range(1, 6)
    ]
    p = construire_pronostic(course)
    assert any("petit champ" in a for a in p.avertissements)
    assert len(p.selections) == 5


def test_rendus_texte_markdown_json(course_trot):
    p = construire_pronostic(course_trot)
    texte = rendre_pronostic(p, "texte")
    assert "SELECTION" in texte and "COUP DE COEUR" in texte and "JEUX CONSEILLES" in texte
    markdown = rendre_pronostic(p, "markdown")
    assert markdown.startswith("## ") and "| # | Cheval |" in markdown
    court = rendre_pronostic(p, "court")
    assert p.course.code in court and "base" in court
    data = json.loads(rendre_pronostic(p, "json"))
    assert data["course"]["code"] == "R1C4"
    assert len(data["selection"]) == 8
    assert data["coup_de_coeur"]["numero"] == p.coup_de_coeur.numero


def test_dictionnaire_serialisable(course_trot):
    p = construire_pronostic(course_trot)
    json.dumps(pronostic_en_dict(p))       # ne doit pas lever


def test_controle_apres_arrivee(agent):
    course, arrivee = agent.resultat("2026-08-26", 1, 4)
    p = construire_pronostic(course)
    sortie = rendre_resultat(course, arrivee, "texte", pronostic=p)
    assert "ARRIVEE" in sortie and "CONTROLE DU PRONOSTIC" in sortie
    data = json.loads(rendre_resultat(course, arrivee, "json", pronostic=p))
    controle = data["controle"]
    assert controle["taille_selection"] == 8
    assert controle["net"] == round(controle["gains"] - controle["mise"], 2)


def test_budget_explicite_respecte(course_trot):
    p = construire_pronostic(course_trot, budget=5.0)
    assert p.budget <= 5.0


def test_poids_du_modele_configurable(course_trot):
    marche = Settings()
    marche.market.poids_modele = 0.0
    p = construire_pronostic(course_trot, settings=marche)
    # A poids nul, le classement suit exactement les cotes.
    cotes = sorted(
        (n.cote, n.numero) for n in p.evaluation.notes if n.cote
    )
    assert p.base.numero == cotes[0][1]


def test_reunion_etrangere_signalee_et_moins_confiante():
    from conftest import RACINE
    from pmu_agent.local import charger_fichier

    allemagne = charger_fichier(RACINE / "exemples" / "R1C3_allemagne.csv")
    assert allemagne.pays == "ALLEMAGNE" and allemagne.est_etrangere

    p = construire_pronostic(allemagne)
    assert any("reunion etrangere" in a for a in p.avertissements)
    assert "Allemagne" in p.scenario
    assert "Allemagne" in rendre_pronostic(p, "texte")

    # Meme course declaree en France : la confiance remonte.
    france = charger_fichier(RACINE / "exemples" / "R1C3_allemagne.csv")
    france.pays = "FRANCE"
    assert not france.est_etrangere
    reference = construire_pronostic(france)
    assert p.confiance < reference.confiance
    assert not any("reunion etrangere" in a for a in reference.avertissements)


def test_paris_restreints_a_l_etranger():
    from conftest import RACINE
    from pmu_agent.local import charger_fichier

    # Une reunion allemande n'ouvre pas le Quinte+ : aucun ticket ne doit
    # proposer un pari indisponible.
    course = charger_fichier(RACINE / "exemples" / "R1C3_allemagne.csv")
    p = construire_pronostic(course, budget=50.0)
    assert {t.pari for t in p.tickets} <= set(course.paris)
    assert "QUINTE_PLUS" not in {t.pari for t in p.tickets}
