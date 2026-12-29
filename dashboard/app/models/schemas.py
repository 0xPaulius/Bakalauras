"""
Pydantic atsakymų modeliai dashboard API.
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel

SEVERITY_RANK = {"low": 1, "medium": 2, "high": 3, "critical": 4}


class TrafficPoint(BaseModel):
    time: str          # ISO timestamp
    count: int


class TrafficCurrent(BaseModel):
    total: int
    logs_per_minute: float
    by_severity: dict[str, int]
    by_job: dict[str, int]


class TrafficHistory(BaseModel):
    step_seconds: int
    points: list[TrafficPoint]


class AlertItem(BaseModel):
    id: str
    timestamp: str
    severity: str           # "low" | "medium" | "high" | "critical"
    alert_type: str
    # Lithuanian; the English texts are in the frontend (i18n.js)
    title: str
    explanation: str
    recommendation: str
    source_ip: str
    source_host: str
    detection_method: str
    details: dict[str, Any]
    sample_lines: list[str] = []   # žurnalo eilutės, sukėlusios įspėjimą
    attack_techniques: list[str] = []   # MITRE ATT&CK technique IDs (e.g. T1110.001)


class AlertList(BaseModel):
    alerts: list[AlertItem]
    total: int
    page: int
    pages: int


class LogLine(BaseModel):
    """Viena neapdorota žurnalo eilutė iš Loki (su išgautomis etiketėmis)."""
    time: str           # ISO timestamp (Loki entry time)
    host: str = ""
    program: str = ""
    severity: str = ""
    line: str = ""      # raw, full syslog line


class LogLines(BaseModel):
    lines: list[LogLine]
    total: int


class ServiceHealth(BaseModel):
    name: str
    label: str          # Lithuanian display name
    status: str         # "ok" | "warning" | "critical" | "unknown"
    message: str        # Lithuanian status message


class HealthStatus(BaseModel):
    demo_mode: bool = False
    overall: str        # "ok" | "warning" | "critical"
    services: list[ServiceHealth]
    checked_at: str


class DeviceCreate(BaseModel):
    name: str
    ip: str
    os: str                         # "macos" | "windows" | "linux"
    os_version: str | None = None   # optional override; demo devices have defaults per OS
    synthetic: bool = True          # False — real endpoint that sends its own logs


class Device(BaseModel):
    id: str
    name: str
    hostname: str       # syslog HOST label
    ip: str
    os: str             # "macos" | "windows" | "linux" | "router" | "server"
    os_version: str = ""
    synthetic: bool = True          # generated-traffic device (vs real, discovered host)
    enabled: bool = True
    created_at: str
    alert_count: int = 0            # Computed from alert history (not persisted)


class DeviceList(BaseModel):
    devices: list[Device]
    total: int


class DemoScenarioRequest(BaseModel):
    """Demonstracinės atakos pasirinkimas (`./demo.sh attack`)."""
    attack: str = "full"   # "ssh_bruteforce" | "firewall_spike" | "full"


class SimulateResponse(BaseModel):
    detail: str         # Lithuanian status message
    target: str         # hostname, or two of them joined for "full"
    attacker_ip: str


class DeviceNode(BaseModel):
    """Vienas mazgas įrenginių žemėlapyje (registruotas, savas serveris arba aptiktas)."""
    id: str
    name: str
    hostname: str
    ip: str = ""
    os: str = "unknown"             # as in Device, or "unknown"
    os_version: str = ""
    source: str = "discovered"      # "registered" | "self" | "discovered"
    online: bool = False
    logs_5m: int = 0
    logs_1h: int = 0
    last_seen: str | None = None    # ISO timestamp of newest log
    alert_count: int = 0


class CollectorNode(BaseModel):
    name: str
    online: bool
    logs_5m: int


class DeviceMap(BaseModel):
    collector: CollectorNode
    devices: list[DeviceNode]
    generated_at: str


class NotificationSettings(BaseModel):
    """Pranešimų (webhook) nustatymai — saugomi /state/notify.json."""
    enabled: bool = False
    webhook_url: str = ""
    min_severity: str = "medium"   # "low" | "medium" | "high" | "critical"


class ProgramUsage(BaseModel):
    """Programa (procesai, sugrupuoti pagal vardą) iš įrenginio būsenos įrašo."""
    name: str
    processes: int
    cpu_pct: float              # visų branduolių dalis per 1 s matavimą
    mem_kb: int                 # suminė RSS


class HostStatus(BaseModel):
    """Naujausias įrenginio būsenos įrašas (status heartbeat)."""
    time: str                   # ISO; kada įrašą gavo kolektorius
    uptime_s: int | None = None
    cpus: int | None = None
    cpu_pct: float | None = None
    load: list[float] = []
    mem_total_kb: int | None = None
    mem_avail_kb: int | None = None
    disk_used_kb: int | None = None
    disk_avail_kb: int | None = None
    procs: int | None = None
    users: list[str] = []
    programs: list[ProgramUsage] = []


class StatusPoint(BaseModel):
    """Vienas CPU / atminties taškas (paskutinės valandos sparkline)."""
    time: str
    cpu_pct: float | None = None
    mem_pct: float | None = None


class ActivityItem(BaseModel):
    """Pastebimas įrenginio veiksmas (prisijungimas, sudo, paskyros pakeitimas, komanda ...)."""
    time: str
    kind: str                   # login | auth_failed | admin | account | command | script | boot | log_cleared | update
    user: str = ""
    text: str


class DeviceDetails(BaseModel):
    """Įrenginio detalių puslapio duomenys."""
    status: HostStatus | None = None
    history: list[StatusPoint] = []
    activity: list[ActivityItem] = []
    alerts: list[AlertItem] = []   # naujausi
    alert_count: int = 0           # visi istorijoje saugomi šio įrenginio įspėjimai
