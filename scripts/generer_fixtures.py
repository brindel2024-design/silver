"""Genere le jeu de donnees de demonstration (fixtures/).

Les fichiers produits imitent le format de l'API turfinfo et respectent la
convention de nommage du cache disque : le dossier fixtures/ peut donc etre
utilise directement comme cache pre-rempli.

    python3 scripts/generer_fixtures.py
    pmu-agent --offline --cache-dir fixtures --date 2026-08-26 pronostic R1C4
"""

from __future__ import annotations

import json
import random
from datetime import datetime, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
FIXTURES = RACINE / "fixtures"
DATE_ISO = "2026-08-26"
DATE_PMU = "26082026"

rng = random.Random(20260826)


def epoch(heure: str) -> int:
    dt = datetime.strptime(f"{DATE_ISO} {heure}", "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
    return int(dt.timestamp() * 1000)


TROTTEURS = [
    "IDEAL DU BOURG", "IMPERIAL QUESNOT", "ISCHIA DES BOIS", "IVOIRE DE CROUAY",
    "IGOR DU CHENE", "INDIRA DE VANDEL", "IRON MADRIK", "ISATIS DU RIB",
    "ILLICO DE BANVILLE", "IMAGE ROYALE", "IRISH FLIGHT", "IVANHOE DU PONT",
    "ISLANDE DU DOLLAR", "IXIA DE LOUVIERE", "ITALO DES CHAMPS", "IRIS DU HOULEY",
]

GALOPEURS = [
    "SILVER LINING", "MARQUISE DE SADE", "VENT D'AUTAN", "ROCK THE CASBAH",
    "PETIT BONHEUR", "CAP FERRAT", "LADY MONTMARTRE", "TAMBOUR BATTANT",
    "SOLEIL LEVANT", "GRAND CRU", "BELLE EPOQUE", "NUIT BLANCHE",
    "COUP DE TABAC", "ETOILE FILANTE",
]

DRIVERS = [
    "J-M BAZIRE", "F NIVARD", "E RAFFIN", "A ABRIVARD", "D THOMAIN", "M ABRIVARD",
    "Y LEBOURGEOIS", "C MARTENS", "B GOETZ", "G GELORMINI", "P VERCRUYSSE",
    "T LE BELLER", "N BAZIRE", "A LAMY", "JLC DERSOIR", "R DERIEUX",
]

JOCKEYS = [
    "M GUYON", "C DEMURO", "A LEMAITRE", "S PASQUIER", "PC BOUDOT", "T BACHELOT",
    "M BARZALONA", "A HAMELIN", "F VERON", "E HARDOUIN", "G MOSSE", "V CHEMINAUD",
    "J CLAUDIC", "L BOISSEAU",
]

ENTRAINEURS = [
    "S GUARATO", "P ALLAIRE", "JP DUBOIS", "F SOULOY", "T RAFFEGEAU", "LC ABRIVARD",
    "S ROGER", "AC ROUGET", "JC ROUGET", "F HEAD", "C FERLAND", "N CLEMENT",
]

MUSIQUES_TROT = [
    "1a 2a 3a 1a 4a (25) 2a 1a", "2a 1a Da 5a 3a (25) 1a 6a", "3a 4a 2a 0a 1a (25) 3a",
    "Da 1a 2a 3a Da (25) 4a", "5a 6a 3a 2a 4a (25) 5a", "1a 1a 2a 1a 3a (25) 2a",
    "0a 7a 5a 8a 0a (25) 6a", "4a 3a 5a 2a 6a (25) 3a", "2a 5a 4a 3a 0a (25) 7a",
    "6a 0a 8a 4a 5a (25) 0a", "1m 2a 4a 3a 1a (25) 2m", "7a 4a 6a 5a 3a (25) 4a",
    "Aa 0a 6a 7a 5a (25) 8a", "3a 2a 1a 4a 2a (25) 1a", "8a 5a 0a 6a 7a (25) 4a",
    "5a 3a 7a 0a 2a (25) 6a",
]

MUSIQUES_PLAT = [
    "1p 3p 2p 1p 4p (25) 2p", "2p 1p 5p 3p 2p (25) 1p", "4p 2p 3p 6p 1p (25) 3p",
    "3p 5p 4p 2p 0p (25) 4p", "0p 6p 8p 5p 7p (25) 0p", "1p 4p 2p 5p 3p (25) 2p",
    "5p 3p 6p 4p 2p (25) 5p", "6p 7p 5p 0p 8p (25) 6p", "2p 2p 1p 3p 5p (25) 1p",
    "7p 0p 6p 8p 4p (25) 7p", "3p 1p 4p 2p 6p (25) 3p", "8p 6p 0p 7p 5p (25) 0p",
    "4p 5p 3p 1p 2p (25) 4p", "0p 8p 7p 6p 0p (25) 5p",
]


def cotes_realistes(n: int, overround: float = 1.22) -> list:
    """Genere des cotes coherentes : somme des probabilites implicites > 1."""
    forces = sorted((rng.paretovariate(1.6) for _ in range(n)), reverse=True)
    total = sum(forces)
    probas = [f / total * overround for f in forces]
    return [round(max(1.1, min(1.0 / p, 99.0)), 1) for p in probas]


def participants_trot() -> dict:
    n = 16
    cotes = cotes_realistes(n)
    rng.shuffle(cotes)
    participants = []
    for i in range(n):
        numero = i + 1
        recul = 0 if numero <= 9 else 25
        deferre = rng.choice(
            [None, None, "DEFERRE_ANTERIEURS_POSTERIEURS", "DEFERRE_ANTERIEURS", "DEFERRE_POSTERIEURS"]
        )
        courses = rng.randint(18, 70)
        victoires = rng.randint(1, max(2, courses // 6))
        places = rng.randint(victoires, max(victoires + 1, courses // 3))
        gains = rng.randint(25_000, 420_000)
        cote = cotes[i]
        participants.append(
            {
                "numPmu": numero,
                "nom": TROTTEURS[i],
                "age": rng.randint(4, 9),
                "sexe": rng.choice(["MALES", "FEMELLES", "HONGRES"]),
                "race": "TROTTEUR FRANCAIS",
                "statut": "PARTANT" if numero != 13 else "NON_PARTANT",
                "driver": DRIVERS[i],
                "entraineur": rng.choice(ENTRAINEURS),
                "musique": MUSIQUES_TROT[i],
                "nombreCourses": courses,
                "nombreVictoires": victoires,
                "nombrePlaces": places,
                "gainsParticipant": {
                    "gainsCarriere": gains * 100,
                    "gainsVictoires": int(gains * 0.45) * 100,
                    "gainsPlace": int(gains * 0.3) * 100,
                    "gainsAnneeEnCours": rng.randint(4_000, 90_000) * 100,
                },
                "handicapDistance": recul,
                "deferre": deferre,
                "reductionKilometrique": rng.randint(1_105_000, 1_165_000) // 1000,
                "nombreJoursDepuisDerniereCourse": rng.choice([9, 14, 18, 21, 26, 35, 48, 120]),
                "indicateurInedit": False,
                "dernierRapportDirect": {"rapport": cote, "typeRapport": "DIRECT"},
                "dernierRapportReference": {
                    "rapport": round(cote * rng.uniform(0.85, 1.2), 1),
                    "typeRapport": "REFERENCE",
                },
                "engagement": True,
                "supplement": 0,
            }
        )
    return {"participants": participants}


def participants_plat() -> dict:
    n = 14
    cotes = cotes_realistes(n, overround=1.20)
    rng.shuffle(cotes)
    participants = []
    for i in range(n):
        numero = i + 1
        courses = rng.randint(6, 32)
        victoires = rng.randint(0, max(1, courses // 7))
        places = rng.randint(victoires, max(victoires + 1, courses // 3))
        gains = rng.randint(8_000, 180_000)
        cote = cotes[i]
        participants.append(
            {
                "numPmu": numero,
                "nom": GALOPEURS[i],
                "age": rng.randint(3, 7),
                "sexe": rng.choice(["MALES", "FEMELLES", "HONGRES"]),
                "race": "PUR SANG",
                "statut": "PARTANT",
                "jockey": JOCKEYS[i],
                "entraineur": rng.choice(ENTRAINEURS),
                "musique": MUSIQUES_PLAT[i],
                "nombreCourses": courses,
                "nombreVictoires": victoires,
                "nombrePlaces": places,
                "gainsParticipant": {
                    "gainsCarriere": gains * 100,
                    "gainsVictoires": int(gains * 0.5) * 100,
                    "gainsAnneeEnCours": rng.randint(2_000, 60_000) * 100,
                },
                "handicapPoids": round(rng.uniform(52.0, 60.0), 1),
                "handicapValeur": rng.randint(26, 42),
                "placeCorde": numero,
                "oeilleres": rng.choice(["SANS_OEILLERES", "OEILLERES_CLASSIQUES", "OEILLERES_AUSTRALIENNES"]),
                "nombreJoursDepuisDerniereCourse": rng.choice([12, 16, 21, 28, 40, 60, 95]),
                "dernierRapportDirect": {"rapport": cote},
                "dernierRapportReference": {"rapport": round(cote * rng.uniform(0.85, 1.25), 1)},
            }
        )
    return {"participants": participants}


PARIS_QUINTE = [
    {"typePari": "E_SIMPLE_GAGNANT"}, {"typePari": "E_SIMPLE_PLACE"},
    {"typePari": "E_COUPLE_GAGNANT"}, {"typePari": "E_COUPLE_PLACE"},
    {"typePari": "E_TRIO"}, {"typePari": "E_TIERCE"},
    {"typePari": "E_QUARTE_PLUS"}, {"typePari": "E_QUINTE_PLUS"},
    {"typePari": "E_DEUX_SUR_QUATRE"}, {"typePari": "E_MULTI"},
]
PARIS_SIMPLES = [
    {"typePari": "E_SIMPLE_GAGNANT"}, {"typePari": "E_SIMPLE_PLACE"},
    {"typePari": "E_COUPLE_GAGNANT"}, {"typePari": "E_COUPLE_PLACE"},
    {"typePari": "E_TRIO"}, {"typePari": "E_DEUX_SUR_QUATRE"}, {"typePari": "E_MULTI"},
]


def programme() -> dict:
    return {
        "programme": {
            "date": epoch("00:00"),
            "reunions": [
                {
                    "numOfficiel": 1,
                    "hippodrome": {"libelleCourt": "VINCENNES", "libelleLong": "HIPPODROME DE VINCENNES", "code": "VIN"},
                    "pays": {"code": "FRA", "libelle": "FRANCE"},
                    "nature": "DIURNE",
                    "specialite": "TROT",
                    "courses": [
                        {
                            "numReunion": 1, "numOrdre": 1, "libelle": "PRIX DE CHATILLON",
                            "libelleCourt": "P. CHATILLON", "discipline": "ATTELE",
                            "specialite": "ATTELE", "distance": 2175, "distanceUnit": "METRE",
                            "nombreDeclaresPartants": 14, "heureDepart": epoch("12:20"),
                            "montantPrix": 42000, "categorieParticularite": "COURSE_D",
                            "conditions": "Pour 5 a 8 ans n'ayant pas gagne 90.000",
                            "paris": PARIS_SIMPLES, "categorieStatut": "FIN_COURSE",
                            "ordreArrivee": [[4], [9], [2], [11], [7]],
                        },
                        {
                            "numReunion": 1, "numOrdre": 4, "libelle": "PRIX DE L'ETOILE",
                            "libelleCourt": "P. ETOILE", "discipline": "ATTELE",
                            "specialite": "ATTELE", "distance": 2700, "distanceUnit": "METRE",
                            "nombreDeclaresPartants": 16, "heureDepart": epoch("15:15"),
                            "montantPrix": 120000, "categorieParticularite": "COURSE_B",
                            "conditions": "Pour 6 a 10 ans ayant gagne au moins 100.000",
                            "paris": PARIS_QUINTE, "categorieStatut": "ARRIVEE_DEFINITIVE",
                            "ordreArrivee": [[7], [3], [12], [1], [9]],
                        },
                    ],
                },
                {
                    "numOfficiel": 2,
                    "hippodrome": {"libelleCourt": "DEAUVILLE", "libelleLong": "HIPPODROME DE DEAUVILLE", "code": "DEA"},
                    "pays": {"code": "FRA", "libelle": "FRANCE"},
                    "nature": "DIURNE",
                    "specialite": "GALOP",
                    "courses": [
                        {
                            "numReunion": 2, "numOrdre": 3, "libelle": "PRIX DE LA TOUQUES",
                            "libelleCourt": "P. TOUQUES", "discipline": "PLAT",
                            "specialite": "PLAT", "distance": 1600, "distanceUnit": "METRE",
                            "nombreDeclaresPartants": 14, "heureDepart": epoch("14:35"),
                            "montantPrix": 52000, "categorieParticularite": "HANDICAP",
                            "corde": "CORDE_DROITE",
                            "conditions": "Handicap divise - Reference +21",
                            "paris": PARIS_SIMPLES, "categorieStatut": "PROGRAMMEE",
                        }
                    ],
                },
            ],
        }
    }


def rapports_r1c4() -> list:
    return [
        {"typePari": "E_SIMPLE_GAGNANT", "rapports": [{"combinaison": "7", "dividendePourUnEuro": 6.4, "miseBase": 1}]},
        {"typePari": "E_SIMPLE_PLACE", "rapports": [
            {"combinaison": "7", "dividendePourUnEuro": 2.3, "miseBase": 1},
            {"combinaison": "3", "dividendePourUnEuro": 1.9, "miseBase": 1},
            {"combinaison": "12", "dividendePourUnEuro": 3.1, "miseBase": 1},
        ]},
        {"typePari": "E_COUPLE_PLACE", "rapports": [
            {"combinaison": "3-7", "dividendePourUnEuro": 4.2, "miseBase": 1},
            {"combinaison": "7-12", "dividendePourUnEuro": 7.8, "miseBase": 1},
            {"combinaison": "3-12", "dividendePourUnEuro": 6.9, "miseBase": 1},
        ]},
        {"typePari": "E_TRIO", "rapports": [{"combinaison": "7-3-12", "dividendePourUnEuro": 41.5, "miseBase": 1}]},
        {"typePari": "E_TIERCE", "rapports": [{"combinaison": "7-3-12", "dividendePourUnEuro": 118.4, "miseBase": 1}]},
        {"typePari": "E_QUARTE_PLUS", "rapports": [{"combinaison": "7-3-12-1", "dividendePourUnEuro": 486.2, "miseBase": 1.3}]},
        {"typePari": "E_QUINTE_PLUS", "rapports": [{"combinaison": "7-3-12-1-9", "dividendePourUnEuro": 3820.5, "miseBase": 2}]},
        {"typePari": "E_DEUX_SUR_QUATRE", "rapports": [{"combinaison": "3-7", "dividendePourUnEuro": 9.6, "miseBase": 3}]},
        {"typePari": "E_MULTI", "rapports": [{"combinaison": "1-3-7-12", "dividendePourUnEuro": 94.0, "miseBase": 3}]},
    ]


def rapports_r1c1() -> list:
    return [
        {"typePari": "E_SIMPLE_GAGNANT", "rapports": [{"combinaison": "4", "dividendePourUnEuro": 3.2, "miseBase": 1}]},
        {"typePari": "E_SIMPLE_PLACE", "rapports": [
            {"combinaison": "4", "dividendePourUnEuro": 1.6, "miseBase": 1},
            {"combinaison": "9", "dividendePourUnEuro": 2.4, "miseBase": 1},
            {"combinaison": "2", "dividendePourUnEuro": 2.8, "miseBase": 1},
        ]},
        {"typePari": "E_TRIO", "rapports": [{"combinaison": "4-9-2", "dividendePourUnEuro": 28.7, "miseBase": 1}]},
    ]


def ecrire(nom: str, donnees) -> None:
    chemin = FIXTURES / nom
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(donnees, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  {chemin.relative_to(RACINE)}")


def main() -> None:
    print("Generation des fixtures :")
    ecrire(f"programme__{DATE_PMU}.json", programme())
    ecrire(f"programme__{DATE_PMU}__R1__C4__participants.json", participants_trot())
    ecrire(f"programme__{DATE_PMU}__R1__C1__participants.json", participants_trot())
    ecrire(f"programme__{DATE_PMU}__R2__C3__participants.json", participants_plat())
    ecrire(f"programme__{DATE_PMU}__R1__C4__rapports-definitifs.json", rapports_r1c4())
    ecrire(f"programme__{DATE_PMU}__R1__C1__rapports-definitifs.json", rapports_r1c1())


if __name__ == "__main__":
    main()
