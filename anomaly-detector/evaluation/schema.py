"""
Bendros vertinimo duomenų struktūros: žurnalo įvykis, atakos intervalas ir rinkinys.

Vienas `Event` atitinka vieną žurnalo eilutę. Adapteriai (AIT, OTRF, EVTX) verčia
neapdorotus duomenis į `Event` sąrašą; `is_attack` ateina iš rinkinio žymių.
"""
from __future__ import annotations

import datetime
from dataclasses import dataclass, field


@dataclass
class Event:
    ts: datetime.datetime
    host: str
    message: str
    program: str = "unknown"
    pid: str = ""
    facility: str = "user"
    severity: str = "info"
    job: str = "syslog"          # kolektoriaus all-*.log srautas
    is_attack: bool = False
    attack_labels: list[str] = field(default_factory=list)
    # Papildomos Loki etiketės (Windows: channel). Jei jų yra, `message` įkeliama be syslog šablono.
    extra_labels: dict = field(default_factory=dict)


@dataclass
class AttackInterval:
    """Atakos fazės (AIT) arba vieno atakos failo (OTRF, EVTX) laiko intervalas."""
    name: str
    start: datetime.datetime
    end: datetime.datetime
    techniques: list[str] = field(default_factory=list)


@dataclass
class Dataset:
    name: str
    events: list[Event]
    attacks: list[AttackInterval]
    start: datetime.datetime
    end: datetime.datetime
