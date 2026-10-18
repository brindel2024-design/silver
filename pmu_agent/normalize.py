"""Conversion du JSON brut turfinfo vers le modele interne."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .models import Arrivee, Course, Partant, Programme, Rapport, Reunion


def _centimes(valeur: Any) -> Optional[float]:
    """Les gains PMU sont exprimes en centimes d'euro."""
    if valeur in (None, ""):
        return None
    try:
        return float(valeur) / 100.0
    except (TypeError, ValueError):
        return None


def _epoch_ms(valeur: Any) -> Optional[datetime]:
    if not valeur:
        return None
    try:
        return datetime.fromtimestamp(float(valeur) / 1000.0, tz=timezone.utc)
    except (TypeError, ValueError, OSError):
        return None


def _int(valeur: Any) -> Optional[int]:
    try:
        return int(valeur)
    except (TypeError, ValueError):
        return None


def _float(valeur: Any) -> Optional[float]:
    try:
        return float(valeur)
    except (TypeError, ValueError):
        return None


def course_from_json(data: Dict[str, Any], hippodrome: str = "", pays: str = "FRANCE") -> Course:
    hippo = data.get("hippodrome") or {}
    return Course(
        reunion=_int(data.get("numReunion")) or 0,
        numero=_int(data.get("numOrdre")) or 0,
        libelle=data.get("libelle") or data.get("libelleCourt") or "",
        discipline=(data.get("discipline") or data.get("specialite") or "").upper(),
        distance=_int(data.get("distance")),
        partants_declares=_int(data.get("nombreDeclaresPartants")),
        heure_depart=_epoch_ms(data.get("heureDepart")),
        hippodrome=hippo.get("libelleCourt") or hippo.get("libelleLong") or hippodrome,
        pays=pays,
        categorie=data.get("categorieParticularite") or data.get("categorieStatut"),
        conditions=data.get("conditions"),
        montant_prix=_float(data.get("montantPrix")),
        corde=data.get("corde"),
        parcours=data.get("parcours"),
        depart_type=data.get("typeDepart"),
        statut=data.get("statut") or data.get("categorieStatut"),
        paris=[p.get("typePari") for p in (data.get("paris") or []) if isinstance(p, dict)],
        ordre_arrivee=data.get("ordreArrivee") or [],
        raw=data,
    )


def programme_from_json(data: Dict[str, Any]) -> Programme:
    prog = data.get("programme") or data
    date_ms = prog.get("date")
    date_iso = ""
    dt = _epoch_ms(date_ms)
    if dt:
        date_iso = dt.strftime("%Y-%m-%d")
    reunions: List[Reunion] = []
    for r in prog.get("reunions") or []:
        hippo = r.get("hippodrome") or {}
        pays = (r.get("pays") or {}).get("libelle") or "FRANCE"
        nom_hippo = hippo.get("libelleCourt") or hippo.get("libelleLong") or ""
        reunion = Reunion(
            numero=_int(r.get("numOfficiel")) or _int(r.get("numExterne")) or 0,
            hippodrome=nom_hippo,
            date=date_iso,
            pays=pays,
            specialite=r.get("specialite"),
            nature=r.get("nature"),
            raw=r,
        )
        for c in r.get("courses") or []:
            course = course_from_json(c, hippodrome=nom_hippo, pays=pays)
            if not course.reunion:
                course.reunion = reunion.numero
            reunion.courses.append(course)
        reunions.append(reunion)
    return Programme(date=date_iso, reunions=reunions)


_DEFERRE = {
    "DEFERRE_ANTERIEURS": "DA",
    "DEFERRE_POSTERIEURS": "DP",
    "DEFERRE_ANTERIEURS_POSTERIEURS": "D4",
    "REFERRE_ANTERIEURS": "RA",
    "REFERRE_POSTERIEURS": "RP",
    "PROTEGE_ANTERIEURS": "PA",
    "PROTEGE_POSTERIEURS": "PP",
}


