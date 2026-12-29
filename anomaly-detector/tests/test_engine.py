"""
Engine (bendro aptikimo ciklo) testai: virtualus laikrodis, cooldown ir ML dažnis.
"""
from __future__ import annotations

import datetime
import json

from detector import SSH_BRUTE_THRESHOLD, Engine, LokiClient, LokiError, Selectors
from tests.fake_loki import event_ids

T0 = datetime.datetime(2022, 1, 24, 12, 0, tzinfo=datetime.timezone.utc)


class RecordingLokiClient(LokiClient):
    """Grąžina SSH nesėkmes `Failed password` užklausai ir įsimena užklausas."""

    def __init__(self):
        super().__init__("http://fake")
        self.calls: list[tuple[str, datetime.datetime, datetime.datetime]] = []
        self.metric_calls: list[tuple[str, datetime.datetime]] = []

    def query_range(self, query, start=None, end=None, limit=5000):
        self.calls.append((query, start, end))
        if "Failed password" in query:
            return [
                {"timestamp": "0", "line": f"Failed password for root from 10.0.0.5 port {p}",
                 "labels": {"host": "web-1"}}
                for p in range(SSH_BRUTE_THRESHOLD)
            ]
        return []

    def instant_query(self, query, at=None):
        self.metric_calls.append((query, at))
        return [{"labels": {}, "value": 10.0}]


class StubML:
    def __init__(self):
        self.calls: list[datetime.datetime] = []

    def detect(self, window_minutes: int = 10, now=None):
        self.calls.append(now)
        return []


def test_alert_timestamp_follows_virtual_clock():
    raw, new = Engine(RecordingLokiClient(), enable_ml=False).run_cycle(T0)
    assert [a.alert_type for a in raw] == ["ssh_bruteforce"]
    assert new[0].timestamp == T0.isoformat()


def test_engine_fills_attack_techniques_from_catalog():
    raw, _ = Engine(RecordingLokiClient(), enable_ml=False).run_cycle(T0)
    ssh = next(a for a in raw if a.alert_type == "ssh_bruteforce")
    assert ssh.attack_techniques == ["T1110.001"]


def test_queries_use_window_ending_at_virtual_now():
    loki = RecordingLokiClient()
    Engine(loki, enable_ml=False).run_cycle(T0)
    assert loki.calls and all(c[1:] == (T0 - datetime.timedelta(minutes=5), T0) for c in loki.calls)
    assert loki.metric_calls and all(at == T0 for _, at in loki.metric_calls)


def test_cooldown_uses_virtual_time():
    engine = Engine(RecordingLokiClient(), enable_ml=False, cooldown_seconds=300)
    _, first = engine.run_cycle(T0)
    raw, second = engine.run_cycle(T0 + datetime.timedelta(seconds=60))
    _, third = engine.run_cycle(T0 + datetime.timedelta(seconds=300))

    assert len(first) == 1
    assert len(raw) == 1 and second == []      # aptikta, bet nuslopinta
    assert len(third) == 1                      # cooldown praėjo virtualiu laiku


class AccountsCreatedLoki(RecordingLokiClient):
    """Trys skirtingos Windows paskyros (4720) tame pačiame host'e per vieną langą."""

    def query_range(self, query, start=None, end=None, limit=5000):
        if 'job="windows"' not in query or "4720" not in event_ids(query):
            return []   # kaip tikras Loki: tik užklausos event_id filtrą atitinkantys įvykiai
        return [{"timestamp": "0", "labels": {"job": "windows"}, "line": json.dumps({
            "event_id": 4720, "channel": "Security", "computer": "PC-01",
            "event_data": f'<Data Name="TargetUserName">{user}</Data>'})}
            for user in ("backdoor1", "backdoor2", "backdoor3")]


def test_cooldown_keeps_distinct_events_of_same_type_and_host():
    engine = Engine(AccountsCreatedLoki(), enable_ml=False, enable_linux=False, cooldown_seconds=300)
    _, first = engine.run_cycle(T0)
    _, repeat = engine.run_cycle(T0 + datetime.timedelta(seconds=5))

    assert sorted(a.details["key"] for a in first) == ["backdoor1", "backdoor2", "backdoor3"]
    assert repeat == []                         # tie patys įvykiai — nuslopinti


def test_failing_check_does_not_stop_others():
    """
    Neatsakius Loki praleidžiami tik kiekių tikrinimai, o prieš juos einanti SSH taisyklė ir po jų
    einantis ML sluoksnis įvykdomi.
    """
    class MetricsDown(RecordingLokiClient):
        def instant_query(self, query, at=None):
            raise LokiError("neatsako")

    engine = Engine(MetricsDown(), enable_ml=True, ml_every_n_cycles=1, ml_state_dir=None)
    engine.ml_detector = StubML()
    raw, _ = engine.run_cycle(T0)

    assert [a.alert_type for a in raw] == ["ssh_bruteforce"]
    assert engine.ml_detector.calls == [T0]
    assert not engine.stat_detector.baseline_history   # neatsakyta užklausa nėra nulis įrašų


