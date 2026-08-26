"""Saisie manuelle d'une course (JSON ou CSV).

Sert quand l'API n'est pas joignable (reseau ferme, coupure PMU) ou quand on
veut analyser une course a partir d'un programme papier : on saisit les
partants, l'agent fait le reste. C'est le meme moteur que pour les donnees
officielles, seule la source change.

Format CSV (une ligne d'en-tete, puis un partant par ligne) :

    # code: R3C1
    # libelle: PRIX DE VINCENNES
    # discipline: ATTELE
    # distance: 2850
    # hippodrome: VINCENNES
    numero,nom,musique,cote,gains_carriere,nombre_courses,deferre
    1,IDEAL DU BOURG,1a 2a 3a 1a,4.5,180000,32,D4

Format libre (.txt), pour un copier-coller de programme : un partant par
ligne, `numero nom [musique] [cote]` dans n'importe quel ordre pour les deux
derniers.

    1 GAIDAR 1a2a3a 4.5
    2 HERMES DU CHENE 5a4a0a 12

Format JSON :

    {"course": {...}, "partants": [{...}, ...]}
"""

from __future__ import annotations

import csv
import json
import re
from dataclasses import fields as dataclass_fields
from pathlib import Path
from typing import Any, Dict, List, Optional

from .models import Course, Partant

CHAMPS_PARTANT = {f.name for f in dataclass_fields(Partant)}
CHAMPS_COURSE = {f.name for f in dataclass_fields(Course)}

# Colonnes tolerees en plus des noms de champs du modele.
ALIAS = {
    "num": "numero",
    "n": "numero",
    "cheval": "nom",
    "jockey": "driver",
    "gains": "gains_carriere",
    "courses": "nombre_courses",
    "victoires": "nombre_victoires",
    "places": "nombre_places",
    "recul": "handicap_distance",
    "poids": "handicap_poids",
    "valeur": "handicap_valeur",
    "corde": "place_corde",
    "ecart": "dernier_ecart_jours",
    "rk": "reduction_km",
    "np": "non_partant",
}

VRAI = {"1", "true", "vrai", "oui", "o", "x", "y", "yes"}

PARIS_PAR_DEFAUT = [
    "SIMPLE_GAGNANT", "SIMPLE_PLACE", "COUPLE_GAGNANT", "COUPLE_PLACE",
    "TRIO", "TIERCE", "QUARTE_PLUS", "QUINTE_PLUS", "DEUX_SUR_QUATRE", "MULTI",
]

CODE_RE = re.compile(r"^R?(\d+)\s*C?(\d+)$", re.IGNORECASE)


class ErreurSaisie(ValueError):
    """Fichier de saisie manuelle invalide."""


def _normaliser_cle(cle: str) -> str:
    cle = (cle or "").strip().lower().replace(" ", "_").replace("-", "_")
    return ALIAS.get(cle, cle)


def _convertir(champ: str, valeur: Any) -> Any:
    """Convertit une valeur texte vers le type attendu par le modele."""
    if valeur is None:
        return None
    if isinstance(valeur, str):
        valeur = valeur.strip()
        if valeur == "":
            return None
    if champ in {"non_partant", "jument_pleine", "inedit", "engagement", "favori"}:
        return str(valeur).lower() in VRAI if not isinstance(valeur, bool) else valeur
    if champ in {"numero", "age", "nombre_courses", "nombre_victoires", "nombre_places",
                 "handicap_distance", "place_corde", "reduction_km", "dernier_ecart_jours"}:
        return int(float(valeur))
    if champ in {"cote", "cote_reference", "gains_carriere", "gains_annee", "gains_victoires",
                 "handicap_poids", "handicap_valeur", "supplement",
                 "taux_driver", "taux_entraineur"}:
        return float(str(valeur).replace(",", ".").replace(" ", ""))
    return valeur


def partant_depuis_dict(donnees: Dict[str, Any]) -> Partant:
    champs: Dict[str, Any] = {}
    for cle, valeur in donnees.items():
        champ = _normaliser_cle(cle)
        if champ not in CHAMPS_PARTANT or champ == "raw":
            continue
        try:
            champs[champ] = _convertir(champ, valeur)
        except (TypeError, ValueError) as exc:
            raise ErreurSaisie(f"valeur illisible pour {champ!r} : {valeur!r}") from exc
    if not champs.get("numero"):
        raise ErreurSaisie(f"partant sans numero : {donnees}")
    if not champs.get("nom"):
        champs["nom"] = f"CHEVAL {champs['numero']}"
    champs["raw"] = dict(donnees)
    return Partant(**champs)


def course_depuis_dict(entete: Dict[str, Any]) -> Course:
    champs: Dict[str, Any] = {}
    for cle, valeur in (entete or {}).items():
        champ = _normaliser_cle(cle)
        if champ == "code":
            m = CODE_RE.match(str(valeur).strip())
            if not m:
                raise ErreurSaisie(f"code de course invalide : {valeur!r} (attendu R3C1)")
            champs["reunion"], champs["numero"] = int(m.group(1)), int(m.group(2))
            continue
        if champ in {"reunion", "numero", "distance", "partants_declares"}:
            champs[champ] = int(float(valeur))
        elif champ == "montant_prix":
            champs[champ] = float(valeur)
        elif champ == "paris":
            champs[champ] = (
                valeur if isinstance(valeur, list)
                else [p.strip().upper() for p in str(valeur).split(",") if p.strip()]
            )
        elif champ in CHAMPS_COURSE and champ not in {"partants", "raw", "ordre_arrivee"}:
            champs[champ] = str(valeur).strip()
    champs.setdefault("reunion", 1)
    champs.setdefault("numero", 1)
    champs.setdefault("libelle", "Course saisie manuellement")
    champs.setdefault("discipline", "ATTELE")
    champs["discipline"] = str(champs["discipline"]).upper().replace(" ", "_")
    champs.setdefault("paris", list(PARIS_PAR_DEFAUT))
    return Course(**champs)


