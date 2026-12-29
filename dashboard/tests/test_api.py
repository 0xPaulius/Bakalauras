"""
API ir paslaugų testai: įrenginių registracija, sesijos tikrinimas, teisės,
bandymų ribojimas, detektoriaus būklė, srauto kiekiai ir įspėjimų priskyrimas.
"""
from __future__ import annotations

import asyncio
import datetime
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from app.services.user_store import UserStore

DASHBOARD_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture
def env(tmp_path, monkeypatch):
    """Izoliuota būsena: naudotojai, įrenginiai, pranešimai ir įspėjimai laikinajame kataloge."""
    monkeypatch.setenv("USERS_DB_PATH", str(tmp_path / "users.json"))
    monkeypatch.setenv("DASHBOARD_SECRET_KEY", "test-secret-key")
    monkeypatch.setenv("DASHBOARD_ADMIN_PASSWORD", "admin-pw")
    import app.main as main
    import app.routers.auth as auth
    from app.services import alert_reader, device_registry, health_checker, notifier
    monkeypatch.setattr(main, "SYNTHETIC_TRAFFIC", False)
    monkeypatch.setattr(device_registry, "DEVICES_DB_PATH", str(tmp_path / "devices.json"))
    monkeypatch.setattr(device_registry, "SUPPRESSED_DB_PATH", str(tmp_path / "deleted.json"))
    monkeypatch.setattr(notifier, "NOTIFY_CONFIG_PATH", str(tmp_path / "notify.json"))
    monkeypatch.setattr(notifier, "NOTIFY_STATE_PATH", str(tmp_path / "notify_seen.json"))
    monkeypatch.setattr(alert_reader, "ANOMALY_DB_PATH", str(tmp_path / "anomaly_history.json"))
    monkeypatch.setattr(health_checker, "DETECTOR_HEARTBEAT_PATH", str(tmp_path / "detector.alive"))
    monkeypatch.setattr(auth, "_store", None)
    auth._failures.clear()
    return SimpleNamespace(tmp=tmp_path, app=main.app, auth=auth)


@pytest.fixture
def client(env):
    with TestClient(env.app) as c:
        yield c


