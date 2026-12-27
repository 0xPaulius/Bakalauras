"""
Paslaugų būklės tikrinimas: Loki ir Alloy — tiesiogiai, syslog-ng ir galinių įrenginių — pagal
naujausius jų žurnalus, detektoriaus — pagal gyvybės signalo failą.
"""
from __future__ import annotations

import asyncio
import datetime
import os
import time

import httpx

from app.log_selectors import logs_selector
from app.models.schemas import HealthStatus, ServiceHealth
from app.services.loki_client import AsyncLokiClient

ANOMALY_DB_PATH = os.getenv("ANOMALY_DB_PATH", "/data/anomaly_history.json")
# Detektorius liečia šį failą kiekvieno ciklo pradžioje (bendras anomaly-data volume).
DETECTOR_HEARTBEAT_PATH = os.path.join(os.path.dirname(ANOMALY_DB_PATH), "detector.alive")
_HEARTBEAT_MAX_AGE = 120.0  # sekundės — kaip detektoriaus Docker healthcheck
ALLOY_READY_URL = os.getenv("ALLOY_READY_URL", "http://alloy:12345/-/ready")
_CACHE_TTL = 30.0  # sekundės
# Galinių įrenginių agentų telemetrija (Windows / Linux Alloy per priėmimo mazgą).
_ENDPOINT_SELECTOR = '{job=~"windows|linux_endpoint"}'


def _ago(seconds: float) -> str:
    """Praėjęs laikas trumpai: „40 min“, „3 val.“, „2 d.“."""
    minutes = int(seconds // 60)
    if minutes < 60:
        return f"{minutes} min"
    if minutes < 24 * 60:
        return f"{minutes // 60} val."
    return f"{minutes // (24 * 60)} d."


class HealthChecker:
    """
    Tikrina paslaugų būklę ir rezultatą 30 s laiko atmintyje. Tuo pat metu gautos užklausos laukia
    to paties tikrinimo, todėl Loki neapkraunamas kelis kartus.
    """

    def __init__(self, loki: AsyncLokiClient, client: httpx.AsyncClient, *, demo_mode: bool = False):
        self.demo_mode = demo_mode
        self._loki = loki
        self._client = client
        self._cached: HealthStatus | None = None
        self._cached_at: float = 0.0
        self._in_flight: asyncio.Task[HealthStatus] | None = None

    async def get_status(self) -> HealthStatus:
        now = time.monotonic()
        if self._cached and (now - self._cached_at) < _CACHE_TTL:
            return self._cached

        if self._in_flight is None or self._in_flight.done():
            self._in_flight = asyncio.create_task(self._refresh())
        # shield: vienam laukiančiajam atsijungus tikrinimas nenutrūksta kitiems.
        return await asyncio.shield(self._in_flight)

    async def _refresh(self) -> HealthStatus:
        self._cached = await self._fetch()
        self._cached_at = time.monotonic()
        return self._cached

    async def _fetch(self) -> HealthStatus:
        services: list[ServiceHealth] = []

        loki_ready = await self._loki.is_ready()
        services.append(ServiceHealth(
            name="loki",
            label="Žurnalų saugykla (Loki)",
            status="ok" if loki_ready else "critical",
            message="Veikia normaliai" if loki_ready else "Nepasiekiama",
        ))

        if loki_ready:
            syslog_status, syslog_msg = await self._check_data_freshness()
        else:
            syslog_status = "unknown"
            syslog_msg = "Negalima patikrinti (Loki nepasiekiamas)"
        services.append(ServiceHealth(
            name="syslog-ng",
            label="Žurnalų rinkimas (syslog-ng)",
            status=syslog_status,
            message=syslog_msg,
        ))

        alloy_status, alloy_msg = await self._check_alloy_ready()
        services.append(ServiceHealth(
            name="alloy",
            label="Žurnalų persiuntimas (Alloy)",
            status=alloy_status,
            message=alloy_msg,
        ))

        if loki_ready:
            ep_status, ep_msg = await self._check_endpoint_telemetry()
            if ep_status is not None:
                services.append(ServiceHealth(
                    name="endpoints",
                    label="Galinių įrenginių telemetrija",
                    status=ep_status,
                    message=ep_msg,
                ))

        detector_status, detector_msg = self._check_detector_health()
        services.append(ServiceHealth(
            name="anomaly-detector",
            label="Anomalijų aptikimas",
            status=detector_status,
            message=detector_msg,
        ))

        statuses = [s.status for s in services]
        if "critical" in statuses:
            overall = "critical"
        elif "warning" in statuses:
            overall = "warning"
        else:
            overall = "ok"

        return HealthStatus(
            demo_mode=self.demo_mode,
            overall=overall,
            services=services,
            checked_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        )

    async def _check_data_freshness(self) -> tuple[str, str]:
        """Ar per paskutines 5 min Loki gavo žurnalų: netiesiogiai parodo, ar veikia syslog-ng ir Alloy."""
        now = datetime.datetime.now(datetime.timezone.utc)
        start = now - datetime.timedelta(minutes=5)

        lines = await self._loki.query_range(logs_selector(), start=start, end=now, limit=1)
        if lines:
            return "ok", "Žurnalai gaunami reguliariai"

        start_1h = now - datetime.timedelta(hours=1)
        lines_1h = await self._loki.query_range(logs_selector(), start=start_1h, end=now, limit=1)
        if lines_1h:
            return "warning", "Žurnalų negauta per paskutines 5 min"
        return "warning", "Nėra žurnalų per paskutinę valandą"

    async def _check_endpoint_telemetry(self) -> tuple[str | None, str]:
        """
        Windows / Linux agentų telemetrijos šviežumas. Grąžina (None, "") tik jei per 7 d.
        jos nebuvo (nerodome paslaugos naudotojams be galinių įrenginių); visam parkui
        nutilus lieka įspėjimas, o ne dingstanti eilutė.
        """
        now = datetime.datetime.now(datetime.timezone.utc)
        recent = await self._loki.query_range(
            _ENDPOINT_SELECTOR, start=now - datetime.timedelta(minutes=5), end=now, limit=1)
        if recent:
            return "ok", "Galiniai įrenginiai siunčia telemetriją"
        # backward + limit=1: naujausia eilutė per 7 d.
        newest = await self._loki.query_range(
            _ENDPOINT_SELECTOR, start=now - datetime.timedelta(days=7), end=now, limit=1)
        if not newest:
            return None, ""
        age = now.timestamp() - int(newest[0]["timestamp"]) / 1e9
        return "warning", f"Telemetrijos negaunama — paskutinė gauta prieš {_ago(age)}"

    async def _check_alloy_ready(self) -> tuple[str, str]:
        try:
            resp = await self._client.get(ALLOY_READY_URL, timeout=5)
            if resp.status_code == 200:
                return "ok", "Veikia normaliai"
            return "warning", f"Netikėtas atsakymas ({resp.status_code})"
        except Exception:  # tinklo klaida = nepasiekiamas
            return "critical", "Nepasiekiamas"

    def _check_detector_health(self) -> tuple[str, str]:
        try:
            age = time.time() - os.path.getmtime(DETECTOR_HEARTBEAT_PATH)
        except OSError:
            return "critical", "Neveikia — gyvybės signalo nėra (paleiskite su --profile anomaly)"
        if age > _HEARTBEAT_MAX_AGE:
            return "critical", f"Neatsako — paskutinis gyvybės signalas prieš {int(age // 60)} min"
        return "ok", "Veikia normaliai"
