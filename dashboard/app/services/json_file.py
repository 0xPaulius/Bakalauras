"""
Būsenos failų rašymas JSON formatu.
"""
from __future__ import annotations

import json
import os


def _open_private(path: str, flags: int) -> int:
    return os.open(path, flags, 0o600)


def write_json(path: str | os.PathLike, payload: object) -> None:
    """
    Atominis rašymas (tmp + os.replace): nutrūkus procesui failas nelieka pusiau įrašytas.
    Failą skaito tik jo savininkas, nes būsenoje yra slaptažodžių maišos ir pokalbių kanalo adresas.
    """
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8", opener=_open_private) as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp_path, path)