def _login(client, user="admin", password="admin-pw") -> dict:
    token = client.post("/api/auth/login", json={"username": user, "password": password}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize("traffic, demo, expected", [
    (True, "true", 1),
    (True, "false", 0),
    (False, "true", 0),
])
def test_demo_on_start_requires_synthetic_traffic(env, monkeypatch, traffic, demo, expected):
    from app import main

    calls = []
    monkeypatch.setattr(main, "SYNTHETIC_TRAFFIC", traffic)
    monkeypatch.setenv("DEMO_ON_START", demo)
    monkeypatch.setenv("DASHBOARD_SECRET_KEY", "")
    monkeypatch.setenv("SECRET_KEY_PATH", str(env.tmp / "secret.key"))
    monkeypatch.setattr(main.SyslogEmitter, "simulate_attack",
                        lambda self, scenario, web, router: calls.append(scenario))
    with TestClient(env.app):
        assert (env.tmp / "secret.key").is_file()   # raktas sukuriamas iki pirmųjų užklausų
        assert calls == ["full"] * expected
        assert env.app.state.health_checker.demo_mode is bool(expected)


def _full_disk(path, payload, **kwargs):
    raise OSError("No space left on device")


def test_add_device(client, monkeypatch):
    headers = _login(client)
    body = {"name": "Laptop", "ip": "192.168.1.70", "os": "macos", "synthetic": False}
    resp = client.post("/api/devices", headers=headers, json=body)
    assert resp.status_code == 201
    assert resp.json()["hostname"] == "laptop" and resp.json()["synthetic"] is False
    named = client.post("/api/devices", headers=headers, json=body | {"name": "Šarūno nešiojamasis (2)"})
    assert named.json()["hostname"] == "saruno-nesiojamasis-2"   # raidės be ženklų, ne „ar-no-ne-iojamasis“

    # Neįrašytas pakeitimas atmetamas, o sąrašas lieka toks, koks buvo.
    before = client.get("/api/devices", headers=headers).json()
    monkeypatch.setattr("app.services.device_registry.write_json", _full_disk)
    refused = [client.post("/api/devices", headers=headers, json=body),
               client.delete(f"/api/devices/{resp.json()['id']}", headers=headers)]
    assert [(r.status_code, r.json()["detail"]) for r in refused] == [(500, "Nepavyko išsaugoti pakeitimo")] * 2
    assert client.get("/api/devices", headers=headers).json() == before


def test_linux_demo_device_generates_linux_logs(client, env, monkeypatch):
    headers = _login(client)
    resp = client.post("/api/devices", headers=headers,
                       json={"name": "Linux PC", "ip": "192.168.1.70", "os": "linux"})
    assert resp.status_code == 201
    device = resp.json()
    assert device["synthetic"] and device["os_version"] == "Ubuntu 24.04 LTS"
    assert device in client.get("/api/devices", headers=headers).json()["devices"]

    emitter = env.app.state.syslog_emitter
    lines = []
    monkeypatch.setattr(emitter, "_send_line", lines.append)
    emitter.emit_normal_for_device(device)
    assert " linux-pc " in lines[0]
    assert lines[0].split(" linux-pc ")[1].split(":")[0] in {
        "NetworkManager", "systemd-logind", "systemd", "cupsd",
    }


def test_linux_endpoint_without_version_does_not_assume_ubuntu(client):
    resp = client.post("/api/devices", headers=_login(client),
                       json={"name": "Desktop", "ip": "192.168.1.71", "os": "linux", "synthetic": False})
    assert resp.status_code == 201
    assert resp.json()["os_version"] == ""


def test_deleted_default_device_is_not_seeded_again(env):
    from app.services.device_registry import DeviceRegistry
    DeviceRegistry().delete("default-macbook")
    assert "macbook" not in {d["hostname"] for d in DeviceRegistry().list_all()}


def test_token_of_deleted_user_rejected(client, env):
    users = UserStore(env.tmp / "users.json")          # kaip manage_users CLI
    users.set_user("bob", "pw-bob", "admin")
    headers = _login(client, "bob", "pw-bob")
    assert client.get("/api/alerts/recent", headers=headers).status_code == 200
    users.delete_user("bob")
    assert client.get("/api/alerts/recent", headers=headers).status_code == 401


def test_token_of_demoted_user_rejected(client, env):
    users = UserStore(env.tmp / "users.json")
    users.set_user("eve", "pw-eve", "admin")
    headers = _login(client, "eve", "pw-eve")
    users.set_user("eve", "pw-eve", "viewer")
    assert client.post("/api/devices/demo/scenario", headers=headers,
                       json={"attack": "ssh_bruteforce"}).status_code == 401


def test_webhook_settings_admin_only(client, env, monkeypatch):
    UserStore(env.tmp / "users.json").set_user("vic", "pw-vic", "viewer")
    url, headers = "/api/notifications/settings", _login(client)
    assert client.get(url, headers=_login(client, "vic", "pw-vic")).status_code == 403
    settings = {"enabled": True, "webhook_url": "https://example.test/alerts", "min_severity": "high"}
    assert client.put(url, headers=headers, json=settings).status_code == 200
    assert client.get(url, headers=headers).json() == settings

    monkeypatch.setattr("app.services.notifier.write_json", _full_disk)
    assert client.put(url, headers=headers, json={**settings, "enabled": False}).status_code == 500
    assert client.get(url, headers=headers).json() == settings

    class WrongAddress:
        async def post(self, address, **_):
            return httpx.Response(404, request=httpx.Request("POST", address))

    monkeypatch.setattr(env.app.state.notifier, "_client", WrongAddress())
    test = client.post("/api/notifications/test", headers=headers, json=settings)
    assert test.status_code == 502 and "(HTTP 404)" in test.json()["detail"]
    assert "example.test" not in test.text


def test_login_throttled_per_ip_across_usernames(client, env, monkeypatch):
    from app.main import MAX_BODY_BYTES
    monkeypatch.setattr(env.auth, "_MAX_FAILURES", 3)

    def login(username, password="x"):
        return client.post("/api/auth/login", json={"username": username, "password": password}).status_code

    assert login("u" * MAX_BODY_BYTES) == 413   # per didelė užklausa atmetama jos neskaičius
    assert [login("u0"), login("u1")] == [401, 401]
    env.auth.get_user_store().set_user("own-account", "own-password")
    assert login("own-account", "own-password") == 200   # savas prisijungimas ribos nenunulina
    assert [login("u2"), login("u3")] == [401, 429]


def test_detector_health_follows_heartbeat(env):
    from app.services.health_checker import HealthChecker
    checker = HealthChecker(loki=None, client=None)
    heartbeat = env.tmp / "detector.alive"
    assert checker._check_detector_health()[0] == "critical"     # detektorius nepaleistas
    heartbeat.touch()
    assert checker._check_detector_health()[0] == "ok"
    old = time.time() - 600
    os.utime(heartbeat, (old, old))
    assert checker._check_detector_health()[0] == "critical"     # nustojo veikti


class _EndpointLoki:
    """Netikras Loki: naujausia kompiuterio telemetrijos eilutė buvo prieš `age`."""

    def __init__(self, age: datetime.timedelta):
        self.newest = datetime.datetime.now(datetime.timezone.utc) - age
        self.queries: list[tuple[str, int]] = []

    async def query_range(self, query, start=None, end=None, limit=5000):
        self.queries.append((query, limit))
        if not start <= self.newest <= end:
            return []
        return [{"timestamp": str(int(self.newest.timestamp() * 1e9)), "line": "{}", "labels": {}}]


@pytest.mark.parametrize("age, status, message", [
    (datetime.timedelta(minutes=2), "ok", "Kompiuteriai siunčia telemetriją"),
    (datetime.timedelta(minutes=40), "warning", "Telemetrijos negaunama — paskutinė gauta prieš 40 min"),
    (datetime.timedelta(hours=3), "warning", "Telemetrijos negaunama — paskutinė gauta prieš 3 val."),
    (datetime.timedelta(days=2, hours=5), "warning", "Telemetrijos negaunama — paskutinė gauta prieš 2 d."),
    (datetime.timedelta(days=8), None, ""),                     # per 7 d. nieko — eilutės nerodome
], ids=["ok", "warning-min", "warning-h", "warning-d", "hidden"])
def test_endpoint_telemetry_states(age, status, message):
    from app.services.health_checker import HealthChecker
    loki = _EndpointLoki(age)
    assert asyncio.run(HealthChecker(loki, client=None)._check_endpoint_telemetry()) == (status, message)
    assert loki.queries and all(q == ('{job=~"windows|linux_endpoint"}', 1) for q in loki.queries)


def test_traffic_current_counts_from_metric_query():
    from app.routers.traffic import get_traffic_current

    class FakeLoki:
        async def query_instant(self, query, at=None):
            assert "count_over_time" in query
            return [{"metric": {"job": "syslog", "severity": "info"}, "value": [0, "9000"]},
                    {"metric": {"job": "syslog", "severity": "err"}, "value": [0, "1000"]},
                    {"metric": {"job": "windows"}, "value": [0, "500"]}]

    current = asyncio.run(get_traffic_current(FakeLoki()))
    assert current.total == 10500 and current.logs_per_minute == 2100.0
    assert current.by_severity == {"info": 9000, "err": 1000, "unknown": 500}
    assert current.by_job == {"syslog": 10000, "windows": 500}


def test_health_check_survives_a_leaving_client(monkeypatch):
    """Būklės tikrinimas bendras: vienam laukiančiam klientui atsijungus kitas vis tiek gauna atsakymą."""
    from app.services.health_checker import HealthChecker

    async def scenario():
        checker = HealthChecker(loki=None, client=None)

        async def slow_check():
            await asyncio.sleep(0.05)
            return "būklė"

        monkeypatch.setattr(checker, "_fetch", slow_check)
        leaving, waiting = asyncio.create_task(checker.get_status()), asyncio.create_task(checker.get_status())
        await asyncio.sleep(0.01)
        leaving.cancel()
        return await waiting

    assert asyncio.run(scenario()) == "būklė"


def test_valid_host_rejects_logql_breakers():
    from app.log_selectors import valid_host
    assert valid_host("web-server-01") and valid_host("PC.local")
    for bad in ("", None, 'a"b', "a}b", "a b", "web\n", "x" * 256):
        assert not valid_host(bad), repr(bad)


def test_alerts_match_device_by_ip_or_exact_hostname():
    from app.services.device_monitor import alerts_for_device
    a1 = SimpleNamespace(source_ip="10.0.0.5", source_host="", severity="high")
    a2 = SimpleNamespace(source_ip="", source_host="web-1, pc-2", severity="low")
    a3 = SimpleNamespace(source_ip="", source_host="pc-22", severity="low")
    assert alerts_for_device("10.0.0.5", "pc-2", [a1, a2, a3]) == [a1, a2]
    assert alerts_for_device("", "pc-2", [a1, a2, a3]) == [a2]
    assert alerts_for_device("", "pc-22", [a1, a2, a3]) == [a3]


def test_log_rows_of_all_streams_are_newest_first():
    from app.services.loki_client import AsyncLokiClient, ns_to_datetime

    def answer(request):
        return httpx.Response(200, json={"data": {"result": [
            {"stream": {"host": "a"}, "values": [["1793260803000000000", "3"], ["1793260801000000000", "1"]]},
            {"stream": {"host": "b"}, "values": [["1793260804000000000", "4"], ["1793260802000000000", "2"]]},
        ]}})

    async def rows():
        async with httpx.AsyncClient(transport=httpx.MockTransport(answer)) as http:
            now = datetime.datetime.now(datetime.timezone.utc)
            return await AsyncLokiClient("http://loki", http).query_range("{}", start=now, end=now, limit=10)

    assert [row["line"] for row in asyncio.run(rows())] == ["4", "3", "2", "1"]
    assert ns_to_datetime("1793260800000000000").isoformat() == "2026-10-29T08:00:00+00:00"
    assert ns_to_datetime("x") is None and ns_to_datetime(None) is None


class _DetailsLoki:
    """Netikras Loki detalių užklausoms: atsakymas pagal užklausos srautą."""

    def __init__(self):
        self.rows = {"status": [], "syslog": [], "commands": [], "windows": [], "processes": []}
        self.queries: list[str] = []

    async def query_range(self, query, start=None, end=None, limit=5000):
        self.queries.append(query)
        if 'program="bakalauras-status"' in query:
            return self.rows["status"]
        if 'job="windows"' in query:
            return self.rows["processes" if "Sysmon" in query else "windows"]
        return self.rows["commands" if "type=EXECVE" in query else "syslog"]


def _row(line: str, minutes_ago: float = 1) -> dict:
    ts = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=minutes_ago)
    return {"timestamp": str(int(ts.timestamp()) * 10**9), "line": line, "labels": {"job": "syslog"}}


