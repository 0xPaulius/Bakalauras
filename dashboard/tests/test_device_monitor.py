"""
Įrenginių žemėlapis: kurie įrenginiai rodomi ir kaip skaičiuojami jų įrašai (logs_5m ir logs_1h imami
momentinėmis užklausomis, priežastis — device_monitor.py).
"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

from app.services.device_monitor import DeviceMonitor
from app.services.host_info import HostInfo


class FakeLoki:
    def __init__(self) -> None:
        self.instant: list[str] = []

    async def query_instant(self, query, at=None):
        self.instant.append(query)
        count = "3" if "[5m]" in query else "40"
        return [{"metric": {"host": "new-pc"}, "value": [0, count]}]

    async def query_metric(self, query, start=None, end=None, step="60"):
        assert "[1m]" in query, "5 min ir 1 val. kiekiai turi būti instant užklausos"
        return [{"metric": {"host": "new-pc"}, "values": [[1793650000, "3"]]}]


def test_per_host_counts_come_from_instant_queries():
    loki = FakeLoki()
    monitor = DeviceMonitor(loki, alert_reader=None, host_info=None)
    stats = asyncio.run(monitor._per_host_stats())
    assert stats["new-pc"]["logs_5m"] == 3 and stats["new-pc"]["logs_1h"] == 40
    assert len(loki.instant) == 2
    assert stats["new-pc"]["last_seen"].startswith("2026-")


class _QuietMinuteLoki(FakeLoki):
    async def query_metric(self, query, start=None, end=None, step="60"):
        return []   # logai tik dabartinėje (dar nesibaigusioje) minutėje: pilnų 1 min intervalų nėra


def test_online_host_without_a_complete_minute_still_has_last_seen():
    stats = asyncio.run(DeviceMonitor(_QuietMinuteLoki(), alert_reader=None, host_info=None)._per_host_stats())
    assert stats["new-pc"]["logs_5m"] == 3 and stats["new-pc"]["last_seen"]


class _OfficeLoki(_QuietMinuteLoki):
    async def query_instant(self, query, at=None):
        return [{"metric": {"host": host}, "value": [0, count]}
                for host, count in (("kolektorius", "5"), ("biuro-pc", "3"), ("172.18.0.1", "9"))]

    async def is_ready(self):
        return True


def test_map_shows_this_server_and_hosts_found_in_logs(tmp_path):
    """Vien IP adresas – ne įrenginys: įraše nebuvo siuntėjo vardo."""
    (tmp_path / "hostname").write_text("kolektorius\n")
    alerts = SimpleNamespace(read_all=lambda: [SimpleNamespace(source_host="biuro-pc, kitas-pc")])
    result = asyncio.run(DeviceMonitor(_OfficeLoki(), alerts, HostInfo(str(tmp_path))).build_map())
    assert [(d["name"], d["hostname"], d["source"], d["online"], d["alert_count"]) for d in result["devices"]] == [
        ("Šis serveris", "kolektorius", "self", True, 0), ("biuro-pc", "biuro-pc", "discovered", True, 1)]
    assert result["collector"]["online"] and result["collector"]["logs_5m"] == 8
