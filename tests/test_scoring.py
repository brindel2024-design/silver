import math

from pmu_agent.analysis.features import extraire_features
from pmu_agent.analysis.scoring import evaluer_course, expliquer
from pmu_agent.config import Settings
from pmu_agent.models import Course, Partant


def _course_test(**kwargs) -> Course:
    course = Course(
        reunion=1, numero=1, libelle="Prix test", discipline="ATTELE",
        distance=2700, paris=["E_SIMPLE_GAGNANT", "E_TRIO"], **kwargs
    )
    course.partants = [
        Partant(numero=1, nom="EXCELLENT", musique="1a 1a 2a 1a", nombre_courses=20,
                nombre_victoires=8, nombre_places=6, gains_carriere=200000.0, cote=3.0),
        Partant(numero=2, nom="CORRECT", musique="3a 4a 2a 5a", nombre_courses=20,
                nombre_victoires=2, nombre_places=8, gains_carriere=80000.0, cote=6.0),
        Partant(numero=3, nom="MODESTE", musique="8a 0a 7a 9a", nombre_courses=20,
                nombre_victoires=0, nombre_places=2, gains_carriere=15000.0, cote=25.0),
        Partant(numero=4, nom="ABSENT", musique="1a 1a 1a", non_partant=True, cote=2.0),
    ]
    return course


def test_les_probabilites_somment_a_un():
    evaluation = evaluer_course(_course_test())
    assert math.isclose(sum(n.p_finale for n in evaluation.notes), 1.0, abs_tol=1e-6)
    assert math.isclose(sum(n.p_modele for n in evaluation.notes), 1.0, abs_tol=1e-6)


def test_le_meilleur_cheval_sur_le_papier_est_devant():
    evaluation = evaluer_course(_course_test())
    assert evaluation.notes[0].numero == 1
    assert evaluation.notes[0].p_finale > evaluation.notes[-1].p_finale


def test_les_non_partants_sont_exclus():
    evaluation = evaluer_course(_course_test())
    assert 4 not in [n.numero for n in evaluation.notes]
    assert len(evaluation.notes) == 3


def test_poids_du_modele_deplace_le_classement():
    course = _course_test()
    # Le marche fait de MODESTE le favori, contre toute logique de papier.
    for p in course.partants:
        p.cote = {1: 20.0, 2: 12.0, 3: 1.8, 4: 2.0}[p.numero]
    marche = Settings()
    marche.market.poids_modele = 0.0
    papier = Settings()
    papier.market.poids_modele = 1.0
    assert evaluer_course(course, settings=marche).notes[0].numero == 3
    assert evaluer_course(course, settings=papier).notes[0].numero == 1


def test_une_donnee_manquante_ne_penalise_pas():
    course = _course_test()
    # Personne n'a de reduction kilometrique : le critere doit etre neutralise.
    evaluation = evaluer_course(course)
    assert evaluation.couverture["vitesse"] == 0.0
    assert all("vitesse" not in n.contributions for n in evaluation.notes)


def test_couverture_par_partant():
    evaluation = evaluer_course(_course_test())
    for note in evaluation.notes:
        assert 0.0 < note.couverture <= 1.0


def test_explication_lisible():
    evaluation = evaluer_course(_course_test())
    explication = expliquer(evaluation.notes[0])
    assert explication["forts"]
    assert all(isinstance(x, str) for x in explication["forts"])


def test_evaluation_sur_la_vraie_course(course_trot):
    evaluation = evaluer_course(course_trot)
    assert len(evaluation.notes) == len(course_trot.partants_courants)
    assert evaluation.a_des_cotes
    assert math.isclose(sum(n.p_finale for n in evaluation.notes), 1.0, abs_tol=1e-6)
    for note in evaluation.notes:
        assert 0.0 <= note.p_place <= 1.0
        assert note.p_place >= note.p_finale