@pytest.fixture
def details(env, tmp_path):
    """Detalių paslauga su netikru Loki; šio serverio vardas — „testhost“."""
    from app.dependencies import get_device_details
    from app.services.alert_reader import AlertReader
    from app.services.device_details import DeviceDetailsService
    from app.services.device_registry import DeviceRegistry
    from app.services.host_info import HostInfo

    host_dir = tmp_path / "host"
    host_dir.mkdir()
    (host_dir / "hostname").write_text("testhost\n")
    loki = _DetailsLoki()
    service = DeviceDetailsService(loki, DeviceRegistry(), AlertReader(), HostInfo(str(host_dir)))
    env.app.dependency_overrides[get_device_details] = lambda: service
    yield loki
    env.app.dependency_overrides.clear()


def test_device_details_for_this_server(client, details):
    record = ('{"v":1,"cpu_pct":12.5,"mem_total_kb":1000,"mem_avail_kb":250,'
              '"top":[{"name":"firefox","n":3,"cpu":4.5,"mem_kb":5000}]}')
    details.rows["status"] = [_row(f"2026-10-29T12:00:00+00:00 testhost daemon.info bakalauras-status[7]: {record}")]
    details.rows["syslog"] = [
        _row("2026-10-29T12:00:00+00:00 testhost auth.notice sudo[9]:   jonas : TTY=pts/0 ; PWD=/ ; "
             "USER=root ; COMMAND=/usr/bin/id", 2),
        _row("2026-10-29T12:00:00+00:00 testhost daemon.info systemd[1]: Started Daily apt download activities.", 3),
    ]
    resp = client.get("/api/devices/self/details", headers=_login(client))
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"]["cpu_pct"] == 12.5 and body["status"]["programs"][0]["name"] == "firefox"
    assert [p["mem_pct"] for p in body["history"]] == [75.0]
    assert [(a["kind"], a["user"]) for a in body["activity"]] == [("admin", "jonas")]
    assert len(details.queries) == 5 and all('host="testhost"' in q for q in details.queries)


