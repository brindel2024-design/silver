"""Mise en forme des pronostics, des programmes et des resultats."""

from __future__ import annotations

import json
from typing import Any, Dict, Iterable, List, Optional

from ..models import Arrivee, Course, Programme
from .engine import Pronostic, Selection

BADGES = {
    "base": "BASE",
    "association": "ASSOC",
    "chance": "CHANCE",
    "outsider": "OUTSID",
    "tocard": "TOCARD",
    "coup de coeur": "COEUR",
}


def _heure(course: Course) -> str:
    if not course.heure_depart:
        return "--:--"
    return course.heure_depart.strftime("%H:%M")


def _pourcent(valeur: Optional[float]) -> str:
    if valeur is None:
        return "  - "
    return f"{valeur * 100:4.1f}%"


def _cote(valeur: Optional[float]) -> str:
    return f"{valeur:.1f}" if valeur else "  - "


# ------------------------------------------------------------------ programme


def rendre_programme(programme: Programme, format: str = "texte") -> str:
    if format == "json":
        return json.dumps(
            {
                "date": programme.date,
                "reunions": [
                    {
                        "reunion": r.numero,
                        "hippodrome": r.hippodrome,
                        "pays": r.pays,
                        "specialite": r.specialite,
                        "courses": [
                            {
                                "code": c.code,
                                "libelle": c.libelle,
                                "discipline": c.discipline,
                                "distance": c.distance,
                                "partants": c.partants_declares,
                                "heure": _heure(c),
                                "paris": c.paris,
                            }
                            for c in r.courses
                        ],
                    }
                    for r in programme.reunions
                ],
            },
            ensure_ascii=False,
            indent=2,
        )

    lignes = [f"PROGRAMME DU {programme.date}", "=" * 72]
    for reunion in programme.reunions:
        lignes.append(f"\nR{reunion.numero} - {reunion.hippodrome} ({reunion.pays})")
        lignes.append("-" * 72)
        for c in reunion.courses:
            lignes.append(
                f"  {c.code:<7} {_heure(c):>5}  {(c.libelle or '')[:38]:<38} "
                f"{c.discipline[:12]:<12} {str(c.distance or '-'):>5} m "
                f"{str(c.partants_declares or '-'):>3} part."
            )
    return "\n".join(lignes)


# ------------------------------------------------------------------ pronostic


def rendre_pronostic(pronostic: Pronostic, format: str = "texte") -> str:
    if format == "json":
        return json.dumps(pronostic_en_dict(pronostic), ensure_ascii=False, indent=2)
    if format == "markdown":
        return _pronostic_markdown(pronostic)
    if format == "court":
        return _pronostic_court(pronostic)
    return _pronostic_texte(pronostic)


def _entete(pronostic: Pronostic) -> List[str]:
    c = pronostic.course
    morceaux_titre = [c.code, c.hippodrome, _heure(c) if c.heure_depart else None, c.libelle]
    titre = " - ".join(x for x in morceaux_titre if x)
    detail = " | ".join(
        x for x in [
            c.pays.title() if c.est_etrangere else None,
            c.discipline.replace("_", " ").title() if c.discipline else None,
            f"{c.distance} m" if c.distance else None,
            f"{len(c.partants_courants)} partants",
            f"{c.montant_prix:,.0f} EUR".replace(",", " ") if c.montant_prix else None,
        ] if x
    )
    return [titre, detail]


