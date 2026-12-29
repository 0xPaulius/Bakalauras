"""
Įrenginių žemėlapio duomenys: registruoti įrenginiai, savas serveris (Docker host) ir Loki `host`
etiketėse aptikti kompiuteriai su žurnalų statistika ir įspėjimų suvestine.
"""
from __future__ import annotations

import datetime
import os
import re
from collections.abc import Iterable

from app.log_selectors import logs_selector
from app.services.alert_reader import AlertReader
from app.services.device_registry import DEFAULT_OS_VERSION, DeviceRegistry
from app.services.host_info import HostInfo
from app.services.loki_client import AsyncLokiClient

# Rodomas vietoj tikrojo serverio hostname.
SELF_DEVICE_NAME = os.getenv("SELF_DEVICE_NAME", "Šis serveris")
# Vien IP adresas vietoj vardo (pvz., Docker tinklo sietuvo 172.18.0.1, kai įraše vardo nėra) — ne įrenginys.
_IP_ONLY = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")


def _matches(alert, ip: str, hostname: str) -> bool:
    # source_host gali būti sąrašas „web-1, web-2“ (SSH slaptažodžiai spėjami keliuose įrenginiuose).
    hosts = {h.strip() for h in (alert.source_host or "").split(",")}
    return bool((ip and alert.source_ip == ip) or (hostname and hostname in hosts))


def alerts_for_device(ip: str, hostname: str, alerts: list) -> list:
    """Įrenginio įspėjimai (pagal IP arba tikslų host vardą), ta pačia tvarka kaip `alerts`."""
    return [a for a in alerts if _matches(a, ip, hostname)]


class DeviceMonitor:
    def __init__(
        self,
        loki: AsyncLokiClient,
        registry: DeviceRegistry,
        alert_reader: AlertReader,
        host_info: HostInfo,
    ) -> None:
        self._loki = loki
        self._registry = registry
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

    def _known_nodes(self) -> dict[str, dict]:
        """Registruoti įrenginiai ir savas serveris pagal hostname."""
        nodes = {
            d["hostname"]: {
                "id": d["id"],
                "name": d["name"],
                "hostname": d["hostname"],
                "ip": d.get("ip", ""),
                "os": d.get("os", "unknown"),
                "os_version": d.get("os_version") or DEFAULT_OS_VERSION.get(d.get("os", ""), ""),
                "source": "registered",
            }
            for d in self._registry.list_all()
        }
        host = self._host_info.get()
        if host and host.get("hostname"):
            h = host["hostname"]
            nodes[h] = {
                **nodes.get(h, {"id": f"host:{h}", "name": SELF_DEVICE_NAME, "hostname": h, "ip": ""}),
                "os": host.get("os", "linux"),
                "os_version": host.get("os_version", ""),
                "source": "self",
            }
        return nodes

    def _discovered_nodes(self, hosts: Iterable[str], known: dict[str, dict]) -> dict[str, dict]:
        """Loki `host` etiketėse aptikti kompiuteriai: ne žinomi, ne ištrinti ir ne vien IP adresas."""
        suppressed = self._registry.suppressed_hostnames()
        return {
            h: {
                "id": f"host:{h}", "name": h, "hostname": h,
                "ip": "", "os": "unknown", "os_version": "", "source": "discovered",
            }
            for h in hosts
            if h not in known and h not in suppressed and not _IP_ONLY.match(h)
        }

    async def build_map(self) -> dict:
        stats = await self._per_host_stats()
        known = self._known_nodes()
        nodes = {**known, **self._discovered_nodes(stats, known)}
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
        "alert_count": len(alerts_for_device(node["ip"], node["hostname"], alerts)),
    }


def _instant_value(series: dict) -> int:
    """Instant vector reikšmė [ts, "N"] -> int (sugadinta / be reikšmės -> 0)."""
    try:
        return int(float(series.get("value", [0, "0"])[1]))
    except (TypeError, ValueError, IndexError):
        return 0
