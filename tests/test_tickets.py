import math

from pmu_agent.analysis.scoring import evaluer_course
from pmu_agent.config import Settings
from pmu_agent.pronostic.tickets import (
    construire_ticket,
    construire_tickets,
    cote_place_estimee,
    cout_total,
    normaliser_pari,
    paris_disponibles,
)


def test_normaliser_pari_ne_touche_que_le_prefixe():
    # Un remplacement global transformerait E_SIMPLE_GAGNANT en SIMPLGAGNANT.
    assert normaliser_pari("E_SIMPLE_GAGNANT") == "SIMPLE_GAGNANT"
    assert normaliser_pari("E_QUINTE_PLUS") == "QUINTE_PLUS"
    assert normaliser_pari("TRIO") == "TRIO"
    assert normaliser_pari(None) == ""


def test_paris_disponibles(course_trot):
    dispo = paris_disponibles(course_trot)
    assert "QUINTE_PLUS" in dispo and "SIMPLE_GAGNANT" in dispo


def test_cout_et_probabilite_d_un_trio_champ(course_trot):
    evaluation = evaluer_course(course_trot)
    base = evaluation.notes[0].numero
    autres = [n.numero for n in evaluation.notes[1:4]]
    combis = [tuple(sorted((base, a, b))) for a in autres for b in autres if a < b]
    ticket = construire_ticket("TRIO", combis, evaluation)
    assert ticket.cout == round(len(combis) * 1.0, 2)
    assert 0 < ticket.probabilite < 1
    # Le seuil de rentabilite est bien cout / probabilite.
    assert math.isclose(ticket.rapport_seuil, ticket.cout / ticket.probabilite, rel_tol=1e-3)


def test_elargir_un_champ_augmente_la_chance(course_trot):
    evaluation = evaluer_course(course_trot)
    numeros = [n.numero for n in evaluation.notes]
    petit = construire_ticket("DEUX_SUR_QUATRE", [(numeros[0], numeros[1])], evaluation)
    large = construire_ticket(
        "DEUX_SUR_QUATRE",
        [(a, b) for i, a in enumerate(numeros[:4]) for b in numeros[i + 1:4]],
        evaluation,
    )
    assert large.probabilite > petit.probabilite
    assert large.cout > petit.cout


def test_multi_facture_selon_la_largeur(course_trot):
    evaluation = evaluer_course(course_trot)
    numeros = [n.numero for n in evaluation.notes]
    en4 = construire_ticket("MULTI", [tuple(numeros[:4])], evaluation)
    en6 = construire_ticket("MULTI", [tuple(numeros[:6])], evaluation)
    assert en4.cout == 3.0 and en6.cout == 45.0
    assert en6.probabilite > en4.probabilite


def test_batterie_de_tickets_respecte_le_budget(course_trot):
    evaluation = evaluer_course(course_trot)
    tickets = construire_tickets(
        evaluation, evaluation.notes[:8], budget=12.0
    )
    assert tickets
    assert cout_total(tickets) <= 12.0


def test_aucun_ticket_sans_selection(course_trot):
    evaluation = evaluer_course(course_trot)
    assert construire_tickets(evaluation, []) == []


def test_paris_fermes_ne_sont_pas_proposes(course_trot):
    course_trot.paris = ["E_SIMPLE_PLACE"]
    evaluation = evaluer_course(course_trot)
    tickets = construire_tickets(evaluation, evaluation.notes[:8], budget=100.0)
    assert {t.pari for t in tickets} == {"SIMPLE_PLACE"}


def test_cote_place_estimee():
    assert cote_place_estimee(11.0, 16) == 4.0        # 1 + 10 x 0.30
    assert cote_place_estimee(11.0, 6) == 5.5         # deux places payees
    assert cote_place_estimee(None, 16) is None


def test_couple_gagnant_propose_et_chiffre(course_trot):
    evaluation = evaluer_course(course_trot)
    tickets = construire_tickets(evaluation, evaluation.notes[:8], budget=100.0)
    couple = next((t for t in tickets if t.pari == "COUPLE_GAGNANT"), None)
    assert couple is not None, "le couple gagnant doit figurer parmi les jeux"
    assert len(couple.combinaisons) == 3          # trois chevaux, trois paires
    assert couple.cout == 4.5                     # 3 x 1,50 EUR
    assert "en sec" in couple.commentaire

    # Le couple gagnant est plus dur que le couple place : moins probable,
    # donc un seuil de rentabilite plus eleve.
    place = next(t for t in tickets if t.pari == "COUPLE_PLACE")
    assert couple.probabilite < place.probabilite
    assert couple.rapport_seuil > place.rapport_seuil


def test_couple_gagnant_exige_les_deux_premiers(course_trot):
    from pmu_agent.models import Arrivee
    from pmu_agent.pronostic.verification import ticket_gagnant

    evaluation = evaluer_course(course_trot)
    nb = len(course_trot.partants_courants)
    ticket = construire_ticket("COUPLE_GAGNANT", [(3, 7)], evaluation)

    # 3 et 7 aux deux premieres places, ordre indifferent : gagnant.
    assert ticket_gagnant(ticket, Arrivee(course="x", ordre=[7, 3, 12]), nb) is True
    assert ticket_gagnant(ticket, Arrivee(course="x", ordre=[3, 7, 12]), nb) is True
    # 3 seulement 3e : perdu, meme si le couple place aurait paye.
    assert ticket_gagnant(ticket, Arrivee(course="x", ordre=[7, 12, 3]), nb) is False
