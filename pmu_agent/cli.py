"""Interface en ligne de commande de l'agent PMU."""

from __future__ import annotations

import argparse
import json
import logging
import re
import shutil
import sys
from pathlib import Path
from typing import List, Optional, Tuple

from .agent import AgentPMU, aujourdhui
from .api.client import PmuApiError, PmuClient
from .backtest import backtester, derniers_jours
from .calibration import (
    CHEMIN_PROFIL_DEFAUT,
    Profil,
    appliquer_profil,
    calibrer,
    collecter,
)
from .config import CACHE_DIR, DEFAULT_SETTINGS, Settings
from .local import ErreurSaisie, charger_fichier
from .opportunites import CriteresValeur, rendre_opportunites, scanner_journee
from .pronostic.engine import construire_pronostic
from .pronostic.tickets import paris_disponibles
from .pronostic.render import (
    rendre_pronostic,
    rendre_programme,
    rendre_resultat,
)

CODE_COURSE = re.compile(r"^R?(\d+)\s*[-/ ]?\s*C?(\d+)$", re.IGNORECASE)


def parser_code(code: str) -> Tuple[int, int]:
    """'R1C3', 'r1c3', '1C3', '1-3' -> (1, 3)."""
    m = CODE_COURSE.match(code.strip())
    if not m:
        raise argparse.ArgumentTypeError(
            f"code de course invalide : {code!r} (attendu : R1C3)"
        )
    return int(m.group(1)), int(m.group(2))


def parser_reunions(valeur: Optional[str]) -> Optional[List[int]]:
    if not valeur:
        return None
    return [int(x.strip().lstrip("Rr")) for x in valeur.split(",") if x.strip()]


def _charger_profil(args: argparse.Namespace, settings: Settings) -> Optional[Profil]:
    """Applique un profil calibre s'il en existe un.

    Le profil par defaut est pris automatiquement : une fois calibre, il doit
    servir, sinon la calibration ne sert a rien. --sans-profil revient aux
    reglages livres.
    """
    if getattr(args, "sans_profil", False):
        return None
    chemin = Path(args.profil) if getattr(args, "profil", None) else CHEMIN_PROFIL_DEFAUT
    try:
        profil = Profil.charger(chemin)
    except (FileNotFoundError, ValueError, TypeError, json.JSONDecodeError):
        if getattr(args, "profil", None):
            print(f"attention : profil illisible ({chemin})", file=sys.stderr)
        return None
    appliquer_profil(settings, profil)
    print(
        f"profil calibre actif : {profil.courses_apprentissage} courses, "
        f"poids du modele {profil.poids_modele:.2f} ({chemin})",
        file=sys.stderr,
    )
    return profil


def _agent(args: argparse.Namespace) -> AgentPMU:
    settings = Settings()
    if getattr(args, "bankroll", None):
        settings.staking.bankroll = args.bankroll
    if getattr(args, "simulations", None):
        settings.simulations = args.simulations
    _charger_profil(args, settings)
    # Les options explicites priment toujours sur le profil.
    if getattr(args, "poids_modele", None) is not None:
        settings.market.poids_modele = args.poids_modele
    client = PmuClient(
        cache_dir=getattr(args, "cache_dir", None) or CACHE_DIR,
        offline=getattr(args, "offline", False),
    )
    return AgentPMU(client=client, settings=settings)


# ------------------------------------------------------------------ commandes


def cmd_programme(args: argparse.Namespace) -> int:
    agent = _agent(args)
    programme = agent.programme(args.date)
    print(rendre_programme(programme, format=args.format))
    return 0


def cmd_pronostic(args: argparse.Namespace) -> int:
    agent = _agent(args)
    reunion, course = args.course
    pronostic = agent.pronostic(
        date=args.date,
        reunion=reunion,
        course=course,
        budget=args.budget,
        avec_historique=not args.rapide,
    )
    print(rendre_pronostic(pronostic, format=args.format))
    return 0