def test_ml_off_by_default_and_runs_every_nth_cycle():
    assert Engine(RecordingLokiClient()).ml_detector is None

    engine = Engine(RecordingLokiClient(), enable_ml=True, ml_every_n_cycles=2, ml_state_dir=None)
    stub = StubML()
    engine.ml_detector = stub
    for i in range(5):
        engine.run_cycle(T0 + datetime.timedelta(minutes=i))
    assert stub.calls == [T0 + datetime.timedelta(minutes=1), T0 + datetime.timedelta(minutes=3)]


def test_extra_matchers_scope_every_query():
    class BusyLoki(RecordingLokiClient):
        """Tiek įrašų, kad suveiktų visos kiekių taisyklės: tada prašoma ir pavyzdinių eilučių."""

        def instant_query(self, query, at=None):
            super().instant_query(query, at)
            return [{"labels": {"host": "web-1"}, "value": 100.0}]

    loki = BusyLoki()
    engine = Engine(loki, selectors=Selectors(extra_matchers='dataset="ait"'), enable_ml=True,
                    ml_every_n_cycles=1, ml_state_dir=None)
    engine.stat_detector.baseline_history.extend((T0.timestamp() - 7200 + i, 1.0 + i % 2) for i in range(5))
    raw, _ = engine.run_cycle(T0)
    assert {"firewall_spike", "log_volume_spike", "high_error_rate"} <= {a.alert_type for a in raw}
    queries = [q for q, _, _ in loki.calls] + [q for q, _ in loki.metric_calls]
    assert queries
    assert all('dataset="ait"' in query for query in queries)


def test_default_selectors_unchanged():
    sel = Selectors(extra_matchers="")
    assert sel.syslog == '{job="syslog"}'
    assert sel.errors == '{job="errors"}'
    assert sel.stream("windows", 'channel="Security"') == '{job="windows", channel="Security"}'


def test_record_only_writes_local_history(tmp_path, monkeypatch):
    import os
    import socket

    import requests

    import detector

    path = tmp_path / "history.json"
    monkeypatch.setattr(detector, "ANOMALY_DB_PATH", str(path))
    monkeypatch.setenv("ALERT_WEBHOOK_URL", "https://example.test/alerts")
    calls = []
    monkeypatch.setattr(requests.Session, "request", lambda *args, **kwargs: calls.append(args))
    # Bet kuri HTTP biblioteka jungtųsi per socket.connect, todėl stebimas ir jis.
    monkeypatch.setattr(socket.socket, "connect", lambda self, address: calls.append(address))
    alert = detector.Alert(T0.isoformat(), "high", "rule", "ssh_bruteforce", "Test")
    detector.AlertHistory().record([alert])
    assert json.loads(path.read_text()) == [alert.to_dict()]
    path.write_text("[{")   # sugadinta istorija lieka kitu vardu, o nauji įspėjimai įrašomi
    detector.AlertHistory().record([alert])
    assert json.loads(path.read_text()) == [alert.to_dict()]
    assert (tmp_path / "history.json.sugadintas").read_text() == "[{"
    history = detector.AlertHistory()
    with monkeypatch.context() as full_disk:
        full_disk.setattr(detector.os, "fsync", lambda fd: os.write(-1, b""))   # OSError
        history.record([alert])
    assert len(json.loads(path.read_text())) == 1
    history.record([])   # neįrašytas įspėjimas išsaugomas kitą ciklą
    assert json.loads(path.read_text()) == [alert.to_dict()] * 2

    # Eilučių ilgį ir vardus parenka siuntėjas: tikro dydžio įspėjimas nekinta, o suklastotas trumpinamas.
    path.unlink()
    genuine = detector.Alert(T0.isoformat(), "high", "rule", "ssh_bruteforce", "Test", "app-server-1, db-1", "10.0.0.9",
                             {"target_hosts": ["app-server-1", "db-1"], "key": "k" * 16_000}, ["x" * 40_000, *["x" * 1_000] * 14])
    names = ["0" * 60_000, *(f"vardas-{i:04}" for i in range(5000)), "web-1"]
    forged = detector.Alert(T0.isoformat(), "high", "rule", "ssh_bruteforce", "y" * 60_000, ", ".join(names[1:]), "a:" * 30_000,
                            {"usernames_tried": names, "unique_username_count": 5002, "key": "\x01" * 16_000}, ["z" * 60_000] * 15)
    detector.AlertHistory().record([genuine, forged])
    first, second = json.loads(path.read_text())
    assert first == genuine.to_dict()
    assert len(json.dumps(second)) < 170_000
    assert len(second["sample_lines"]) == 15 and all(line.endswith("z […]") for line in second["sample_lines"])
    tried = second["details"]["usernames_tried"]
    assert tried[:1] + tried[-2:] == ["vardas-0000", "web-1", "[…]"]   # trumpiausi vardai lieka
    assert second["source_host"].startswith("vardas-0000, ") and second["source_host"].endswith(", web-1, […]")
    assert second["details"]["unique_username_count"] == 5002
    assert not calls
