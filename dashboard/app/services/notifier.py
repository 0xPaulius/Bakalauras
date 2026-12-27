"""
Pranešimų siuntiklis: siunčia naujus anomalijų įspėjimus į webhook (Slack, Telegram ir kt.).

Foninis ciklas (main.py) perduoda naujausius įspėjimus. Siunčiami tik dar nesiųsti, ne žemesnio nei
nustatyto lygio. Peržiūrėtų įspėjimų ID saugomi faile, todėl iš naujo paleistas skydelis išsiunčia ir
tuos, kuriuos detektorius sukūrė skydeliui neveikiant (pats detektorius pranešimų nesiunčia).

Kanalui neatsakant (ryšio klaida, HTTP 5xx, 408 ar 429) siuntimas kartojamas kitą ciklą.
Pranešimas, kurį kanalas atmetė kitu HTTP 4xx kodu, nekartojamas, kad neblokuotų naujesnių įspėjimų.
"""
from __future__ import annotations

import html
import json
import logging
import os
from collections.abc import Iterable
from urllib.parse import urlparse

import httpx

from app.models.schemas import SEVERITY_RANK
from app.services.json_file import write_json

logger = logging.getLogger(__name__)

NOTIFY_CONFIG_PATH = os.getenv("NOTIFY_CONFIG_PATH", "/state/notify.json")
NOTIFY_STATE_PATH = os.getenv("NOTIFY_STATE_PATH", "/state/notify_seen.json")

RECENT_ALERTS = 200     # kiek naujausių įspėjimų ciklas peržiūri kas kartą
MAX_SEEN_IDS = 2000     # kiek ID atsimenama (detektoriaus istorijoje — iki 1000 įspėjimų)

VALID_SEVERITIES = set(SEVERITY_RANK)

_DEFAULTS = {"enabled": False, "webhook_url": "", "min_severity": "medium"}


def is_valid_webhook(url: str) -> bool:
    """Leidžiame tik http/https — paprasta apsauga (admin-only API)."""
    try:
        p = urlparse(url)
        return p.scheme in {"http", "https"} and bool(p.netloc)
    except ValueError:
        return False