def cmd_local(args: argparse.Namespace) -> int:
    """Pronostic sur une course saisie a la main (sans API)."""
    entete = {
        cle: valeur
        for cle, valeur in (
            ("code", args.code),
            ("libelle", args.libelle),
            ("discipline", args.discipline),
            ("distance", args.distance),
            ("hippodrome", args.hippodrome),
            ("paris", args.paris),
        )
        if valeur
    }
    course = charger_fichier(args.fichier, entete)
    settings = _agent(args).settings
    pronostic = construire_pronostic(course, settings=settings, budget=args.budget)
    print(rendre_pronostic(pronostic, format=args.format))
    return 0


def cmd_journee(args: argparse.Namespace) -> int:
    agent = _agent(args)
    pronostics = agent.pronostics_journee(
        date=args.date,
        reunions=parser_reunions(args.reunions),
        budget_par_course=args.budget,
    )
    if args.quinte:
        pronostics = [p for p in pronostics if "QUINTE_PLUS" in paris_disponibles(p.course)]
    if not pronostics:
        print("aucune course analysable pour cette journee")
        return 1
    if args.format == "court":
        print(f"PRONOSTICS DU {args.date or aujourdhui()}  ({len(pronostics)} courses)")
        print("=" * 96)
        for p in pronostics:
            print(rendre_pronostic(p, format="court"))
        return 0
    if args.format == "json":
        import json
        from .pronostic.render import pronostic_en_dict

        print(json.dumps([pronostic_en_dict(p) for p in pronostics], ensure_ascii=False, indent=2))
        return 0
    for p in pronostics:
        print(rendre_pronostic(p, format=args.format))
        print()
    return 0


def cmd_valeur(args: argparse.Namespace) -> int:
    """Scanne la journee et remonte les grosses cotes sous-estimees."""
    agent = _agent(args)
    criteres = CriteresValeur(
        cote_min=args.cote_min,
        cote_max=args.cote_max,
        p_min=args.chance_min,
        ev_min=args.ev_min,
        limite=args.limite,
    )
    opportunites = scanner_journee(
        agent,
        date=args.date,
        reunions=parser_reunions(args.reunions),
        criteres=criteres,
        a_venir=not args.toutes,
    )
    print(
        rendre_opportunites(
            opportunites,
            format=args.format,
            date=args.date or aujourdhui(),
            staking=agent.settings.staking,
        )
    )
    return 0


def cmd_quinte(args: argparse.Namespace) -> int:
    agent = _agent(args)
    course = agent.quinte_du_jour(args.date)
    if course is None:
        print("aucun Quinte+ trouve pour cette date")
        return 1
    pronostic = agent.pronostic(
        date=args.date,
        reunion=course.reunion,
        course=course.numero,
        budget=args.budget,
        avec_historique=not args.rapide,
    )
    print(rendre_pronostic(pronostic, format=args.format))
    return 0


def cmd_resultats(args: argparse.Namespace) -> int:
    agent = _agent(args)
    if args.course:
        reunion, course = args.course
        objet, arrivee = agent.resultat(args.date, reunion, course)
        pronostic = None
        if args.controle:
            pronostic = agent.pronostic(
                date=args.date, reunion=reunion, course=course, avec_historique=False
            )
        print(rendre_resultat(objet, arrivee, format=args.format, pronostic=pronostic))
        return 0

    sorties = agent.resultats_journee(args.date, parser_reunions(args.reunions))
    if not sorties:
        print("aucun resultat disponible pour cette journee")
        return 1
    for objet, arrivee in sorties:
        if args.format == "court":
            ordre = " - ".join(str(n) for n in arrivee.ordre[:5])
            print(f"{objet.code:<7} {objet.hippodrome[:16]:<16} arrivee : {ordre}")
        else:
            print(rendre_resultat(objet, arrivee, format=args.format))
    return 0


def cmd_backtest(args: argparse.Namespace) -> int:
    agent = _agent(args)
    dates = args.dates.split(",") if args.dates else derniers_jours(args.jours, args.date)
    resultat = backtester(
        agent,
        dates,
        reunions=parser_reunions(args.reunions),
        quinte_seulement=args.quinte,
    )
    print(resultat.resume())
    return 0 if resultat.courses else 1


