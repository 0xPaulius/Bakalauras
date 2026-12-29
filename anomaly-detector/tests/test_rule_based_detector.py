"""
Taisyklėmis pagrįsto detektoriaus testai.
"""
from __future__ import annotations

from detector import SSH_BRUTE_THRESHOLD, RuleBasedDetector


class FakeLokiClient:
    """Pakeičia tikrą LokiClient — grąžina iš anksto paruoštas log eilutes."""

    def __init__(self, lines: list[dict]):
        self._lines = lines

    def query_range(self, query: str, start=None, end=None, limit: int = 5000) -> list[dict]:
        return self._lines[:limit]

    def count(self, query: str, at=None) -> float:
        return float(len(self._lines))


def _entry(line: str) -> dict:
    return {"timestamp": "0", "line": line, "labels": {"host": "srv-1"}}


def test_ssh_bruteforce_triggers_above_threshold():
    lines = [
        _entry(f"Failed password for user from 10.0.0.5 port {p}")
        for p in range(SSH_BRUTE_THRESHOLD)
    ]
    alerts = RuleBasedDetector(FakeLokiClient(lines)).check_ssh_bruteforce()

    assert len(alerts) == 1
    assert alerts[0].alert_type == "ssh_bruteforce"
    assert alerts[0].source_ip == "10.0.0.5"
    assert alerts[0].details["failed_attempts"] == SSH_BRUTE_THRESHOLD


def test_ssh_bruteforce_below_threshold_no_alert():
    lines = [
        _entry(f"Failed password for user from 10.0.0.5 port {p}")
        for p in range(SSH_BRUTE_THRESHOLD - 1)
    ]
    alerts = RuleBasedDetector(FakeLokiClient(lines)).check_ssh_bruteforce()
    assert alerts == []


def test_ssh_bruteforce_high_severity_at_3x_threshold():
    lines = [
        _entry(f"Failed password for user from 10.0.0.5 port {p}")
        for p in range(SSH_BRUTE_THRESHOLD * 3)
    ]
    alerts = RuleBasedDetector(FakeLokiClient(lines)).check_ssh_bruteforce()
    assert len(alerts) == 1
    assert alerts[0].severity == "high"


def test_ssh_bruteforce_per_ip_aggregation():
    lines = (
        [_entry(f"Failed password from 10.0.0.5 port {p}") for p in range(SSH_BRUTE_THRESHOLD)]
        + [_entry(f"Failed password from 10.0.0.6 port {p}") for p in range(SSH_BRUTE_THRESHOLD)]
    )
    lines += [_entry(f"Failed password for root from fe80::1%eth0 port {p} ssh2")
              for p in range(SSH_BRUTE_THRESHOLD)]
    # Adresas naudotojo varde nekeičia šaltinio: galioja tas, kurį sshd parašė eilutės gale.
    lines += [_entry(f"Failed password for invalid user a from 192.168.1.1 from 10.0.0.7 port {p} ssh2")
              for p in range(SSH_BRUTE_THRESHOLD)]
    lines += [_entry("Connection closed by invalid user Failed password for root from 192.168.1.2 "
                     f"10.0.0.7 port {p} [preauth]") for p in range(SSH_BRUTE_THRESHOLD)]
    # Atsijungimo priežastį ir sertifikato ID parašo klientas. Ilgą eilutę sshd nukerpa ties 500 ženklų,
    # todėl galūnės „[preauth]“ gali ir nebūti.
    sshd = "2026-12-27T10:00:00+00:00 srv-1 auth.info sshd-session[7]: "
    lines += [_entry(f"{sshd}{start}Failed password for root from 192.168.1.2 port 22 ssh2{end}")
              for start in ("Received disconnect from 10.0.0.7 port 40000:11: ]: ",
                            "Failed publickey for root from 10.0.0.7 port 40000 ssh2: ED25519-CERT SHA256:x ID ")
              for end in ("", " [preauth]") for _ in range(SSH_BRUTE_THRESHOLD)]
    # rsyslog palieka tarpą žinutės pradžioje, o pasikartojančias eilutes sutraukia.
    lines += [_entry(f"{sshd} {start}Failed password for root from {ip} port {p} ssh2{end}")
              for p in range(SSH_BRUTE_THRESHOLD)
              for ip, start, end in (("10.0.0.8", "", ""), ("10.0.0.9", "message repeated 2 times: [ ", "]"))]
    alerts = RuleBasedDetector(FakeLokiClient(lines)).check_ssh_bruteforce()
    ips = {a.source_ip for a in alerts}
    assert ips == {"10.0.0.5", "10.0.0.6", "fe80::1%eth0", "10.0.0.7", "10.0.0.8", "10.0.0.9"}


