"""
Įrenginių žemėlapio duomenys: savas serveris (Docker host) ir Loki `host` etiketėse aptikti
kompiuteriai su žurnalų statistika ir įspėjimų suvestine.
"""
from __future__ import annotations

import datetime
import os
import re
from collections.abc import Iterable

from app.log_selectors import logs_selector
from app.services.alert_reader import AlertReader
from app.services.host_info import HostInfo
from app.services.loki_client import AsyncLokiClient

# Rodomas vietoj tikrojo serverio hostname.
SELF_DEVICE_NAME = os.getenv("SELF_DEVICE_NAME", "Šis serveris")
# Vien IP adresas vietoj vardo (pvz., Docker tinklo sietuvo 172.18.0.1, kai įraše vardo nėra) — ne įrenginys.
_IP_ONLY = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")


def alerts_for_device(hostname: str, alerts: list) -> list:
    """Įrenginio įspėjimai (pagal tikslų host vardą), ta pačia tvarka kaip `alerts`."""
    # source_host gali būti sąrašas „web-1, web-2“ (SSH slaptažodžiai spėjami keliuose įrenginiuose).
    return [a for a in alerts if hostname in {h.strip() for h in (a.source_host or "").split(",")}]


class DeviceMonitor:
    def __init__(
        self,
        loki: AsyncLokiClient,
        alert_reader: AlertReader,
        host_info: HostInfo,
    ) -> None:
        self._loki = loki
        self._alert_reader = alert_reader
        self._host_info = host_info

    async def _per_host_stats(self) -> dict[str, dict]:
        now = datetime.datetime.now(datetime.timezone.utc)
        stats: dict[str, dict] = {}

        def _ensure(host: str) -> dict:
            return stats.setdefault(host, {"logs_5m": 0, "logs_1h": 0, "last_seen": None})

        # Kiekiai gaunami momentinėmis metrikų užklausomis: joms 5000 eilučių riba netaikoma, o query_range su
        # align_queries_with_step nukirstų naujausią žingsnį ir naujas įrenginys iki 5 min atrodytų
        # neprisijungęs (Įrenginių skiltis rodo tik prisijungusius).
        for field, window in (("logs_5m", "5m"), ("logs_1h", "1h")):
            for series in await self._loki.query_instant(
                    f'sum by (host)(count_over_time({logs_selector()}[{window}]))', at=now):
                host = series.get("metric", {}).get("host")
                if host:
                    _ensure(host)[field] = _instant_value(series)

        # Paskutinio logo laikas — paskutinė netuščia minutė per 1 val (metric query, ±1 min;
        # eilučių atsisiuntimas apribotas 5000 ir tylesnių host'ų nepasiektų)
        recent = await self._loki.query_metric(
            f'sum by (host)(count_over_time({logs_selector()}[1m]))',
            start=now - datetime.timedelta(hours=1), end=now, step="1m",
        )
        for series in recent:
            host = series.get("metric", {}).get("host")
            stamps = [float(ts) for ts, _val in series.get("values", [])]
            if host and stamps:
                _ensure(host)["last_seen"] = datetime.datetime.fromtimestamp(
                    max(stamps), tz=datetime.timezone.utc).isoformat()

        # Momentinis kiekis apima ir dabartinę minutę, o 1 min intervalai baigiasi ties paskutine praėjusia
        # minute. Todėl vien šios minutės įrašai reiškia „ką tik“ (kitaip prie „Aktyvus“ būtų
        # „Per 1 val. negauta“).
        for st in stats.values():
            if st["logs_5m"] > 0 and not st["last_seen"]:
                st["last_seen"] = now.isoformat()

        return stats

    def _self_node(self) -> dict[str, dict]:
        """Savas serveris pagal hostname; tuščias, jei kompiuterio vardas nežinomas."""
        host = self._host_info.get()
        if not host:
            return {}
        h = host["hostname"]
        return {h: {"id": f"host:{h}", "name": SELF_DEVICE_NAME, "hostname": h, "os": host["os"],
                    "os_version": host["os_version"], "source": "self"}}

    @staticmethod
    def _discovered_nodes(hosts: Iterable[str]) -> dict[str, dict]:
        """Loki `host` etiketėse aptikti kompiuteriai, išskyrus įrašus vien su IP adresu."""
        return {
            h: {"id": f"host:{h}", "name": h, "hostname": h, "os": "unknown", "os_version": "", "source": "discovered"}
            for h in hosts if not _IP_ONLY.match(h)
        }

    async def build_map(self) -> dict:
        stats = await self._per_host_stats()
        nodes = {**self._discovered_nodes(stats), **self._self_node()}
        alerts = self._alert_reader.read_all()
        devices = sorted(
            (_with_activity(node, stats.get(h, {}), alerts) for h, node in nodes.items()),
            key=lambda n: (-n["logs_5m"], n["name"].lower()),
        )
        return {
            "collector": {
                "name": "Kolektorius (syslog-ng)",
                "online": await self._loki.is_ready(),
                "logs_5m": sum(n["logs_5m"] for n in devices),
            },
            "devices": devices,
            "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }


def _with_activity(node: dict, stats: dict, alerts: list) -> dict:
    """Žemėlapio mazgas su žurnalų kiekiais, paskutinio įrašo laiku ir įspėjimų skaičiumi."""
    logs_5m = int(stats.get("logs_5m", 0))
    return {
        **node,
        "logs_5m": logs_5m,
        "logs_1h": int(stats.get("logs_1h", 0)),
        "last_seen": stats.get("last_seen"),
        "online": logs_5m > 0,
        "alert_count": len(alerts_for_device(node["hostname"], alerts)),
    }


def _instant_value(series: dict) -> int:
    """Instant vector reikšmė [ts, "N"] -> int (sugadinta / be reikšmės -> 0)."""
    try:
        return int(float(series.get("value", [0, "0"])[1]))
    except (TypeError, ValueError, IndexError):
        return 0