def cmd_calibrer(args: argparse.Namespace) -> int:
    """Apprend les coefficients du modele sur des journees deja courues."""
    args.sans_profil = True          # on calibre a partir des reglages livres
    agent = _agent(args)
    dates = args.dates.split(",") if args.dates else derniers_jours(args.jours, args.date)
    print(f"collecte de {len(dates)} journees ...", file=sys.stderr)
    echantillons = collecter(agent, dates, reunions=parser_reunions(args.reunions))
    print(f"{len(echantillons)} courses exploitables", file=sys.stderr)
    try:
        profil = calibrer(
            echantillons,
            part_validation=args.validation,
            regularisation=args.regularisation,
        )
    except ValueError as exc:
        print(f"erreur : {exc}", file=sys.stderr)
        return 2
    print(profil.resume())
    if not args.essai:
        chemin = profil.sauver(Path(args.sortie) if args.sortie else None)
        print(f"\nprofil enregistre dans {chemin}")
        print("il sera utilise automatiquement par les prochaines commandes")
    return 0


def cmd_profil(args: argparse.Namespace) -> int:
    """Affiche le profil calibre actuellement en place."""
    chemin = Path(args.profil) if args.profil else CHEMIN_PROFIL_DEFAUT
    try:
        print(Profil.charger(chemin).resume())
    except FileNotFoundError:
        print(
            f"aucun profil calibre ({chemin}).\n"
            "Lancez : pmu-agent calibrer --jours 90"
        )
        return 1
    return 0


def cmd_cache(args: argparse.Namespace) -> int:
    cible = args.cache_dir or CACHE_DIR
    if args.purger:
        shutil.rmtree(cible, ignore_errors=True)
        print(f"cache supprime : {cible}")
        return 0
    if not cible.exists():
        print(f"cache vide ({cible})")
        return 0
    fichiers = list(cible.glob("*.json"))
    taille = sum(f.stat().st_size for f in fichiers) / 1_048_576
    print(f"{len(fichiers)} fichiers en cache, {taille:.1f} Mo, dans {cible}")
    return 0


# ---------------------------------------------------------------- assemblage


