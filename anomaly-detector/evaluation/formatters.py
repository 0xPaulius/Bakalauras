"""
Įvykių pavertimas tokiomis pat eilutėmis ir etiketėmis, kokias sukuria veikianti sistema.

syslog-ng įvykį įrašo į vieną ar kelis failus pagal šabloną
`${R_ISODATE} ${HOST} ${FACILITY}.${LEVEL} ${PROGRAM}[${PID}]: ${MESSAGE}`, o Alloy iš eilutės
išskiria etiketes (host, facility, severity, program) ir prideda `job` pagal failą
(all-*.log=syslog, errors-*.log=errors, security-*.log=security).
Vertinant vietoj gavimo laiko naudojama originali rinkinio laiko žyma.
"""
from __future__ import annotations

import re

from .schema import Event

# Atitinka config/alloy/collector.alloy regex ir syslog-ng šabloną.
LINE_TEMPLATE = "{iso} {host} {facility}.{severity} {program}[{pid}]: {message}"

_ERROR_SEVERITIES = {"err", "crit", "alert", "emerg", "error"}

# Atitinka config/syslog-ng/syslog-ng.conf filter f_security match() sąrašą.
_SECURITY_PATTERNS = re.compile(
    r"Failed password|authentication failure|Invalid user|BREAK-IN ATTEMPT|"
    r"refused connect|unauthorized|denied|blocked|attack|DROP|REJECT"
)


def is_endpoint(ev: Event) -> bool:
    """
    Kompiuterių telemetrija (job windows, linux_endpoint): Alloy agentas ją siunčia aplenkdamas
    syslog-ng, todėl eilutė lieka nepakeista (Windows įvykio JSON), o etiketės — job, host ir channel.
    """
    return bool(ev.extra_labels) or ev.job not in ("syslog", "errors", "security")


def render_line(ev: Event) -> str:
    """Eilutė, kokią įrašytų Loki."""
    if is_endpoint(ev):
        return ev.message
    iso = ev.ts.isoformat()
    return LINE_TEMPLATE.format(
        iso=iso, host=ev.host, facility=ev.facility, severity=ev.severity,
        program=ev.program, pid=ev.pid, message=ev.message,
    )


def stream_labels(ev: Event) -> dict[str, str]:
    """Etiketės, kurias srautui priskirtų Alloy."""
    if is_endpoint(ev):
        return {"job": ev.job, "host": ev.host, **{k: str(v) for k, v in ev.extra_labels.items()}}
    return {
        "job": ev.job,
        "host": ev.host,
        "facility": ev.facility,
        "severity": ev.severity,
        "program": ev.program.strip(),
    }


def routed_jobs(ev: Event) -> list[str]:
    """Job srautai, į kuriuos įvykis patektų pagal syslog-ng filtrus."""
    if is_endpoint(ev):
        return [ev.job]
    jobs = [ev.job]
    if ev.severity in _ERROR_SEVERITIES:
        jobs.append("errors")
    if _SECURITY_PATTERNS.search(ev.message):
        jobs.append("security")
    return jobs