def _lire_csv(chemin: Path) -> Course:
    entete: Dict[str, Any] = {}
    lignes: List[str] = []
    for ligne in chemin.read_text(encoding="utf-8-sig").splitlines():
        depouillee = ligne.strip()
        if depouillee.startswith("#"):
            # Metadonnees de course : "# distance: 2850"
            corps = depouillee.lstrip("#").strip()
            if ":" in corps:
                cle, valeur = corps.split(":", 1)
                entete[cle] = valeur
            continue
        if depouillee:
            lignes.append(ligne)
    if not lignes:
        raise ErreurSaisie(f"{chemin} ne contient aucun partant")

    dialecte = csv.Sniffer().sniff(lignes[0], delimiters=",;\t")
    lecteur = csv.DictReader(lignes, dialect=dialecte)
    course = course_depuis_dict(entete)
    course.partants = [partant_depuis_dict(ligne) for ligne in lecteur]
    return course


MUSIQUE_RE = re.compile(r"^(?:\(\d{2,4}\)|(?:\d{1,2}|Dist|Abs|Ret|DAI|DA|NP|[DTARQ])[amphsco])+$", re.I)


def _lire_texte(chemin: Path) -> Course:
    """Lit un copier-coller de programme : `numero nom [musique] [cote]`.

    Volontairement tolerant : c'est le format que l'on tape a la main ou que
    l'on colle depuis un site. Seul le numero en tete est obligatoire.
    """
    entete: Dict[str, Any] = {}
    partants: List[Dict[str, Any]] = []
    for brut in chemin.read_text(encoding="utf-8-sig").splitlines():
        ligne = brut.strip()
        if not ligne:
            continue
        if ligne.startswith("#"):
            corps = ligne.lstrip("#").strip()
            if ":" in corps:
                cle, valeur = corps.split(":", 1)
                entete[cle] = valeur
            continue
        morceaux = [m for m in re.split(r"[\s,;|]+", ligne) if m]
        if not morceaux or not morceaux[0].rstrip(".").isdigit():
            raise ErreurSaisie(
                f"ligne illisible : {ligne!r} (attendu : numero nom [musique] [cote])"
            )
        donnees: Dict[str, Any] = {"numero": int(morceaux[0].rstrip("."))}
        reste = morceaux[1:]
        # La cote est le dernier nombre decimal de la ligne.
        if reste and re.fullmatch(r"\d+(?:[.,]\d+)?", reste[-1]):
            donnees["cote"] = reste.pop()
        # La musique est le dernier bloc qui ressemble a une musique.
        for i in range(len(reste) - 1, -1, -1):
            if MUSIQUE_RE.match(reste[i]):
                donnees["musique"] = " ".join(reste[i:])
                reste = reste[:i]
                break
        if reste:
            donnees["nom"] = " ".join(reste)
        partants.append(donnees)

    if not partants:
        raise ErreurSaisie(f"{chemin} ne contient aucun partant")
    course = course_depuis_dict(entete)
    course.partants = [partant_depuis_dict(p) for p in partants]
    return course


def _lire_json(chemin: Path) -> Course:
    data = json.loads(chemin.read_text(encoding="utf-8"))
    if isinstance(data, list):
        data = {"partants": data}
    if "partants" not in data:
        raise ErreurSaisie(f"{chemin} : cle 'partants' absente")
    course = course_depuis_dict(data.get("course") or {})
    course.partants = [partant_depuis_dict(p) for p in data["partants"]]
    return course


def charger_fichier(chemin: str | Path, entete: Optional[Dict[str, Any]] = None) -> Course:
    """Charge une course saisie a la main (CSV ou JSON).

    `entete` complete ou remplace les metadonnees du fichier (options de la
    ligne de commande).
    """
    chemin = Path(chemin)
    if not chemin.exists():
        raise ErreurSaisie(f"fichier introuvable : {chemin}")
    suffixe = chemin.suffix.lower()
    if suffixe == ".json":
        course = _lire_json(chemin)
    elif suffixe in {".txt", ".text", ""}:
        course = _lire_texte(chemin)
    else:
        course = _lire_csv(chemin)

    if entete:
        remplacement = course_depuis_dict(entete)
        for cle, valeur in vars(remplacement).items():
            if cle in {"partants", "raw"} or valeur in (None, "", []):
                continue
            defaut = getattr(Course(reunion=1, numero=1, libelle="", discipline=""), cle, None)
            if valeur != defaut and cle in entete or _cle_fournie(entete, cle):
                setattr(course, cle, valeur)

    if not course.partants_courants:
        raise ErreurSaisie("aucun partant exploitable (tous non-partants ?)")
    course.partants_declares = course.partants_declares or len(course.partants_courants)
    return course


def _cle_fournie(entete: Dict[str, Any], champ: str) -> bool:
    if champ in {"reunion", "numero"} and any(_normaliser_cle(k) == "code" for k in entete):
        return True
    return any(_normaliser_cle(k) == champ for k in entete)
