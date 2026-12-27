"""
MITRE ATT&CK aprėptis: detektoriaus paleidimo metu įrašytas katalogas (/data/attack_catalog.json)
sujungiamas su įspėjimų istorija. Taip matyti, kurios technikos turi taisyklę (`has_rule`) ir
kurios jau aptiktos (`detected`).
"""
from __future__ import annotations

import json
import os

ATTACK_CATALOG_PATH = os.getenv(
    "ATTACK_CATALOG_PATH",
    os.path.join(os.path.dirname(os.getenv("ANOMALY_DB_PATH", "/data/anomaly_history.json")),
                 "attack_catalog.json"),
)


def _load_catalog() -> dict:
    try:
        with open(ATTACK_CATALOG_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def coverage(seen_alert_types: set[str]) -> dict:
    """
    Vertinimo technikų rinkinio (`lab_technique_set`) aprėptis. Kol detektorius dar nepaleistas,
    katalogo failo nėra: grąžinama tuščia aprėptis su `available=False`.
    """
    cat = _load_catalog()
    catalog: dict[str, list[str]] = cat.get("catalog", {})
    techniques_meta: dict[str, dict] = cat.get("techniques", {})
    lab_set: list[str] = cat.get("lab_technique_set", [])
    if not lab_set:
        return {"available": False, "techniques": [], "by_tactic": {},
                "total": 0, "with_rule": 0, "detected": 0}

    rule_covered = {t for techs in catalog.values() for t in techs}
    seen_covered = {t for at in seen_alert_types for t in catalog.get(at, [])}

    rows = []
    for tech in lab_set:
        meta = techniques_meta.get(tech, {"name": tech, "tactic": "Unknown"})
        rows.append({
            "technique": tech,
            "name": meta.get("name", tech),
            "tactic": meta.get("tactic", "Unknown"),
            "has_rule": tech in rule_covered,
            "detected": tech in seen_covered,
        })

    by_tactic: dict[str, list[dict]] = {}
    for row in rows:
        by_tactic.setdefault(row["tactic"], []).append(row)

    return {
        "available": True,
        "techniques": rows,
        "by_tactic": by_tactic,
        "total": len(rows),
        "with_rule": sum(r["has_rule"] for r in rows),
        "detected": sum(r["detected"] for r in rows),
    }