def _read_seen() -> tuple[str, ...] | None:
    """Išsaugoti peržiūrėtų įspėjimų ID (seniausi pirmi); None, jei failo nėra arba jis sugadintas."""
    try:
        with open(NOTIFY_STATE_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        return None
    except (ValueError, OSError) as exc:
        logger.warning("Pranešimų būsenos skaitymo klaida (%s): esami įspėjimai bus laikomi matytais",
                       type(exc).__name__)
        return None
    if not isinstance(data, list) or not all(isinstance(item, str) for item in data):
        logger.warning("Pranešimų būsenos failo turinys netinkamas: esami įspėjimai bus laikomi matytais")
        return None
    return tuple(data[-MAX_SEEN_IDS:])


def _with_ids(seen: tuple[str, ...], alert_ids: Iterable[str]) -> tuple[str, ...]:
    """Nauja ID seka su pridėtais dar nematytais ID; saugomi tik MAX_SEEN_IDS naujausių."""
    known = set(seen)
    added = tuple(dict.fromkeys(i for i in alert_ids if i not in known))
    return (seen + added)[-MAX_SEEN_IDS:] if added else seen


def failure_reason(exc: Exception) -> str:
    """Klaidos priežastis be kanalo adreso (httpx klaidos tekste yra visas URL)."""
    if isinstance(exc, httpx.HTTPStatusError):
        return f"HTTP {exc.response.status_code}"
    return type(exc).__name__


def _is_rejected(exc: Exception) -> bool:
    """Ar kanalas pranešimą atmetė galutinai (HTTP 4xx, išskyrus 408 ir 429): kartoti neverta."""
    return (isinstance(exc, httpx.HTTPStatusError)
            and 400 <= exc.response.status_code < 500
            and exc.response.status_code not in {408, 429})


class Notifier:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client
        saved = _read_seen()
        self._first_start = saved is None
        self._seen: tuple[str, ...] = saved or ()
        self._outage = False    # ar kanalas neatsakė paskutinį kartą (žurnalui, žr. _report)

    def load_settings(self) -> dict:
        if os.path.exists(NOTIFY_CONFIG_PATH):
            try:
                with open(NOTIFY_CONFIG_PATH, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                return {
                    "enabled": bool(data.get("enabled", False)),
                    "webhook_url": str(data.get("webhook_url", "")),
                    "min_severity": (data["min_severity"]
                                     if data.get("min_severity") in VALID_SEVERITIES else "medium"),
                }
            except (ValueError, OSError) as exc:
                logger.warning("Pranešimų nustatymų skaitymo klaida: %s", exc)
        return dict(_DEFAULTS)

    def save_settings(self, settings: dict) -> None:
        write_json(NOTIFY_CONFIG_PATH, settings)

    async def send_text(self, text: str, webhook_url: str) -> None:
        """Siunčia vieną žinutę į webhook. Kelia klaidą, jei nepavyksta."""
        if not is_valid_webhook(webhook_url):
            raise ValueError("Netinkamas pranešimų adresas (naudokite HTTP arba HTTPS)")
        resp = await self._client.post(webhook_url, json={"text": text}, timeout=10.0)
        resp.raise_for_status()

    def prime(self, alert_ids: Iterable[str], *, force: bool = False) -> None:
        """
        Pažymi įspėjimus kaip „matytus“ (jie nebebus siunčiami) ir išsaugo būseną.
        `force`: failas rašomas ir be naujų ID, kad kitas paleidimas nebūtų laikomas pirmu.
        """
        seen = _with_ids(self._seen, alert_ids)
        if seen is self._seen and not force:
            return
        self._seen = seen
        try:
            write_json(NOTIFY_STATE_PATH, list(seen))
        except OSError as exc:
            logger.error("Pranešimų būsenos rašymo klaida: %s", type(exc).__name__)

    def resume(self, current_ids: Iterable[str]) -> None:
        """
        Kviečiama paleidžiant skydelį. Pirmą kartą (išsaugotos būsenos nėra) esami įspėjimai
        pažymimi matytais, kad nebūtų išsiųsta sena istorija. Kitais kartais nieko nežymima:
        skydeliui neveikiant sukurti įspėjimai lieka nematyti ir bus išsiųsti.
        """
        if self._first_start:
            self._first_start = False
            self.prime(current_ids, force=True)

    async def process_new(self, alerts_oldest_first: list) -> int:
        """Siunčia dar nesiųstus įspėjimus pagal nustatymus. Grąžina išsiųstų kiekį."""
        settings = self.load_settings()
        url = settings["webhook_url"]
        if not settings["enabled"] or not is_valid_webhook(url):
            # Pažymime visus esamus kaip matytus, kad įjungus nebūtų išsiųsta sena istorija.
            self.prime(a.id for a in alerts_oldest_first)
            return 0

        min_rank = SEVERITY_RANK[settings["min_severity"]]
        known = set(self._seen)
        handled: list[str] = []
        sent = 0
        try:
            for a in alerts_oldest_first:
                if a.id in known:
                    continue
                if SEVERITY_RANK.get(a.severity, 1) >= min_rank:
                    if self.load_settings() != settings:
                        break  # nustatymai pakeisti siunčiant: likę įspėjimai – kitą ciklą
                    outcome = await self._deliver(a, url)
                    if outcome == "failed":
                        break  # neišsiųstas įspėjimas nepažymimas: bandysime vėl kitą ciklą
                    if outcome == "sent":
                        sent += 1
                # Žemesnio lygio ar kanalo atmestas įspėjimas nesiunčiamas, bet irgi pažymimas matytu.
                known.add(a.id)
                handled.append(a.id)
        finally:
            # Ir nutraukus siuntimą (skydelis stabdomas) jau išsiųsti įspėjimai lieka pažymėti.
            self.prime(handled)
        return sent

    async def _deliver(self, alert, webhook_url: str) -> str:
        """Siunčia vieną įspėjimą: „sent“, „rejected“ (kanalas atmetė, nekartosime) arba „failed“ (kartosime)."""
        try:
            await self.send_text(self._format(alert), webhook_url)
        except Exception as exc:  # vienos užklausos klaida ciklo nestabdo
            if _is_rejected(exc):
                logger.warning("Kanalas pranešimą atmetė (%s): įspėjimas %s praleistas", failure_reason(exc), alert.id)
                return "rejected"
            self._report(failed=True, reason=failure_reason(exc))
            return "failed"
        self._report(failed=False)
        return "sent"

    def _report(self, *, failed: bool, reason: str = "") -> None:
        """Kanalo gedimas ir atsistatymas registruojami po vieną kartą, o ne kiekvieną ciklą."""
        if failed and not self._outage:
            logger.warning("Pranešimų kanalas neatsako (%s): siuntimas bus kartojamas", reason)
        elif not failed and self._outage:
            logger.info("Pranešimų kanalas vėl veikia")
        self._outage = failed

    @staticmethod
    def _format(alert) -> str:
        src = alert.source_ip or alert.source_host or "—"
        # Įrenginio vardą parenka siuntėjas: nepakeistas „<!channel>“ būtų „Slack“ komanda.
        return html.escape(f"[{alert.severity.upper()}] {alert.title} — {src}", quote=False)
