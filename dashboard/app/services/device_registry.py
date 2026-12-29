"""
Įrenginių registras: pridėti įrenginiai ir ištrintųjų vardai JSON failuose.
"""
from __future__ import annotations

import datetime
import json
import logging
import os
import re
import unicodedata
import uuid

from app.services.json_file import write_json

logger = logging.getLogger(__name__)

DEVICES_DB_PATH = os.getenv("DEVICES_DB_PATH", "/state/devices.json")

# Ištrintų įrenginių vardai. Žemėlapis rodo visus, kurių žurnalų gauta per paskutinę valandą,
# todėl be šio sąrašo ištrintas įrenginys grįžtų kaip „aptiktas“.
SUPPRESSED_DB_PATH = os.getenv("SUPPRESSED_DB_PATH", "/state/deleted_hosts.json")

SEED_DEFAULT_DEVICES = os.getenv("SEED_DEFAULT_DEVICES", "1").lower() not in {"0", "false", "no"}

VALID_OS = {"macos", "windows", "linux"}

# Demonstraciniams įrenginiams, kurių OS versija nenurodyta
DEFAULT_OS_VERSION = {
    "macos": "macOS 14 (Sonoma)",
    "windows": "Windows 11 (23H2)",
    "linux": "Ubuntu 24.04 LTS",
    "router": "RouterOS 7.14",
    "server": "Ubuntu Server 22.04 LTS",
}

# Demonstraciniai įrenginiai: srautas ir `./demo.sh attack` taikiniai iškart po paleidimo
DEFAULT_DEVICES = [
    {"id": "default-macbook", "name": "MacBook", "hostname": "macbook",
     "ip": "192.168.1.50", "os": "macos"},
    {"id": "default-win11", "name": "Windows 11 PC", "hostname": "windows-11-pc",
     "ip": "192.168.1.60", "os": "windows"},
    {"id": "default-router", "name": "Maršrutizatorius", "hostname": "router-01",
     "ip": "192.168.1.1", "os": "router"},
    {"id": "default-webserver", "name": "Web serveris", "hostname": "web-server-01",
     "ip": "192.168.1.10", "os": "server"},
]

_IP_RE = re.compile(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$")


def _valid_ip(ip: str) -> bool:
    """Paprastas IPv4 patikrinimas (0-255 kiekvienam oktetui)."""
    m = _IP_RE.match(ip)
    return bool(m) and all(0 <= int(o) <= 255 for o in m.groups())


def _slugify_hostname(name: str) -> str:
    """Paverčia įrenginio pavadinimą į syslog hostname: be tarpų ir diakritinių ženklų („Š“ tampa „s“)."""
    plain = "".join(ch for ch in unicodedata.normalize("NFKD", name) if not unicodedata.combining(ch))
    slug = re.sub(r"[^a-z0-9-]+", "-", plain.lower()).strip("-")
    return slug or "device"


def _read_list(path: str, label: str) -> list:
    """JSON sąrašas iš failo; tuščias, jei failo nėra arba jis sugadintas."""
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (ValueError, OSError) as exc:
        logger.warning("%s failo skaitymo klaida: %s", label, exc)
        return []
    return data if isinstance(data, list) else []


class DeviceRegistry:
    """Įrenginiai laikomi atmintyje, o kiekvienas pakeitimas pirmiausia įrašomas į DEVICES_DB_PATH."""

    def __init__(self) -> None:
        self._devices = [d for d in _read_list(DEVICES_DB_PATH, "Įrenginių") if isinstance(d, dict)]
        self._suppressed = {str(h) for h in _read_list(SUPPRESSED_DB_PATH, "Pašalintų įrenginių")}
        if SEED_DEFAULT_DEVICES:
            self._ensure_defaults()

    def _ensure_defaults(self) -> None:
        """Prideda numatytuosius įrenginius, jei jų dar nėra ir naudotojas jų neištrynė."""
        present = {d.get("hostname") for d in self._devices} | self._suppressed
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        added = [
            {
                **d,
                "os_version": DEFAULT_OS_VERSION.get(d["os"], ""),
                "synthetic": True,
                "enabled": True,
                "created_at": now,
            }
            for d in DEFAULT_DEVICES if d["hostname"] not in present
        ]
        if not added:
            return
        try:
            self._store([*self._devices, *added], self._suppressed)
        except OSError as exc:   # skydelis turi pasileisti ir tada, kai diskas pilnas
            logger.error("Demonstracinių įrenginių įrašyti nepavyko: %s", exc)

    def _store(self, devices: list[dict], suppressed: set[str]) -> None:
        """Įrašo pakeitimą į failus ir tik tada pritaiko atmintyje. Kelia OSError, jei įrašyti nepavyko."""
        write_json(DEVICES_DB_PATH, devices)
        if suppressed != self._suppressed:
            write_json(SUPPRESSED_DB_PATH, sorted(suppressed), indent=None)
        self._devices, self._suppressed = devices, suppressed

    def _unique_hostname(self, base: str) -> str:
        existing = {d["hostname"] for d in self._devices}
        if base not in existing:
            return base
        i = 2
        while f"{base}-{i}" in existing:
            i += 1
        return f"{base}-{i}"

    def list_all(self) -> list[dict]:
        return list(self._devices)

    def suppressed_hostnames(self) -> set[str]:
        return set(self._suppressed)

    def get(self, device_id: str) -> dict | None:
        return next((d for d in self._devices if d["id"] == device_id), None)

    def add(self, name: str, ip: str, os_type: str, os_version: str | None = None,
            synthetic: bool = True) -> dict:
        """
        Sukuria ir išsaugo naują įrenginį. Kelia ValueError, jei duomenys netinkami.
        synthetic=True: demonstracinis, jo srautą generuoja skydelis; False: žurnalus siunčia pats.
        """
        name = name.strip()
        if not name:
            raise ValueError("Pavadinimas privalomas")
        os_type = os_type.strip().lower()
        if os_type not in VALID_OS:
            raise ValueError("Pasirinkite macOS, Windows arba Linux")
        ip = ip.strip()
        if not _valid_ip(ip):
            raise ValueError("Neteisingas IPv4 adresas")

        os_version = (os_version or "").strip()
        if synthetic and not os_version:
            os_version = DEFAULT_OS_VERSION[os_type]
        device = {
            "id": uuid.uuid4().hex[:12],
            "name": name,
            "hostname": self._unique_hostname(_slugify_hostname(name)),
            "ip": ip,
            "os": os_type,
            "os_version": os_version,
            "synthetic": synthetic,
            "enabled": True,
            "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        self._store([*self._devices, device], self._suppressed - {device["hostname"]})
        logger.info("Pridėtas įrenginys: %s (%s, %s)", device["hostname"], ip, os_type)
        return device

    def delete(self, device_id: str) -> bool:
        device = self.get(device_id)
        if device is None:
            return False
        hostname = device.get("hostname", "")
        self._store([d for d in self._devices if d["id"] != device_id],
                    self._suppressed | ({hostname} if hostname else set()))
        logger.info("Pašalintas įrenginys: %s (%s)", device_id, hostname)
        return True