def _pronostic_texte(p: Pronostic) -> str:
    lignes: List[str] = []
    titre, detail = _entete(p)
    lignes.append("=" * 78)
    lignes.append(titre)
    lignes.append(detail)
    lignes.append("=" * 78)
    lignes.append("")
    lignes.append(f"SCENARIO   {p.scenario}")
    lignes.append(
        f"CONFIANCE  {p.confiance:.0f}/100   (ouverture du lot : {p.ouverture:.2f})"
    )
    lignes.append("")
    lignes.append("SELECTION  (classee par chance reelle : papier + marche)")
    lignes.append(
        f"  {'#':<3} {'Cheval':<22} {'Role':<7} {'Papier':>6} {'Marche':>6} "
        f"{'Gagn.':>6} {'Place':>6} {'Cote':>6} {'EV':>7}"
    )
    lignes.append("  " + "-" * 78)
    for s in p.selections:
        n = s.note
        ev = f"{n.ev * 100:+.0f}%" if n.ev is not None else "   -"
        lignes.append(
            f"  {n.numero:<3} {n.nom[:22]:<22} {BADGES.get(s.role, s.role)[:6]:<7} "
            f"{n.note:>6.1f} {_pourcent(n.p_marche):>6} "
            f"{_pourcent(n.p_finale):>6} {_pourcent(n.p_place):>6} "
            f"{_cote(n.cote):>6} {ev:>7}"
        )
    lignes.append("")
    lignes.append(
        "  Papier = note du modele sur 100 (forme, gains, engagement...). "
        "Marche = ce que disent les cotes."
    )
    lignes.append("")

    if p.coup_de_coeur:
        c = p.coup_de_coeur.note
        lignes.append(
            f"COUP DE COEUR  {c.numero}. {c.nom}"
            + (f"  (cote {c.cote:.1f})" if c.cote else "")
            + ("" if p.coeur_de_valeur else "   [meilleur rapport chance/cote, pas un pari de valeur]")
        )
        lignes.append(f"   {p.coup_de_coeur.commentaire}")
        lignes.append("")

    lignes.append("COMMENTAIRES")
    for s in p.selections:
        lignes.append(f"  {s.numero}. {s.nom}")
        lignes.append(f"     {s.commentaire}")
    lignes.append("")

    if p.value_bets:
        lignes.append("PARIS DE VALEUR (le marche paie plus que la vraie chance)")
        for n in p.value_bets:
            lignes.append(
                f"  {n.numero}. {n.nom:<22} cote {n.cote:.1f} | modele {_pourcent(n.p_finale)} "
                f"| marche {_pourcent(n.p_marche)} | EV {n.ev * 100:+.0f}%"
            )
        lignes.append("")

    if p.tickets:
        lignes.append(f"JEUX CONSEILLES  (budget total : {p.budget:.2f} EUR)")
        lignes.append(
            f"  {'Pari':<16} {'Combinaison':<44} {'Cout':>8} {'Chance':>7} {'Seuil':>9}"
        )
        lignes.append("  " + "-" * 88)
        for t in p.tickets:
            seuil = f"{t.rapport_seuil:.2f}" if t.rapport_seuil else "   -"
            lignes.append(
                f"  {t.nom[:16]:<16} {t.libelle[:44]:<44} {t.cout:>7.2f}E "
                f"{t.probabilite * 100:>6.1f}% {seuil:>9}"
            )
        for t in p.tickets:
            if t.commentaire:
                lignes.append(f"     - {t.nom} : {t.commentaire}")
        lignes.append("")
        lignes.append(
            "  Seuil = rapport minimal pour que le ticket soit rentable a long terme."
        )
        lignes.append("")

    if p.avertissements:
        lignes.append("A SAVOIR")
        for a in p.avertissements:
            lignes.append(f"  ! {a}")
        lignes.append("")

    lignes.append(
        "Analyse statistique fournie a titre informatif. Le pari hippique comporte "
        "un risque de perte ; ne jouez que ce que vous pouvez perdre."
    )
    return "\n".join(lignes)


def _pronostic_court(p: Pronostic) -> str:
    """Une ligne par course, pour balayer une journee entiere."""
    numeros = " - ".join(str(s.numero) for s in p.selections[:6])
    coeur = f" | coeur: {p.coup_de_coeur.numero}" if p.coup_de_coeur else ""
    base = p.base.numero if p.base else "-"
    return (
        f"{p.course.code:<7} {_heure(p.course):>5} {(p.course.hippodrome or '')[:14]:<14} "
        f"base {base:<3} | {numeros:<26}{coeur} | conf. {p.confiance:.0f}"
    )


