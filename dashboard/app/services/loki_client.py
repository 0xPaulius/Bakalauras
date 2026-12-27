"""
Asinchroninis Loki HTTP API klientas. Nepavykusi užklausa grąžina tuščią sąrašą, todėl
skydelis veikia ir tada, kai Loki nepasiekiamas.
"""
from __future__ import annotations

import datetime
import logging

import httpx

logger = logging.getLogger(__name__)

_NS = 1_000_000_000   # nanosekundžių sekundėje


def _to_ns(dt: datetime.datetime) -> int:
    return int(dt.timestamp() * _NS)


def ns_to_datetime(ts: str | int | None) -> datetime.datetime | None:
    """Loki įrašo laikas (nanosekundės) -> UTC datetime; None, jei reikšmė netinkama."""
    if ts is None:
        return None
    try:
        return datetime.datetime.fromtimestamp(int(ts) / _NS, tz=datetime.timezone.utc)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


class AsyncLokiClient:
    def __init__(self, base_url: str, client: httpx.AsyncClient):
        self.base_url = base_url.rstrip("/")
        self._client = client

    async def _result(self, path: str, params: dict, timeout: float) -> list[dict]:
        resp = await self._client.get(f"{self.base_url}{path}", params=params, timeout=timeout)
        resp.raise_for_status()
        return resp.json().get("data", {}).get("result", [])

    async def query_range(
        self,
        query: str,
        start: datetime.datetime,
        end: datetime.datetime,
        limit: int,
    ) -> list[dict]:
        """
        Žurnalo eilutės per nurodytą laiko langą, naujausios pirmos: [{timestamp, line, labels}, ...].
        """
        params = {
            "query": query,
            "start": _to_ns(start),
            "end": _to_ns(end),
            "limit": limit,
            "direction": "backward",
        }

        try:
            lines: list[dict] = []
            for stream in await self._result("/loki/api/v1/query_range", params, timeout=15.0):
                labels = stream.get("stream", {})
                for entry in stream.get("values", []):
                    if isinstance(entry, (list, tuple)) and len(entry) == 2:
                        lines.append({
                            "timestamp": entry[0],
                            "line": entry[1],
                            "labels": labels,
                        })
            # Loki rikiuoja tik kiekvieno srauto (etikečių rinkinio) eilutes atskirai.
            return sorted(lines, key=lambda row: int(row["timestamp"]), reverse=True)

        except Exception as exc:
            logger.warning("Loki query_range klaida (%s): %s", query[:60], exc)
            return []

    async def query_metric(
        self,
        query: str,
        start: datetime.datetime,
        end: datetime.datetime,
        step: str,
    ) -> list[dict]:
        """LogQL metrikų užklausa (count_over_time ir pan.): [{metric: {}, values: [[ts, val], ...]}]."""
        params = {
            "query": query,
            "start": _to_ns(start),
            "end": _to_ns(end),
            "step": step,
        }

        try:
            return await self._result("/loki/api/v1/query_range", params, timeout=20.0)

        except Exception as exc:
            logger.warning("Loki query_metric klaida (%s): %s", query[:60], exc)
            return []

    async def query_instant(
        self,
        query: str,
        at: datetime.datetime | None = None,
    ) -> list[dict]:
        """
        Momentinė LogQL metrikų užklausa (be query_range žingsnio lygiavimo):
        [{metric: {}, value: [ts, val]}].
        """
        if at is None:
            at = datetime.datetime.now(datetime.timezone.utc)
        params = {"query": query, "time": _to_ns(at)}

        try:
            return await self._result("/loki/api/v1/query", params, timeout=20.0)

        except Exception as exc:
            logger.warning("Loki query_instant klaida (%s): %s", query[:60], exc)
            return []

    async def is_ready(self) -> bool:
        try:
            resp = await self._client.get(
                f"{self.base_url}/ready",
                timeout=5.0,
            )
            return resp.status_code == 200
        except Exception:
            return False