def construire_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pmu-agent",
        description="Analyse et pronostics professionnels sur les courses PMU",
    )
    parser.add_argument("--date", help="date au format YYYY-MM-DD (defaut : aujourd'hui)")
    parser.add_argument("--offline", action="store_true", help="n'utiliser que le cache local")
    parser.add_argument("--cache-dir", type=lambda p: __import__("pathlib").Path(p))
    parser.add_argument("--bankroll", type=float, help="capital de jeu, pour le calcul des mises")
    parser.add_argument("--simulations", type=int, help="nombre de courses simulees (defaut 20000)")
    parser.add_argument(
        "--poids-modele",
        type=float,
        help="poids du modele face au marche, entre 0 et 1 (defaut 0.35)",
    )
    parser.add_argument(
        "--profil", help="chemin d'un profil calibre (defaut : celui du cache)"
    )
    parser.add_argument(
        "--sans-profil",
        action="store_true",
        help="ignorer le profil calibre et utiliser les reglages livres",
    )
    parser.add_argument("-v", "--verbose", action="store_true")

    sous = parser.add_subparsers(dest="commande", required=True)

    p = sous.add_parser("programme", help="programme des courses du jour")
    p.add_argument("--format", choices=["texte", "json"], default="texte")
    p.set_defaults(func=cmd_programme)

    p = sous.add_parser("pronostic", help="pronostic complet sur une course")
    p.add_argument("course", type=parser_code, help="code de la course, ex : R1C3")
    p.add_argument("--format", choices=["texte", "markdown", "json", "court"], default="texte")
    p.add_argument("--budget", type=float, help="budget maximal de jeu sur la course")
    p.add_argument("--rapide", action="store_true", help="sans les performances detaillees")
    p.set_defaults(func=cmd_pronostic)

    p = sous.add_parser(
        "local",
        help="pronostic sur une course saisie a la main (CSV ou JSON, sans API)",
    )
    p.add_argument("fichier", help="fichier des partants (.csv ou .json)")
    p.add_argument("--code", help="code de la course, ex : R3C1")
    p.add_argument("--libelle", help="nom de la course")
    p.add_argument("--discipline", help="ATTELE, MONTE, PLAT, HAIES, STEEPLE_CHASE, CROSS")
    p.add_argument("--distance", type=int, help="distance en metres")
    p.add_argument("--hippodrome")
    p.add_argument("--paris", help="paris ouverts, separes par des virgules")
    p.add_argument("--budget", type=float, help="budget maximal de jeu sur la course")
    p.add_argument("--format", choices=["texte", "markdown", "json", "court"], default="texte")
    p.set_defaults(func=cmd_local)

    p = sous.add_parser("journee", help="pronostics sur toutes les courses de la journee")
    p.add_argument("--format", choices=["court", "texte", "markdown", "json"], default="court")
    p.add_argument("--reunions", help="filtrer, ex : R1,R2")
    p.add_argument("--budget", type=float, help="budget par course")
    p.add_argument("--quinte", action="store_true", help="uniquement les supports du Quinte+")
    p.set_defaults(func=cmd_journee)

    p = sous.add_parser(
        "valeur",
        help="detecter les grosses cotes sous-estimees sur les courses du jour",
    )
    p.add_argument("--cote-min", type=float, default=8.0, help="cote plancher (defaut 8)")
    p.add_argument("--cote-max", type=float, default=60.0, help="cote plafond (defaut 60)")
    p.add_argument(
        "--chance-min",
        type=float,
        default=0.05,
        help="probabilite de victoire minimale (defaut 0.05)",
    )
    p.add_argument(
        "--ev-min", type=float, default=0.20, help="esperance minimale par euro (defaut 0.20)"
    )
    p.add_argument("--limite", type=int, default=20)
    p.add_argument("--reunions", help="filtrer, ex : R1,R2")
    p.add_argument(
        "--toutes",
        action="store_true",
        help="inclure les courses deja courues (analyse a posteriori)",
    )
    p.add_argument("--format", choices=["texte", "json"], default="texte")
    p.set_defaults(func=cmd_valeur)

    p = sous.add_parser("quinte", help="pronostic sur le Quinte+ du jour")
    p.add_argument("--format", choices=["texte", "markdown", "json"], default="texte")
    p.add_argument("--budget", type=float)
    p.add_argument("--rapide", action="store_true")
    p.set_defaults(func=cmd_quinte)

    p = sous.add_parser("resultats", help="arrivees et rapports officiels")
    p.add_argument("course", nargs="?", type=parser_code, help="code de la course, ex : R1C3")
    p.add_argument("--format", choices=["texte", "json", "court"], default="texte")
    p.add_argument("--reunions", help="filtrer, ex : R1,R2")
    p.add_argument(
        "--controle",
        action="store_true",
        help="confronter le pronostic de l'agent a l'arrivee reelle",
    )
    p.set_defaults(func=cmd_resultats)

    p = sous.add_parser("backtest", help="mesurer le modele sur des journees passees")
    p.add_argument("--jours", type=int, default=7, help="nombre de jours a rejouer")
    p.add_argument("--dates", help="liste de dates ISO separees par des virgules")
    p.add_argument("--reunions", help="filtrer, ex : R1,R2")
    p.add_argument("--quinte", action="store_true", help="uniquement les Quinte+")
    p.set_defaults(func=cmd_backtest)

    p = sous.add_parser(
        "calibrer",
        help="apprendre les coefficients du modele sur des journees passees",
    )
    p.add_argument("--jours", type=int, default=90, help="nombre de jours a collecter")
    p.add_argument("--dates", help="liste de dates ISO separees par des virgules")
    p.add_argument("--reunions", help="filtrer, ex : R1,R2")
    p.add_argument("--sortie", help="chemin du profil a ecrire")
    p.add_argument(
        "--validation", type=float, default=0.25, help="part des courses gardees pour la mesure"
    )
    p.add_argument("--regularisation", type=float, default=0.02)
    p.add_argument("--essai", action="store_true", help="calibrer sans enregistrer")
    p.set_defaults(func=cmd_calibrer)

    p = sous.add_parser("profil", help="afficher le profil calibre en place")
    p.set_defaults(func=cmd_profil)

    p = sous.add_parser("cache", help="etat ou purge du cache local")
    p.add_argument("--purger", action="store_true")
    p.set_defaults(func=cmd_cache)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = construire_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )
    try:
        return args.func(args)
    except (PmuApiError, ErreurSaisie) as exc:
        print(f"erreur : {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