def _pronostic_markdown(p: Pronostic) -> str:
    titre, detail = _entete(p)
    lignes = [f"## {titre}", "", f"*{detail}*", "", f"**Scenario.** {p.scenario}", "",
              f"**Confiance : {p.confiance:.0f}/100**", "", "### Selection", "",
              "| # | Cheval | Role | Papier | Marche | Gagnant | Place | Cote | EV |",
              "|---|--------|------|--------|--------|---------|-------|------|----|"]
    for s in p.selections:
        n = s.note
        ev = f"{n.ev * 100:+.0f} %" if n.ev is not None else "-"
        lignes.append(
            f"| {n.numero} | {n.nom} | {s.role} | {n.note:.1f} | {_pourcent(n.p_marche).strip()} "
            f"| {_pourcent(n.p_finale).strip()} | {_pourcent(n.p_place).strip()} "
            f"| {_cote(n.cote).strip()} | {ev} |"
        )
    lignes.append("")
    if p.coup_de_coeur:
        c = p.coup_de_coeur.note
        lignes.append(
            f"### Coup de coeur : {c.numero}. {c.nom}"
            + (f" (cote {c.cote:.1f})" if c.cote else "")
        )
        if not p.coeur_de_valeur:
            lignes.append("")
            lignes.append(
                "*Meilleur rapport chance / cote du lot, mais son esperance reste "
                "negative : aucun pari de valeur sur cette course.*"
            )
        lignes.append("")
        lignes.append(p.coup_de_coeur.commentaire)
        lignes.append("")
    lignes.append("### Commentaires")
    lignes.append("")
    for s in p.selections:
        lignes.append(f"- **{s.numero}. {s.nom}** — {s.commentaire}")
    lignes.append("")
    if p.tickets:
        lignes.append(f"### Jeux conseilles (budget {p.budget:.2f} EUR)")
        lignes.append("")
        lignes.append("| Pari | Combinaison | Cout | Chance | Seuil de rentabilite |")
        lignes.append("|------|-------------|------|--------|----------------------|")
        for t in p.tickets:
            seuil = f"{t.rapport_seuil:.2f}" if t.rapport_seuil else "-"
            lignes.append(
                f"| {t.nom} | {t.libelle} | {t.cout:.2f} EUR | {t.probabilite * 100:.1f} % | {seuil} |"
            )
        lignes.append("")
    if p.avertissements:
        lignes.append("### A savoir")
        lignes.append("")
        for a in p.avertissements:
            lignes.append(f"- {a}")
        lignes.append("")
    lignes.append(
        "> Analyse statistique a titre informatif. Le pari hippique comporte un "
        "risque de perte ; ne jouez que ce que vous pouvez perdre."
    )
    return "\n".join(lignes)


def pronostic_en_dict(p: Pronostic) -> Dict[str, Any]:
    return {
        "course": {
            "code": p.course.code,
            "hippodrome": p.course.hippodrome,
            "libelle": p.course.libelle,
            "discipline": p.course.discipline,
            "distance": p.course.distance,
            "partants": len(p.course.partants_courants),
            "heure": _heure(p.course),
        },
        "confiance": p.confiance,
        "ouverture": p.ouverture,
        "scenario": p.scenario,
        "selection": [
            {
                "numero": s.numero,
                "nom": s.nom,
                "role": s.role,
                "note": s.note.note,
                "p_gagnant": round(s.note.p_finale, 4),
                "p_place": round(s.note.p_place, 4),
                "p_modele": round(s.note.p_modele, 4),
                "p_marche": round(s.note.p_marche, 4) if s.note.p_marche is not None else None,
                "cote": s.note.cote,
                "ev": round(s.note.ev, 4) if s.note.ev is not None else None,
                "tendance": s.note.tendance,
                "commentaire": s.commentaire,
            }
            for s in p.selections
        ],
        "coup_de_coeur": (
            {
                "numero": p.coup_de_coeur.numero,
                "nom": p.coup_de_coeur.nom,
                "cote": p.coup_de_coeur.note.cote,
                "pari_de_valeur": p.coeur_de_valeur,
                "commentaire": p.coup_de_coeur.commentaire,
            }
            if p.coup_de_coeur
            else None
        ),
        "value_bets": [
            {"numero": n.numero, "nom": n.nom, "cote": n.cote, "ev": round(n.ev, 4)}
            for n in p.value_bets
            if n.ev is not None
        ],
        "tickets": [
            {
                "pari": t.pari,
                "nom": t.nom,
                "combinaison": t.libelle,
                "combinaisons": [list(c) for c in t.combinaisons],
                "cout": t.cout,
                "probabilite": round(t.probabilite, 4),
                "rapport_seuil": t.rapport_seuil,
                "commentaire": t.commentaire,
            }
            for t in p.tickets
        ],
        "budget": p.budget,
        "avertissements": p.avertissements,
    }