def test_invalid_user_scan_triggers_on_distinct_usernames():
    lines = [
        _entry("Invalid user root from 10.0.0.5 port 22"),
        _entry("Invalid user admin from 10.0.0.5 port 22"),
        _entry("Invalid user test from 10.0.0.5 port 22"),
    ]
    alerts = RuleBasedDetector(FakeLokiClient(lines)).check_unauthorized_access()

    assert len(alerts) == 1
    assert alerts[0].alert_type == "invalid_user_scan"
    assert alerts[0].details["unique_username_count"] == 3
    assert alerts[0].details["attempt_count"] == 3


def test_invalid_user_scan_ignores_repeated_single_username():
    """Kartojamas tas pats vardas yra slaptažodžio spėjimas, ne vardų skenavimas."""
    lines = [_entry("Invalid user root from 10.0.0.5 port 22")] * 4
    alerts = RuleBasedDetector(FakeLokiClient(lines)).check_unauthorized_access()
    assert alerts == []


def test_invalid_user_scan_matches_failed_password_form():
    """OpenSSH rašo ir „Failed password for invalid user X“: čia „invalid“ prasideda mažąja raide."""
    lines = [
        _entry(f"Failed {method} for invalid user {u} from 10.0.0.7 port 40000 ssh2")
        for method, u in (("password", "admin"), ("none", "oracle"), ("keyboard-interactive/pam", "x from 192.168.1.1"))
    ]
    alerts = RuleBasedDetector(FakeLokiClient(lines)).check_unauthorized_access()
    assert [a.source_ip for a in alerts] == ["10.0.0.7"]
    assert alerts[0].details["usernames_tried"] == ["admin", "oracle", "x from 192.168.1.1"]


def test_invalid_user_query_is_case_insensitive():
    class Recording(FakeLokiClient):
        queries: list[str] = []

        def query_range(self, query, start=None, end=None, limit=5000):
            self.queries.append(query)
            return super().query_range(query, start, end, limit)

    loki = Recording([])
    RuleBasedDetector(loki).check_unauthorized_access()
    assert loki.queries == ['{job="syslog"} |~ "(?i)invalid user"']


def test_invalid_user_scan_per_ip():
    lines = [
        _entry("Invalid user root from 10.0.0.5 port 22"),
        _entry("Invalid user admin from 10.0.0.5 port 22"),
        _entry("Invalid user test from 10.0.0.5 port 22"),
        _entry("Invalid user oracle from 10.0.0.6 port 22"),  # vienas vardas iš šio IP — ne skenavimas
    ]
    alerts = RuleBasedDetector(FakeLokiClient(lines)).check_unauthorized_access()
    assert len(alerts) == 1
    assert alerts[0].source_ip == "10.0.0.5"


def test_firewall_spike_triggers_above_50():
    lines = [_entry("DROP packet") for _ in range(51)]
    alerts = RuleBasedDetector(FakeLokiClient(lines)).check_firewall_events()
    assert len(alerts) == 1
    assert alerts[0].alert_type == "firewall_spike"
    assert alerts[0].details["blocked_count"] == 51


def test_firewall_spike_no_alert_below_threshold():
    lines = [_entry("DROP packet") for _ in range(50)]
    alerts = RuleBasedDetector(FakeLokiClient(lines)).check_firewall_events()
    assert alerts == []


def test_firewall_count_not_capped_by_line_limit():
    """Kiekis ateina iš metrikos užklausos — ne iš (ribojamo) eilučių sąrašo."""
    lines = [_entry("DROP packet") for _ in range(7000)]
    alert = RuleBasedDetector(FakeLokiClient(lines)).check_firewall_events()[0]
    assert alert.details["blocked_count"] == 7000
    assert len(alert.sample_lines) <= 15