def test_features_du_trot(course_trot):
    features = extraire_features(course_trot)
    deferres = [n for n, f in features.items() if (f["ferrure"] or 0) > 0.5]
    assert deferres, "au moins un cheval deferre des quatre pieds dans la fixture"
    # Le recul de 25 m doit couter dans la note d'engagement.
    recules = [p.numero for p in course_trot.partants_courants if p.handicap_distance]
    for numero in recules:
        assert features[numero]["engagement"] < 0


def test_le_modele_s_efface_quand_il_ne_sait_rien():
    """Melanger un modele uniforme a un marche informe gonfle les outsiders.

    Sans musique ni gains, le modele n'a aucune opinion : son poids doit
    tomber, sinon l'agent fabrique de la valeur a partir de son ignorance.
    """
    from pmu_agent.analysis.market import probabilites_marche

    # Marche realiste : les 1/cote somment a ~1.19 (prelevement PMU compris).
    cotes = {1: 2.8, 2: 4.8, 3: 5.8, 4: 7.2, 5: 8.5, 6: 11.0, 7: 15.0, 8: 26.0}
    course = Course(reunion=5, numero=5, libelle="Cotes seules", discipline="ATTELE")
    course.partants = [Partant(numero=n, nom=f"C{n}", cote=c) for n, c in cotes.items()]

    evaluation = evaluer_course(course)
    assert evaluation.poids_modele_effectif < 0.10      # contre 0.35 nominal

    # Le classement final colle au marche : aucune valeur inventee.
    marche = probabilites_marche(course)
    for note in evaluation.notes:
        assert abs(note.p_finale - marche[note.numero]) < 0.02
    # Un marche preleve : aucune esperance ne peut ressortir positive.
    assert all(n.ev is not None and n.ev < 0 for n in evaluation.notes)


def test_le_modele_garde_son_poids_quand_les_donnees_sont_la():
    evaluation = evaluer_course(_course_test())
    couverture_moyenne = sum(n.couverture for n in evaluation.notes) / len(evaluation.notes)
    assert couverture_moyenne >= 0.50
    assert evaluation.poids_modele_effectif == evaluation.settings.market.poids_modele


def test_avertissement_quand_le_modele_s_efface():
    from pmu_agent.pronostic.engine import construire_pronostic

    course = Course(reunion=5, numero=5, libelle="Cotes seules", discipline="ATTELE")
    course.partants = [
        Partant(numero=n, nom=f"C{n}", cote=c)
        for n, c in {1: 3.7, 2: 6.1, 3: 7.0, 4: 9.1, 5: 11.0, 6: 15.0, 7: 19.0, 8: 34.0}.items()
    ]
    p = construire_pronostic(course)
    assert any("celui des cotes, pas un pronostic" in a for a in p.avertissements)


def test_le_mouvement_de_cote_est_un_critere():
    """L'argent tardif est informe : une cote qui se resserre doit compter."""
    from pmu_agent.analysis.features import extraire_features

    course = Course(reunion=1, numero=1, libelle="x", discipline="ATTELE", distance=2700)
    course.partants = [
        Partant(numero=1, nom="SOUTENU", musique="3a 4a", cote=3.1, cote_reference=6.0),
        Partant(numero=2, nom="STABLE", musique="3a 4a", cote=9.0, cote_reference=8.8),
        Partant(numero=3, nom="DELAISSE", musique="3a 4a", cote=18.0, cote_reference=6.0),
        Partant(numero=4, nom="SANS_REFERENCE", musique="3a 4a", cote=10.0),
    ]
    features = extraire_features(course)
    assert features[1]["mouvement"] > 0        # cote divisee par deux
    assert abs(features[2]["mouvement"]) < 0.05
    assert features[3]["mouvement"] < 0        # cote triplee
    assert features[4]["mouvement"] is None    # pas de cote de reference

    # A musique identique, le cheval soutenu passe devant le delaisse.
    evaluation = evaluer_course(course)
    rangs = [n.numero for n in evaluation.notes]
    assert rangs.index(1) < rangs.index(3)