def test_device_details_commands_do_not_crowd_out_rare_events(client, details):
    """Dažni procesų paleidimai (EXECVE, Sysmon 1) — atskira užklausa ir ne daugiau 25 eilučių sraute."""
    details.rows["commands"] = [
        _row(f'2026-10-29T12:00:00+00:00 testhost user.info audisp-syslog[1]: '
             f'type=EXECVE msg=audit(1:{i}): argc=1 a0="ls"', 1 + i / 100) for i in range(60)]
    details.rows["syslog"] = [
        _row("2026-10-29T12:00:00+00:00 testhost auth.notice useradd[5]: new user: name=backdoor, UID=1001", 300)]
    kinds = [a["kind"] for a in client.get("/api/devices/self/details", headers=_login(client)).json()["activity"]]
    assert kinds.count("command") == 25 and kinds[-1] == "account"


def test_device_details_alerts_match_hostname(client, details, env):
    """Rodomi tik šio įrenginio įspėjimai, o sugadinti istorijos įrašai kitų įrašų nepaslepia."""
    (env.tmp / "anomaly_history.json").write_text(json.dumps([
        "sugadintas", {"timestamp": None, "alert_type": "ssh_bruteforce", "source_host": "web-server-01"},
        *({"timestamp": f"2026-10-29T10:{minute}:00+00:00", "alert_type": "ssh_bruteforce", "severity": "high",
           "source_ip": "203.0.113.7", "source_host": "web-server-01", "detection_method": "rule", "details": {}}
          for minute in range(10, 32)),
        {"timestamp": "2026-10-29T11:00:00+00:00", "alert_type": "firewall_spike", "severity": "medium",
         "source_ip": "203.0.113.7", "source_host": "router-01", "detection_method": "rule", "details": {}},
    ]))
    body = client.get("/api/devices/web-server-01/details", headers=_login(client)).json()
    assert body["status"] is None and body["history"] == [] and body["activity"] == []
    assert {a["alert_type"] for a in body["alerts"]} == {"ssh_bruteforce"}
    # Atsakyme – 20 naujausių įspėjimų, o skaičius apima visus.
    assert len(body["alerts"]) == 20 and body["alerts"][0]["timestamp"] == "2026-10-29T10:31:00+00:00"
    assert body["alert_count"] == 22


