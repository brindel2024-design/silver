"""Client HTTP de l'API publique turfinfo (celle qui alimente pmu.fr)."""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

from ..config import API_BASE, API_VERSION, CACHE_DIR, USER_AGENT

log = logging.getLogger(__name__)


class PmuApiError(RuntimeError):
    """Erreur reseau ou reponse inexploitable de l'API PMU."""


def date_pmu(date: str) -> str:
    """Convertit une date ISO (YYYY-MM-DD) au format attendu par l'API (DDMMYYYY)."""
    if len(date) == 8 and date.isdigit():
        return date
    y, m, d = date.split("-")
    return f"{d}{m}{y}"


class PmuClient:
    """Acces aux endpoints turfinfo, avec cache disque et retries.

    Le cache est indispensable : il permet de rejouer une journee hors ligne
    (backtest, tests) et evite de marteler l'API pendant l'analyse d'un
    programme complet (une journee = jusqu'a ~120 courses).
    """

    def __init__(
        self,
        base: str = API_BASE,
        version: str = API_VERSION,
        cache_dir: Optional[Path] = None,
        offline: bool = False,
        timeout: float = 15.0,
        retries: int = 3,
    ) -> None:
        self.base = base.rstrip("/")
        self.version = version
        self.cache_dir = Path(cache_dir) if cache_dir else CACHE_DIR
        self.offline = offline
        self.timeout = timeout
        self.retries = retries
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": USER_AGENT,
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "fr-FR,fr;q=0.9",
            }
        )

    # ------------------------------------------------------------------ HTTP

    def _cache_path(self, path: str) -> Path:
        safe = path.strip("/").replace("/", "__").replace("?", "_")
        return self.cache_dir / f"{safe}.json"

    def get(self, path: str, cache: bool = True, ttl: Optional[float] = None) -> Any:
        """GET sur l'API, avec cache disque.

        ttl=None : le cache ne perime jamais (donnees figees : arrivees,
        rapports definitifs). ttl=60 : donnees vivantes (cotes).
        """
        cache_file = self._cache_path(path)
        if cache and cache_file.exists():
            age = time.time() - cache_file.stat().st_mtime
            # Hors ligne, le cache fait foi quel que soit son age.
            if self.offline or ttl is None or age < ttl:
                try:
                    return json.loads(cache_file.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    cache_file.unlink(missing_ok=True)

        if self.offline:
            raise PmuApiError(f"mode hors ligne : rien en cache pour {path}")

        url = f"{self.base}/{self.version}/{path.lstrip('/')}"
        last: Optional[Exception] = None
        for attempt in range(self.retries):
            try:
                resp = self.session.get(url, timeout=self.timeout)
                if resp.status_code == 204:
                    data: Any = None
                elif resp.status_code >= 400:
                    raise PmuApiError(f"HTTP {resp.status_code} sur {url}")
                else:
                    data = resp.json()
                if cache:
                    cache_file.parent.mkdir(parents=True, exist_ok=True)
                    cache_file.write_text(
                        json.dumps(data, ensure_ascii=False), encoding="utf-8"
                    )
                return data
            except (requests.RequestException, ValueError, PmuApiError) as exc:
                last = exc
                if attempt < self.retries - 1:
                    time.sleep(2 ** attempt)
        raise PmuApiError(f"echec de la requete {url}: {last}")

    # ------------------------------------------------------------- Endpoints

    def programme(self, date: str, ttl: Optional[float] = 600) -> Dict[str, Any]:
        """Programme d'une journee : reunions, courses, horaires."""
        return self.get(f"programme/{date_pmu(date)}", ttl=ttl) or {}

    def participants(self, date: str, reunion: int, course: int, ttl: Optional[float] = 120) -> Dict[str, Any]:
        """Partants d'une course, avec musique, gains, ferrure et cotes."""
        return self.get(
            f"programme/{date_pmu(date)}/R{reunion}/C{course}/participants", ttl=ttl
        ) or {}

    def performances(self, date: str, reunion: int, course: int) -> Dict[str, Any]:
        """Performances detaillees (courses precedentes de chaque partant)."""
        return self.get(
            f"programme/{date_pmu(date)}/R{reunion}/C{course}/performances-detaillees/pretty"
        ) or {}

    def rapports_definitifs(self, date: str, reunion: int, course: int) -> List[Dict[str, Any]]:
        """Rapports officiels apres l'arrivee."""
        data = self.get(
            f"programme/{date_pmu(date)}/R{reunion}/C{course}/rapports-definitifs"
        )
        return data or []

    def rapports_probables(self, date: str, reunion: int, course: int, pari: str = "E_SIMPLE_GAGNANT") -> Any:
        """Rapports probables avant le depart (cotes en direct)."""
        return self.get(
            f"programme/{date_pmu(date)}/R{reunion}/C{course}/rapports/{pari}", ttl=60
        )

    def pronostics(self, date: str, reunion: int, course: int) -> Any:
        """Pronostics de la presse repris par le PMU (utilises en comparaison)."""
        return self.get(f"programme/{date_pmu(date)}/R{reunion}/C{course}/pronostics-detailles")

    def citations(self, date: str, reunion: int, course: int) -> Any:
        """Citations de la presse specialisee."""
        return self.get(f"programme/{date_pmu(date)}/R{reunion}/C{course}/citations")
