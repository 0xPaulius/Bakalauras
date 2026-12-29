"""
Naudotojų saugykla (/state/users.json). Slaptažodžiai saugomi tik kaip scrypt maišos su
atsitiktine druska.

Rolės: `admin` (valdo įrenginius, demonstracines atakas, pranešimus) ir `viewer` (tik skaitymas).
Pirmą kartą sukuriamas admin iš aplinkos kintamųjų (DASHBOARD_ADMIN_USER / DASHBOARD_ADMIN_PASSWORD).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import secrets
from pathlib import Path

from app.services.json_file import write_json

logger = logging.getLogger(__name__)

ROLES = ("admin", "viewer")
DEFAULT_PASSWORD = "Bakalauras-demo"  # viešai žinoma docker-compose.yml ir .env.example reikšmė
# scrypt parametrai: N=2**15 (32 MiB vienai maišai); kai p=1, OWASP siūlo N=2**17 (128 MiB).
# Testuose N mažinamas aplinkos kintamuoju SCRYPT_N.
_SCRYPT_N = int(os.getenv("SCRYPT_N", str(2 ** 15)))
_SCRYPT_R = 8
_SCRYPT_P = 1
_DKLEN = 32
# scrypt naudoja 128*N*r baitų; maxmem=0 reiškia OpenSSL ribą 32 MiB, o kai N=2**15,
# reikia šiek tiek daugiau, todėl riba nurodoma aiškiai, su atsarga.
_SCRYPT_MAXMEM = 2 * 128 * _SCRYPT_N * _SCRYPT_R


def _hash_password(password: str, salt: bytes) -> str:
    # surrogatepass: JSON užklausoje gali būti ženklas, kurio įprasta UTF-8 koduotė užrašyti negali.
    dk = hashlib.scrypt(password.encode(errors="surrogatepass"), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R,
                        p=_SCRYPT_P, dklen=_DKLEN, maxmem=_SCRYPT_MAXMEM)
    return dk.hex()


class UserStore:
    def __init__(self, path: str | None = None) -> None:
        self.path = Path(path or os.getenv("USERS_DB_PATH", "/state/users.json"))
        self._version: tuple[int, int, int] | None = None
        self._users: dict[str, dict] = {}
        try:
            self._users = self._load()
        except FileNotFoundError:
            pass
        except ValueError as exc:
            damaged = self.path.with_name(f"{self.path.name}.sugadintas")
            os.replace(self.path, damaged)
            logger.error("Naudotojų failas sugadintas (%s) ir pervadintas į %s", exc, damaged)
        if not self._users:
            self._bootstrap_admin()

    def _file_version(self) -> tuple[int, int, int]:
        """Kiekvienas įrašymas sukuria naują failą, o vien laiko žyma dviejų greitų įrašymų gali neatskirti."""
        stat = self.path.stat()
        return stat.st_ino, stat.st_mtime_ns, stat.st_size

    def _load(self) -> dict[str, dict]:
        self._version = self._file_version()
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _refresh(self) -> None:
        """Perskaito failą, jei jį pakeitė kitas procesas (pvz. manage_users CLI)."""
        try:
            if self._file_version() != self._version:
                self._users = self._load()
        except FileNotFoundError:
            pass
        except ValueError as exc:
            logger.error("Naudotojų failas sugadintas (%s): galioja anksčiau perskaitytos paskyros", exc)

    def _save(self) -> None:
        write_json(self.path, self._users)

    def _bootstrap_admin(self) -> None:
        password = os.getenv("DASHBOARD_ADMIN_PASSWORD")
        if not password:
            raise RuntimeError("Nenustatytas DASHBOARD_ADMIN_PASSWORD: be jo negalima sukurti pirmojo "
                               "administratoriaus")
        if password == DEFAULT_PASSWORD:
            logger.warning("Galioja numatytasis administratoriaus slaptažodis. Jei skydelis pasiekiamas "
                           "iš tinklo, slaptažodį pakeiskite")
        self.set_user(os.getenv("DASHBOARD_ADMIN_USER", "admin"), password, "admin")

    def set_user(self, username: str, password: str, role: str = "viewer") -> None:
        if role not in ROLES:
            raise ValueError(f"Neteisinga rolė: {role} (galimos: {', '.join(ROLES)})")
        if not username or not password:
            raise ValueError("Naudotojo vardas ir slaptažodis privalomi")
        salt = secrets.token_bytes(16)
        self._users[username] = {"role": role, "salt": salt.hex(),
                                 "hash": _hash_password(password, salt)}
        self._save()

    def delete_user(self, username: str) -> bool:
        if username in self._users:
            del self._users[username]
            self._save()
            return True
        return False

    def list_users(self) -> dict[str, str]:
        """{naudotojo vardas: rolė} — be maišų."""
        return {u: rec["role"] for u, rec in self._users.items()}

    def role(self, username: str) -> str | None:
        """Dabartinė naudotojo rolė arba None, jei naudotojo nebėra (įskaitant CLI pakeitimus)."""
        self._refresh()
        rec = self._users.get(username)
        return rec["role"] if rec else None

    def verify(self, username: str, password: str) -> str | None:
        """Grąžina rolę, jei slaptažodis teisingas; kitaip None (constant-time)."""
        self._refresh()
        rec = self._users.get(username)
        if not rec:
            # Vykdome fiktyvų hash, kad atsako laikas neatskleistų, ar naudotojas egzistuoja.
            _hash_password(password, b"0" * 16)
            return None
        candidate = _hash_password(password, bytes.fromhex(rec["salt"]))
        if hmac.compare_digest(candidate, rec["hash"]):
            return rec["role"]
        return None