@pytest.mark.parametrize("key", ["bad host", 'x"y', "a" * 256])
def test_device_details_rejects_bad_keys(client, details, key):
    from urllib.parse import quote
    assert client.get(f"/api/devices/{quote(key, safe='')}/details", headers=_login(client)).status_code == 404
    assert details.queries == []


def test_device_details_self_needs_host_info(tmp_path):
    from app.services.device_details import DeviceDetailsService, DeviceNotFound
    from app.services.host_info import HostInfo
    service = DeviceDetailsService(_DetailsLoki(), registry=None, alert_reader=None, host_info=HostInfo(str(tmp_path)))
    with pytest.raises(DeviceNotFound):
        service.resolve("self")
    for name, text in {"hostname": "testhost\n", "os-release": 'NAME="Ubuntu"\nPRETTY_NAME="Ubuntu 24.04.5 LTS"\n',
                       "version": "Linux version 6.8.0-90-generic (buildd@lcy02) #91-Ubuntu SMP\n"}.items():
        (tmp_path / name).write_text(text)
    assert HostInfo(str(tmp_path)).get() == {
        "hostname": "testhost", "os": "linux", "os_version": "Ubuntu 24.04.5 LTS, Linux 6.8.0-90-generic"}


def test_device_details_requires_login(client):
    assert client.get("/api/devices/self/details").status_code == 401


def test_device_details_survives_rows_that_break_the_classifier(client, details, monkeypatch):
    import app.services.device_details as device_details
    real_classify = device_details.classify

    def flaky(row):
        if "boom" in row["line"]:
            raise RuntimeError("boom")
        return real_classify(row)

    monkeypatch.setattr(device_details, "classify", flaky)
    details.rows["syslog"] = [
        _row("2026-10-29T12:00:00+00:00 testhost auth.notice sudo[9]:   jonas : TTY=pts/0 ; PWD=/ ; "
             "USER=root ; COMMAND=/usr/bin/id", 1),
        _row("boom", 2),
    ]
    body = client.get("/api/devices/self/details", headers=_login(client)).json()
    assert [a["kind"] for a in body["activity"]] == ["admin"]


