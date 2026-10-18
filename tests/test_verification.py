from pmu_agent.analysis.scoring import evaluer_course
from pmu_agent.models import Arrivee, Rapport
from pmu_agent.pronostic.tickets import construire_ticket
from pmu_agent.pronostic.verification import evaluer_tickets, ticket_gagnant


def _arrivee(course):
    return Arrivee(
        course=course.code,
        ordre=[7, 3, 12, 1, 9],
        rapports=[
            Rapport(pari="SIMPLE_GAGNANT", combinaison="7", dividende=6.4),
            Rapport(pari="SIMPLE_PLACE", combinaison="7", dividende=2.3),
            Rapport(pari="TRIO", combinaison="7-3-12", dividende=41.5),
            Rapport(pari="COUPLE_PLACE", combinaison="3-7", dividende=4.2),
        ],
    )


def test_ticket_gagnant_et_perdant(course_trot):
    evaluation = evaluer_course(course_trot)
    arrivee = _arrivee(course_trot)
    nb = len(course_trot.partants_courants)

    gagnant = construire_ticket("SIMPLE_GAGNANT", [(7,)], evaluation)
    perdant = construire_ticket("SIMPLE_GAGNANT", [(3,)], evaluation)
    assert ticket_gagnant(gagnant, arrivee, nb) is True
    assert ticket_gagnant(perdant, arrivee, nb) is False

    # 3e a l'arrivee : perdant au gagnant, gagnant au place.
    place = construire_ticket("SIMPLE_PLACE", [(12,)], evaluation)
    assert ticket_gagnant(place, arrivee, nb) is True


def test_trio_dans_le_desordre(course_trot):
    evaluation = evaluer_course(course_trot)
    arrivee = _arrivee(course_trot)
    nb = len(course_trot.partants_courants)
    desordre = construire_ticket("TRIO", [(12, 7, 3)], evaluation)
    assert ticket_gagnant(desordre, arrivee, nb) is True
    rate = construire_ticket("TRIO", [(1, 7, 3)], evaluation)
    assert ticket_gagnant(rate, arrivee, nb) is False


def test_gains_calcules_avec_les_rapports_officiels(course_trot):
    evaluation = evaluer_course(course_trot)
    arrivee = _arrivee(course_trot)
    tickets = [
        construire_ticket("SIMPLE_GAGNANT", [(7,)], evaluation),      # 1.5 x 6.4 = 9.60
        construire_ticket("COUPLE_PLACE", [(3, 7), (7, 12)], evaluation),  # 1.5 x 4.2 = 6.30
        construire_ticket("TRIO", [(1, 2, 3)], evaluation),           # perdant
    ]
    gains, details = evaluer_tickets(tickets, arrivee, course_trot)
    assert [d["gagnant"] for d in details] == [True, True, False]
    assert gains == round(1.5 * 6.4 + 1.5 * 4.2, 2)


def test_arrivee_vide_ne_paie_rien(course_trot):
    evaluation = evaluer_course(course_trot)
    ticket = construire_ticket("SIMPLE_GAGNANT", [(7,)], evaluation)
    gains, details = evaluer_tickets([ticket], Arrivee(course="R1C4"), course_trot)
    assert gains == 0.0 and details[0]["gagnant"] is False