def partant_from_json(data: Dict[str, Any]) -> Partant:
    gains = data.get("gainsParticipant") or {}
    direct = data.get("dernierRapportDirect") or {}
    reference = data.get("dernierRapportReference") or {}
    statut = (data.get("statut") or "").upper()
    incident = data.get("incident")

    return Partant(
        numero=_int(data.get("numPmu")) or 0,
        nom=data.get("nom") or "",
        age=_int(data.get("age")),
        sexe=data.get("sexe"),
        musique=data.get("musique") or "",
        driver=data.get("driver") or data.get("jockey"),
        entraineur=data.get("entraineur"),
        proprietaire=data.get("proprietaire"),
        non_partant=statut == "NON_PARTANT" or bool(data.get("nonPartant")),
        incident=incident,
        nombre_courses=_int(data.get("nombreCourses")),
        nombre_victoires=_int(data.get("nombreVictoires")),
        nombre_places=_int(data.get("nombrePlaces")),
        gains_carriere=_centimes(gains.get("gainsCarriere")),
        gains_annee=_centimes(gains.get("gainsAnneeEnCours")),
        gains_victoires=_centimes(gains.get("gainsVictoires")),
        handicap_distance=_int(data.get("handicapDistance")),
        handicap_poids=(lambda v: v / 10.0 if v and v > 100 else v)(
            _float(data.get("handicapPoids") or data.get("poidsConditionMonteChange"))
        ),
        handicap_valeur=_float(data.get("handicapValeur")),
        place_corde=_int(data.get("placeCorde")),
        deferre=_DEFERRE.get((data.get("deferre") or "").upper()),
        oeilleres=data.get("oeilleres"),
        jument_pleine=bool(data.get("jumentPleine")),
        inedit=bool(data.get("indicateurInedit")),
        engagement=bool(data.get("engagement")),
        supplement=_centimes(data.get("supplement")),
        reduction_km=_int(data.get("reductionKilometrique")),
        dernier_ecart_jours=_int(data.get("nombreJoursDepuisDerniereCourse")),
        cote=_float(direct.get("rapport")),
        cote_reference=_float(reference.get("rapport")),
        favori=bool(direct.get("favoris") or data.get("favoris")),
        raw=data,
    )


def participants_from_json(data: Dict[str, Any]) -> List[Partant]:
    items = data.get("participants") if isinstance(data, dict) else data
    return [partant_from_json(p) for p in (items or [])]


def normaliser_pari(code: Any) -> str:
    """'E_QUINTE_PLUS' -> 'QUINTE_PLUS' (prefixe seulement)."""
    texte = str(code or "").upper()
    return texte[2:] if texte.startswith("E_") else texte


def _facteur_unite_rapports(
    course: Course, rapports_json: List[Dict[str, Any]], ordre: List[int]
) -> float:
    """Determine si les dividendes sont exprimes en euros ou en centimes.

    L'API turfinfo n'est pas homogene selon les flux. Plutot que de deviner
    sur la taille du nombre (un Quinte+ a 3 820 EUR est parfaitement normal),
    on recale le rapport du Simple Gagnant sur la cote du cheval gagnant, que
    l'on connait deja : si le rapport vaut 640 pour une cote de 6.4, le flux
    est en centimes.

    La variable d'environnement PMU_AGENT_RAPPORTS_UNITE (euros | centimes)
    force le comportement quand aucune cote n'est disponible.
    """
    forcage = os.environ.get("PMU_AGENT_RAPPORTS_UNITE", "").lower()
    if forcage == "centimes":
        return 0.01
    if forcage == "euros":
        return 1.0
    if not ordre:
        return 1.0
    gagnant = next((p for p in course.partants if p.numero == ordre[0]), None)
    cote = (gagnant.cote or gagnant.cote_reference) if gagnant else None
    if not cote:
        return 1.0
    for bloc in rapports_json or []:
        if normaliser_pari(bloc.get("typePari") or bloc.get("pari")) != "SIMPLE_GAGNANT":
            continue
        for r in bloc.get("rapports") or []:
            valeur = _float(r.get("dividendePourUnEuro"))
            if not valeur:
                continue
            if abs(valeur / 100.0 - cote) < abs(valeur - cote):
                return 0.01
            return 1.0
    return 1.0


def arrivee_from_json(
    course: Course, rapports_json: Optional[List[Dict[str, Any]]] = None
) -> Arrivee:
    """Construit l'arrivee a partir de la course (ordreArrivee) et des rapports."""
    ordre: List[int] = []
    for rang in course.ordre_arrivee or []:
        if isinstance(rang, list):
            ordre.extend(n for n in (_int(x) for x in rang) if n is not None)
        else:
            n = _int(rang)
            if n is not None:
                ordre.append(n)

    facteur = _facteur_unite_rapports(course, rapports_json or [], ordre)
    rapports: List[Rapport] = []
    for bloc in rapports_json or []:
        pari = normaliser_pari(bloc.get("typePari") or bloc.get("pari"))
        for r in bloc.get("rapports") or []:
            combi = r.get("combinaison")
            if isinstance(combi, list):
                combi = "-".join(str(x) for x in combi)
            dividende = _float(r.get("dividendePourUnEuro"))
            if dividende is None:
                dividende = _float(r.get("dividende"))
            if dividende is None:
                continue
            rapports.append(
                Rapport(
                    pari=pari,
                    combinaison=str(combi) if combi is not None else "",
                    dividende=round(dividende * facteur, 2),
                    mise_base=_float(r.get("miseBase")) or 1.0,
                )
            )

    non_partants = [p.numero for p in course.partants if p.non_partant]
    statut = (course.statut or "").upper()
    return Arrivee(
        course=course.code,
        ordre=ordre,
        non_partants=non_partants,
        rapports=rapports,
        definitif=bool(ordre)
        and statut in {"ARRIVEE_DEFINITIVE", "FIN_COURSE", "ARRIVEE", ""},
    )