def test_alert_id_distinguishes_event_keys_and_keeps_old_ids():
    import hashlib

    from app.services.alert_reader import _alert_id
    base = {"timestamp": "t", "alert_type": "win_account_created", "source_ip": "", "source_host": "PC-01"}
    assert _alert_id({**base, "details": {"key": "a"}}) != _alert_id({**base, "details": {"key": "b"}})
    assert _alert_id({**base, "details": {}}) == hashlib.sha1(b"t|win_account_created||PC-01").hexdigest()[:16]


def test_frontend_files_are_revalidated(client):
    for path in ("/", "/login", "/static/js/chart.min.js"):
        r = client.get(path)
        assert r.status_code == 200, path
        assert r.headers.get("cache-control") == "no-cache", path


@pytest.mark.parametrize("hours, minutes", [(1, 2), (6, 10), (12, 30), (24, 60), (48, 120), (168, 360)])
def test_history_uses_exact_window_and_preserves_empty_intervals(hours, minutes):
    from app.routers.traffic import get_traffic_history

    class AlignedLoki:
        async def query_metric(self, query, start, end, step):
            assert 'host="web-1"' in query
            assert step == f"{minutes}m" and f"[{step}]" in query
            assert end - start == datetime.timedelta(hours=hours, minutes=-minutes)
            assert int(end.timestamp()) % (minutes * 60) == 0
            assert "or vector(0)" in query
            delay = int(query.split(" offset ")[1].split("s")[0]) if " offset " in query else 0
            self.last = end - datetime.timedelta(seconds=delay)
            values = [[t, "0"] for t in range(int(start.timestamp()), int(end.timestamp()) + 1, minutes * 60)]
            values[0][1], values[-1][1] = "2", "7"
            return [{"values": values}]

    loki = AlignedLoki()
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    history = asyncio.run(get_traffic_history(loki, hours, "web-1"))
    assert now <= loki.last <= datetime.datetime.now(datetime.timezone.utc)
    assert history.points[-1].time == loki.last.isoformat()
    assert history.step_seconds == minutes * 60
    assert len(history.points) * history.step_seconds == hours * 3600
    assert [point.count for point in history.points] == [2] + [0] * (len(history.points) - 2) + [7]


def test_empty_metric_response_does_not_invent_zero_measurements():
    from app.routers.traffic import get_traffic_history

    class EmptyLoki:
        async def query_metric(self, *args, **kwargs):
            return []

    assert asyncio.run(get_traffic_history(EmptyLoki())).points == []


def test_public_api_docs_disabled(client):
    for path in ("/api/docs", "/docs", "/openapi.json", "/redoc", "/docs/oauth2-redirect"):
        assert client.get(path).status_code == 404


@pytest.mark.parametrize("value, expected", [
    (None, ["None", "None"]),
    ("false", ["None", "None"]),
    ("true", ["/api/docs", "/openapi.json"]),
])
def test_api_docs_follow_environment(tmp_path, value, expected):
    # Parinktis skaitoma įkeliant programą, todėl tikrinama atskirame procese.
    variables = {k: v for k, v in os.environ.items() if k != "DASHBOARD_API_DOCS"}
    variables.update(DASHBOARD_SECRET_KEY="test-secret-key", USERS_DB_PATH=str(tmp_path / "users.json"))
    if value is not None:
        variables["DASHBOARD_API_DOCS"] = value
    result = subprocess.run(
        [sys.executable, "-c", "from app.main import app; print(app.docs_url, app.openapi_url)"],
        cwd=DASHBOARD_DIR, env=variables, capture_output=True, text=True, check=True,
    )
    assert result.stdout.split() == expected


def test_stream_ticket_requires_login_and_is_single_use(client, env):
    from app.routers import stream
    assert client.post("/api/stream/ticket").status_code == 401
    headers = _login(client)
    token = headers["Authorization"].split()[1]
    assert client.get("/api/stream", params={"token": token}).status_code == 401
    response = client.post("/api/stream/ticket", headers=headers)
    assert response.headers["cache-control"] == "no-store"
    key = response.json()["ticket"]
    assert key and token not in key
    # Tiesiogiai gauname atsakymą, kad TestClient nelauktų begalinio srauto pabaigos.
    result = asyncio.run(stream.stream(SimpleNamespace(app=env.app), ticket=key))
    assert result.media_type == "text/event-stream"
    assert client.get("/api/stream", params={"ticket": key}).status_code == 401
    assert client.get("/api/devices", headers={"Authorization": f"Bearer {key}"}).status_code == 401


