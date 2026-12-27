"""
Detektoriaus paleidimas virtualiu laikrodžiu per įkeltą rinkinį.

Naudojamas tas pats `Engine` kaip nuolatinės stebėsenos metu; skiriasi tik `now` (žingsniuoja per
rinkinio laikotarpį) ir selektoriai (apriboti `dataset` etikete). Kiekvieno ciklo
įspėjimai (prieš slopinimą ir po jo) rašomi į ticks.jsonl.
"""
from __future__ import annotations

import datetime
import json
import logging
import os
import subprocess
import time
from pathlib import Path

import common
from common import LokiClient, Selectors
from detector import Engine


def git_sha() -> str:
    if os.getenv("GIT_SHA"):
        return os.environ["GIT_SHA"]
    try:
        sha = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True,
                                      stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    dirty = subprocess.run(["git", "diff", "--quiet", "HEAD"], check=False,
                           stderr=subprocess.DEVNULL).returncode == 1
    return f"{sha}-dirty" if dirty else sha


class _ErrorCounter(logging.Handler):
    """Skaičiuoja detektoriaus klaidas, nes po nepavykusio tikrinimo detektorius dirba toliau."""

    def __init__(self) -> None:
        super().__init__(logging.ERROR)
        self.count = 0

    def emit(self, record: logging.LogRecord) -> None:
        self.count += 1


def _replay(engine: Engine, errors: _ErrorCounter, start: datetime.datetime, end: datetime.datetime,
            step: datetime.timedelta, run_dir: Path) -> tuple[Path, int]:
    """Vykdo aptikimo ciklus nuo `start` iki `end`. Grąžina (ticks.jsonl, ciklų skaičius)."""
    ticks_path = run_dir / "ticks.jsonl"
    # Kiekvienas paleidimas rašo į savo failą, nes uždarius terminalą ankstesnis vykdymas gali tęstis
    part = run_dir / f"ticks.jsonl.{time.time_ns()}.part"
    cycles = 0
    t = start + step
    with open(part, "w") as out:
        while t <= end:
            raw, new = engine.run_cycle(t)
            if errors.count:
                raise RuntimeError("Dalis tikrinimų neįvyko (klaida nurodyta aukščiau), todėl rezultatas būtų "
                                   "netikslus. Pakartokite komandą.")
            out.write(json.dumps({
                "t": t.isoformat(),
                "raw": [a.to_dict() for a in raw],
                "new": [a.to_dict() for a in new],
            }, ensure_ascii=False) + "\n")
            cycles += 1
            t += step
    # Galutinis vardas suteikiamas tik baigus, kad `score` neįvertintų nutrūkusio vykdymo rezultato
    part.replace(ticks_path)
    return ticks_path, cycles


def _detector_parameters() -> dict:
    return {
        "SSH_BRUTE_THRESHOLD": common.SSH_BRUTE_THRESHOLD,
        "LOG_SPIKE_MULTIPLIER": common.LOG_SPIKE_MULTIPLIER,
        "ALERT_COOLDOWN_SECONDS": common.ALERT_COOLDOWN_SECONDS,
        "BASELINE_WINDOW_HOURS": common.BASELINE_WINDOW_HOURS,
        "ML_TRAINING_MODE": common.ML_TRAINING_MODE,
        "ML_MAX_TRAINING_SAMPLES": common.ML_MAX_TRAINING_SAMPLES,
        "ENABLE_WINDOWS_RULES": common.ENABLE_WINDOWS_RULES,
        "ENABLE_LINUX_RULES": common.ENABLE_LINUX_RULES,
    }


def run(meta_path: Path, loki_url: str, run_dir: Path, step_seconds: int = 60,
        enable_ml: bool = False, ml_every: int = 5) -> Path:
    meta = json.loads(Path(meta_path).read_text())
    start = datetime.datetime.fromisoformat(meta["start"])
    end = datetime.datetime.fromisoformat(meta["end"])
    dataset = meta["dataset"]

    detector_log = logging.getLogger("anomaly-detector")
    detector_log.setLevel(logging.WARNING)
    errors = _ErrorCounter()
    detector_log.addHandler(errors)
    engine = Engine(
        LokiClient(loki_url),
        selectors=Selectors(extra_matchers=f'dataset="{dataset}"'),
        enable_ml=enable_ml,
        ml_every_n_cycles=ml_every,
        ml_state_dir=None,
    )

    run_dir.mkdir(parents=True, exist_ok=True)
    started = time.time()
    ticks_path, cycles = _replay(engine, errors, start, end, datetime.timedelta(seconds=step_seconds), run_dir)

    (run_dir / "run.json").write_text(json.dumps({
        "dataset": dataset,
        "dataset_hash": meta.get("dataset_hash"),
        "meta": str(meta_path),
        "loki_url": loki_url,
        "step_seconds": step_seconds,
        "cycles": cycles,
        "enable_ml": enable_ml,
        "ml_every_n_cycles": ml_every,
        "params": _detector_parameters(),
        "git_sha": git_sha(),
        "duration_seconds": round(time.time() - started, 1),
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }, indent=2))
    return ticks_path