# ------------------------------------------------------------------ resultats


def rendre_resultat(course: Course, arrivee: Arrivee, format: str = "texte",
                    pronostic: Optional[Pronostic] = None) -> str:
    if format == "json":
        data = {
            "course": course.code,
            "hippodrome": course.hippodrome,
            "libelle": course.libelle,
            "arrivee": arrivee.ordre,
            "non_partants": arrivee.non_partants,
            "rapports": [
                {"pari": r.pari, "combinaison": r.combinaison, "dividende": r.dividende}
                for r in arrivee.rapports
            ],
        }
        if pronostic:
            data["controle"] = controler_pronostic(pronostic, arrivee)
        return json.dumps(data, ensure_ascii=False, indent=2)

    noms = {p.numero: p.nom for p in course.partants}
    lignes = ["=" * 78,
              f"{course.code} - {course.hippodrome} - {course.libelle}",
              "=" * 78, "", "ARRIVEE"]
    if not arrivee.ordre:
        lignes.append("  arrivee non encore disponible")
    for i, numero in enumerate(arrivee.ordre[:8], start=1):
        lignes.append(f"  {i}. {numero:<3} {noms.get(numero, '')}")
    if arrivee.non_partants:
        lignes.append("  non-partants : " + ", ".join(str(n) for n in arrivee.non_partants))
    lignes.append("")

    if arrivee.rapports:
        lignes.append("RAPPORTS (pour 1 EUR)")
        pari_courant = None
        for r in sorted(arrivee.rapports, key=lambda r: r.pari):
            if r.pari != pari_courant:
                pari_courant = r.pari
                lignes.append(f"  {r.pari.replace('_', ' ').title()}")
            lignes.append(f"     {r.combinaison:<20} {r.dividende:>10.2f} EUR")
        lignes.append("")

    if pronostic:
        controle = controler_pronostic(pronostic, arrivee)
        lignes.append("CONTROLE DU PRONOSTIC")
        lignes.append(f"  base ({controle['base']}) : {'gagnante' if controle['base_gagnante'] else ('placee' if controle['base_placee'] else 'battue')}")
        lignes.append(f"  chevaux de la selection dans les 5 premiers : {controle['dans_les_cinq']}/{controle['taille_selection']}")
        if controle["tickets_gagnants"]:
            lignes.append("  tickets gagnants : " + ", ".join(controle["tickets_gagnants"]))
        else:
            lignes.append("  aucun ticket gagnant")
        lignes.append(f"  resultat net estime : {controle['net']:+.2f} EUR")
        lignes.append("")
    return "\n".join(lignes)


def controler_pronostic(pronostic: Pronostic, arrivee: Arrivee) -> Dict[str, Any]:
    """Confronte le pronostic a l'arrivee reelle (auto-evaluation)."""
    from .verification import evaluer_tickets     # import tardif : evite un cycle

    ordre = arrivee.ordre
    selection = [s.numero for s in pronostic.selections]
    base = pronostic.base.numero if pronostic.base else None
    gains, details = evaluer_tickets(pronostic.tickets, arrivee, pronostic.course)
    return {
        "base": base,
        "base_gagnante": bool(ordre) and base == ordre[0],
        "base_placee": base in ordre[:3],
        "dans_les_cinq": len(set(selection) & set(ordre[:5])),
        "taille_selection": len(selection),
        "tickets_gagnants": [d["ticket"] for d in details if d["gagnant"]],
        "mise": round(pronostic.budget, 2),
        "gains": round(gains, 2),
        "net": round(gains - pronostic.budget, 2),
    }