def test_stream_ticket_expires(client, monkeypatch):
    from app.routers import stream
    monkeypatch.setattr(stream, "monotonic", lambda: 10)
    key = client.post("/api/stream/ticket", headers=_login(client)).json()["ticket"]
    monkeypatch.setattr(stream, "monotonic", lambda: 25)
    assert client.get("/api/stream", params={"ticket": key}).status_code == 401


def test_stream_tickets_are_limited_per_user(client, env):
    # Vienas naudotojas negali užpildyti raktų saugyklos ir taip užblokuoti kitų naudotojų.
    from app.routers import stream
    UserStore(env.tmp / "users.json").set_user("vic", "pw-vic", "viewer")
    admin_key = client.post("/api/stream/ticket", headers=_login(client)).json()["ticket"]
    viewer = _login(client, "vic", "pw-vic")
    responses = [client.post("/api/stream/ticket", headers=viewer)
                 for _ in range(stream.MAX_TICKETS_PER_USER + 3)]
    assert {r.status_code for r in responses} == {200}
    keys = [r.json()["ticket"] for r in responses]
    tickets = env.app.state.stream_tickets
    assert sum(1 for _, claims in tickets.values() if claims["u"] == "vic") == stream.MAX_TICKETS_PER_USER
    assert keys[0] not in tickets and keys[-1] in tickets      # išstumiamas seniausias to naudotojo raktas
    assert admin_key in tickets
    assert client.get("/api/stream", params={"ticket": keys[0]}).status_code == 401


def test_expired_stream_tickets_are_removed(client, env, monkeypatch):
    from app.routers import stream
    headers = _login(client)
    monkeypatch.setattr(stream, "monotonic", lambda: 10)
    old = client.post("/api/stream/ticket", headers=headers).json()["ticket"]
    monkeypatch.setattr(stream, "monotonic", lambda: 10 + stream.TICKET_TTL)
    new = client.post("/api/stream/ticket", headers=headers).json()["ticket"]
    assert list(env.app.state.stream_tickets) == [new] and old != new


def test_stream_rechecks_user_after_issuing_ticket(client, env):
    users = UserStore(env.tmp / "users.json")
    users.set_user("vic", "pw-vic", "viewer")
    headers = _login(client, "vic", "pw-vic")
    key = client.post("/api/stream/ticket", headers=headers).json()["ticket"]
    users.delete_user("vic")
    assert client.get("/api/stream", params={"ticket": key}).status_code == 401


def test_notification_delivered_once_per_id(env):
    from app.services.notifier import Notifier

    delivered = []

    def receive(request):
        delivered.append(json.loads(request.content))
        return httpx.Response(200)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(receive)) as http:
            sender = Notifier(http)
            sender.save_settings(dict(enabled=True, webhook_url="https://example.test/alerts", min_severity="high"))
            alerts = [SimpleNamespace(id="a", severity="medium"),
                      SimpleNamespace(id="b", severity="high", source_ip="192.0.2.1", title="Įvykis")]
            assert await sender.process_new(alerts) == 1
            assert await sender.process_new(alerts) == 0

    asyncio.run(run())
    assert len(delivered) == 1 and "Įvykis" in delivered[0]["text"]


def test_open_stream_stops_after_role_change(client, env):
    from app.routers import stream
    users = UserStore(env.tmp / "users.json")
    users.set_user("sam", "pw-sam", "admin")
    headers = _login(client, "sam", "pw-sam")
    key = client.post("/api/stream/ticket", headers=headers).json()["ticket"]

    async def run():
        async def connected():
            return False
        request = SimpleNamespace(app=env.app, is_disconnected=connected)
        response = await stream.stream(request, ticket=key)
        users.set_user("sam", "pw-sam", "viewer")
        with pytest.raises(StopAsyncIteration):
            await anext(response.body_iterator)

    asyncio.run(run())
