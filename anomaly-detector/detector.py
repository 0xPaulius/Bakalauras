#!/usr/bin/env python3
"""
Anomalijų detektorius: periodiškai skaito žurnalus iš Loki ir taiko tris aptikimo sluoksnius.

  - taisyklės: SSH slaptažodžių spėjimas, bandymai prisijungti neegzistuojančių naudotojų vardais,
    ugniasienės blokavimai (Windows ir Linux kompiuterių taisyklės: windows_rules.py, linux_rules.py);
  - statistinis: žurnalų kiekio šuolis ir klaidų dalis;
  - ML (Isolation Forest): kiekvieno įrenginio požymių nuokrypis; pagal numatytuosius nustatymus
      išjungtas (ENABLE_ML).

Visi tikrinimai priima `now`: nuolatinės stebėsenos metu tai sistemos laikrodžio laikas, o vertinant
(evaluation paketas) — virtualiojo laikrodžio, einančio per įrašytus žurnalus, laikas.

Autorius: Paulius Turauskas
Bakalauro darbas: Centralizuota žurnalų analizės ir anomalijų
                 aptikimo sistema mažoms įmonėms
"""

import datetime
import json
import os
import re
import signal
import sys
import time
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import replace

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest

import attack_catalog
from common import (
    ALERT_COOLDOWN_SECONDS,
    ANOMALY_DB_PATH,
    BASELINE_WINDOW_HOURS,
    CHECK_INTERVAL,
    DATA_DIR,
    ENABLE_LINUX_RULES,
    ENABLE_ML,
    ENABLE_WINDOWS_RULES,
    LOG_SPIKE_MULTIPLIER,
    LOKI_URL,
    ML_EVERY_N_CYCLES,
    ML_MAX_TRAINING_SAMPLES,
    ML_TRAINING_MODE,
    SAMPLE_LINE_LIMIT,
    SSH_BRUTE_THRESHOLD,
    Alert,
    LokiClient,
    LokiError,
    Selectors,
    logger,
    utcnow,
)
from linux_rules import LinuxEndpointRuleDetector
from windows_rules import WindowsRuleDetector

_ERROR_MATCHER = 'severity=~"err|crit|alert|emerg|error"'
# Pirmas IPv4 eilutėje (kaip re.search); eilutės be IP neskaičiuojamos.
_IP_EXTRACT = r'| regexp `(?P<ip>\d+\.\d+\.\d+\.\d+)` | ip != ""'


# sshd adresą (IPv4 arba IPv6) rašo po naudotojo vardo, o vardą pasirenka besijungiantis asmuo. Varde
# gali būti ir tekstas „from 10.0.0.1“, todėl galioja tik adresas eilutės gale. Skaitomos tik žinutės,
# kurios prasideda nesėkmingu slaptažodžiu arba nežinomu vardu: kitų gale gali būti kliento parašytas
# tekstas, pvz., atsijungimo priežastis arba sertifikato ID.
_SSH_SOURCE_RE = re.compile(
    r"(?:\S+ \S+ \S+ [^\s:]+: *)?(?:message repeated \d+ times: \[ *)?"
    r"(?P<head>(?:Failed (?:password|none|keyboard-interactive\S*)|Invalid user) .*)"
    r"\bfrom (?P<ip>\d+\.\d+\.\d+\.\d+|[0-9A-Fa-f]*:[0-9A-Fa-f:.]+(?:%[\w.-]+)?)"
    r"(?: port \d+)?(?: ssh2)?\]?\s*$")
_INVALID_USER_RE = re.compile(r"(?i)\binvalid user (.*\S)")


class RuleBasedDetector:
    """Syslog įrašų (job="syslog") taisyklės."""

    def __init__(self, loki: LokiClient, selectors: Selectors | None = None):
        self.loki = loki
        self.sel = selectors or Selectors()

    def _failed_logins(
        self, line_filter: str, window_minutes: int, now: datetime.datetime
    ) -> list[tuple[re.Match, dict]]:
        """Nesėkmingų SSH prisijungimų įrašai per laiko langą su atpažintu šaltinio adresu."""
        entries = self.loki.query_range(
            f"{self.sel.syslog} {line_filter}",
            start=now - datetime.timedelta(minutes=window_minutes),
            end=now,
        )
        matches = ((_SSH_SOURCE_RE.match(entry["line"]), entry) for entry in entries)
        return [(match, entry) for match, entry in matches if match]

    def check_ssh_bruteforce(
        self, window_minutes: int = 5, now: datetime.datetime | None = None
    ) -> list[Alert]:
        """Bent SSH_BRUTE_THRESHOLD nesėkmingų SSH prisijungimų iš to paties IP per laiko langą."""
        now = now or utcnow()
        entries_by_ip: dict[str, list[dict]] = defaultdict(list)
        for match, entry in self._failed_logins('|= "Failed password"', window_minutes, now):
            entries_by_ip[match["ip"]].append(entry)

        alerts = []
        for ip, entries in entries_by_ip.items():
            count = len(entries)
            if count < SSH_BRUTE_THRESHOLD:
                continue
            hosts = sorted({entry["labels"].get("host", "unknown") for entry in entries})
            alerts.append(Alert(
                timestamp=now.isoformat(),
                severity="high" if count >= SSH_BRUTE_THRESHOLD * 3 else "medium",
                detection_method="rule",
                alert_type="ssh_bruteforce",
                description=(
                    f"SSH brute-force aptiktas: {count} nesėkmingų bandymų "
                    f"per {window_minutes} min iš IP {ip}"
                ),
                source_ip=ip,
                source_host=", ".join(hosts),
                details={
                    "failed_attempts": count,
                    "window_minutes": window_minutes,
                    "threshold": SSH_BRUTE_THRESHOLD,
                    "target_hosts": hosts,
                },
                sample_lines=[entry["line"] for entry in entries[:SAMPLE_LINE_LIMIT]],
            ))
        return alerts

    def check_unauthorized_access(
        self, window_minutes: int = 5, now: datetime.datetime | None = None
    ) -> list[Alert]:
        """Bent 3 skirtingi neegzistuojančių naudotojų vardai iš to paties IP per laiko langą."""
        now = now or utcnow()
        attempts_by_ip: dict[str, list[tuple[str, str]]] = defaultdict(list)   # (vardas, eilutė)
        # OpenSSH rašo abi formas: „Invalid user X from IP“ ir
        # „Failed password for invalid user X from IP“, todėl raidžių dydis ignoruojamas.
        for match, entry in self._failed_logins('|~ "(?i)invalid user"', window_minutes, now):
            user = _INVALID_USER_RE.search(match["head"])
            if user:
                attempts_by_ip[match["ip"]].append((user[1], entry["line"]))

        alerts = []
        for ip, attempts in attempts_by_ip.items():
            # Skaičiuojami skirtingi vardai: kartojamas tas pats vardas yra slaptažodžio spėjimas, ne skenavimas.
            users = sorted({user for user, _ in attempts})
            if len(users) < 3:
                continue
            alerts.append(Alert(
                timestamp=now.isoformat(),
                severity="high",
                detection_method="rule",
                alert_type="invalid_user_scan",
                description=(
                    f"Vartotojų skenavimas aptiktas: {len(users)} skirtingi "
                    f"vartotojų vardai iš IP {ip}"
                ),
                source_ip=ip,
                details={
                    "usernames_tried": users,
                    "unique_username_count": len(users),
                    "attempt_count": len(attempts),
                },
                sample_lines=[line for _, line in attempts[:SAMPLE_LINE_LIMIT]],
            ))
        return alerts

    def check_firewall_events(
        self, window_minutes: int = 5, now: datetime.datetime | None = None
    ) -> list[Alert]:
        """Daugiau kaip 50 ugniasienės blokavimų visoje sistemoje per laiko langą."""
        alerts = []
        now = now or utcnow()
        start = now - datetime.timedelta(minutes=window_minutes)
        selector = f'{self.sel.syslog} |~ "DROP|REJECT|blocked"'

        blocked = int(self.loki.count(
            f"sum(count_over_time({selector} [{window_minutes}m]))", at=now))

        if blocked > 50:
            samples = self.loki.query_range(selector, start=start, end=now, limit=SAMPLE_LINE_LIMIT)
            alerts.append(Alert(
                timestamp=now.isoformat(),
                severity="medium",
                detection_method="rule",
                alert_type="firewall_spike",
                description=(
                    f"Neįprastai daug ugniasienės blokavimų: "
                    f"{blocked} per {window_minutes} min"
                ),
                details={"blocked_count": blocked},
                sample_lines=[e["line"] for e in samples],
            ))

        return alerts


class StatisticalDetector:
    """Syslog srauto kiekio nuokrypis nuo ankstesnių matavimų (baseline) ir klaidų dalis."""

    def __init__(self, loki: LokiClient, selectors: Selectors | None = None):
        self.loki = loki
        self.sel = selectors or Selectors()
        # (laiko žyma, reikšmė)
        self.baseline_history: deque[tuple[float, float]] = deque()
        self.baseline_window_hours = BASELINE_WINDOW_HOURS
        # Kiek istorijos (laiku) reikia prieš vertinant šuolį. Gretimų ciklų 5 min langai
        # beveik sutampa, tad kelių minučių istorijos std per mažas ir paprastas svyravimas
        # atrodo kaip šuolis (CHECK_INTERVAL=5 -> 5 įrašai = 25 s).
        self.baseline_warmup_hours = 1.0

    def _update_baseline(self, now: datetime.datetime, current_value: float):
        self.baseline_history.append((now.timestamp(), current_value))
        cutoff = now.timestamp() - self.baseline_window_hours * 3600
        while self.baseline_history and self.baseline_history[0][0] < cutoff:
            self.baseline_history.popleft()

    def _count(self, selector: str, window_minutes: int, now: datetime.datetime) -> float:
        return self.loki.count(f"sum(count_over_time({selector}[{window_minutes}m]))", at=now)

    def _baseline_ready(self, now: datetime.datetime, current_count: float) -> bool:
        """Ar sukaupta pakankamai matavimų, kad dabartinį kiekį būtų galima vertinti."""
        # Jei istorijos langas trumpesnis už baseline_warmup_hours, pakanka, kad jis būtų užpildytas.
        warmup_s = min(self.baseline_warmup_hours, self.baseline_window_hours) * 3600
        span_s = now.timestamp() - self.baseline_history[0][0] if self.baseline_history else 0.0
        if len(self.baseline_history) >= 5 and span_s >= warmup_s:
            return True
        logger.info(
            f"Renkamas baseline: matavimų {len(self.baseline_history)}, "
            f"{span_s / 60:.0f}/{warmup_s / 60:.0f} min (dabartinis kiekis: {current_count:.0f})"
        )
        return False

    def check_log_volume_spike(
        self, window_minutes: int = 5, now: datetime.datetime | None = None
    ) -> list[Alert]:
        """Dabartinis įrašų skaičius viršija ankstesnių vidurkį daugiau kaip LOG_SPIKE_MULTIPLIER sigmų."""
        alerts = []
        now = now or utcnow()
        start = now - datetime.timedelta(minutes=window_minutes)
        stream = self.sel.syslog

        current_count = self._count(stream, window_minutes, now)
        if not self._baseline_ready(now, current_count):
            self._update_baseline(now, current_count)
            return alerts

        arr = np.array([value for _, value in self.baseline_history])
        mean = np.mean(arr)
        std = np.std(arr)

        if std > 0 and mean > 0:
            z_score = (current_count - mean) / std

            if z_score > LOG_SPIKE_MULTIPLIER:
                severity = "critical" if z_score > 5 else "high" if z_score > 4 else "medium"
                samples = self.loki.query_range(
                    stream, start=start, end=now, limit=SAMPLE_LINE_LIMIT)
                alerts.append(Alert(
                    timestamp=now.isoformat(),
                    severity=severity,
                    detection_method="statistical",
                    alert_type="log_volume_spike",
                    description=(
                        f"Logų kiekio šuolis aptiktas: {current_count:.0f} logų "
                        f"(vidurkis: {mean:.0f}, z-score: {z_score:.2f})"
                    ),
                    details={
                        "current_count": current_count,
                        "baseline_mean": round(mean, 2),
                        "baseline_std": round(std, 2),
                        "z_score": round(z_score, 2),
                        "multiplier_threshold": LOG_SPIKE_MULTIPLIER,
                        "baseline_window_hours": self.baseline_window_hours,
                    },
                    sample_lines=[e["line"] for e in samples],
                ))

        # Atnaujinama po tikrinimo, kad current_count nebūtų lyginamas pats su savimi.
        self._update_baseline(now, current_count)
        return alerts

    def check_error_rate(
        self, window_minutes: int = 5, now: datetime.datetime | None = None
    ) -> list[Alert]:
        """Daugiau kaip 30 % syslog įrašų yra klaidos (job="errors"), kai įrašų per langą daugiau kaip 10."""
        alerts = []
        now = now or utcnow()
        start = now - datetime.timedelta(minutes=window_minutes)

        total = int(self._count(self.sel.syslog, window_minutes, now))
        errors = int(self._count(self.sel.errors, window_minutes, now))

        if total > 10:
            error_rate = errors / total
            if error_rate > 0.3:
                error_lines = self.loki.query_range(
                    self.sel.errors, start=start, end=now, limit=SAMPLE_LINE_LIMIT)
                alerts.append(Alert(
                    timestamp=now.isoformat(),
                    severity="high",
                    detection_method="statistical",
                    alert_type="high_error_rate",
                    description=(
                        f"Aukštas klaidų lygis: {error_rate:.1%} "
                        f"({errors}/{total} per {window_minutes} min)"
                    ),
                    details={
                        "error_count": errors,
                        "total_count": total,
                        "error_rate": round(error_rate, 4),
                    },
                    sample_lines=[e["line"] for e in error_lines],
                ))

        return alerts


class MLDetector:
    """Isolation Forest pagal kiekvieno įrenginio syslog srauto požymius."""

    def __init__(
        self,
        loki: LokiClient,
        selectors: Selectors | None = None,
        state_dir: str | None = DATA_DIR,
    ):
        self.loki = loki
        self.sel = selectors or Selectors()
        self.model = IsolationForest(
            contamination=0.05,
            random_state=42,
            n_estimators=100,
        )
        self.is_trained = False
        self.training_data: deque[list[float]] = deque(maxlen=ML_MAX_TRAINING_SAMPLES)
        self.min_training_samples = 20
        self.training_mode = ML_TRAINING_MODE
        self.frozen = False
        # state_dir=None — modelis nesaugomas diske (vertinimo režimas, kad neperrašytų gyvo modelio).
        self.model_path = os.path.join(state_dir, "model.pkl") if state_dir else None
        self.training_data_path = os.path.join(state_dir, "training_data.pkl") if state_dir else None
        self._load_model()

    def _load_model(self):
        if self.training_data_path and os.path.exists(self.training_data_path):
            try:
                loaded = joblib.load(self.training_data_path)
                self.training_data = deque(loaded, maxlen=self.training_data.maxlen)
                logger.info(f"Iš disko įkelta treniravimo įrašų: {len(self.training_data)}")
            except Exception as e:
                logger.warning(f"Treniravimo duomenų įkėlimo klaida: {e}")

        if self.model_path and os.path.exists(self.model_path):
            try:
                self.model = joblib.load(self.model_path)
                self.is_trained = True
                logger.info("ML modelis įkeltas iš disko")
            except Exception as e:
                logger.warning(f"Modelio įkėlimo klaida: {e}")

        self.frozen = (self.training_mode == "frozen" and self.is_trained
                       and len(self.training_data) >= self.training_data.maxlen)

    def _save_model(self):
        if not (self.model_path and self.training_data_path):
            return
        try:
            joblib.dump(self.model, self.model_path)
            # joblib gali serializuoti ir deque, bet list — portatyvesnis tarp versijų.
            joblib.dump(list(self.training_data), self.training_data_path)
        except Exception as e:
            logger.warning(f"Modelio išsaugojimo klaida: {e}")

    def _metric_features(
        self, now: datetime.datetime, window_minutes: int
    ) -> dict[str, list[float]]:
        """
        Kiekvieno įrenginio požymiai: [įrašų skaičius, skirtingų programų skaičius, klaidų dalis,
        skirtingų IP skaičius, vidutinis eilutės ilgis baitais].
        """
        w = f"[{window_minutes}m]"
        sel = self.sel.syslog
        counts = self.loki.by_label(f"sum by (host) (count_over_time({sel}{w}))", "host", now)
        if not counts:
            return {}
        errors = self.loki.by_label(
            f"sum by (host) (count_over_time({self.sel.stream('syslog', _ERROR_MATCHER)}{w}))",
            "host", now)
        programs = self.loki.by_label(
            f"count by (host) (sum by (host, program) (count_over_time({sel}{w})))", "host", now)
        ips = self.loki.by_label(
            f"count by (host) (sum by (host, ip) (count_over_time({sel} {_IP_EXTRACT} {w})))",
            "host", now)
        size = self.loki.by_label(f"sum by (host) (bytes_over_time({sel}{w}))", "host", now)

        return {
            host: [
                count,
                programs.get(host, 0.0),
                errors.get(host, 0.0) / count,
                ips.get(host, 0.0),
                size.get(host, 0.0) / count,
            ]
            for host, count in counts.items() if count > 0
        }

    def _needed_samples(self) -> int:
        """Kiek pavyzdžių reikia, kad modelis būtų mokomas."""
        return self.training_data.maxlen if self.training_mode == "frozen" else self.min_training_samples

    def _train(self, host_features: dict[str, list[float]]) -> bool:
        """Moko modelį pagal ML_TRAINING_MODE. Grąžina False, jei mokymas nepavyko."""
        if self.frozen:
            return True
        self.training_data.extend(host_features.values())
        if len(self.training_data) < self._needed_samples():
            return True
        try:
            self.model.fit(np.array(list(self.training_data)))
            self.is_trained = True
            self._save_model()
        except Exception as e:
            logger.warning(f"ML modelio treniravimo klaida: {e}")
            return False
        if self.training_mode == "frozen":
            self.frozen = True
            logger.info(f"ML modelis užfiksuotas ({len(self.training_data)} pavyzdžių)")
        return True

    def _classify(
        self, host: str, features: list[float], now: datetime.datetime
    ) -> Alert | None:
        """Įspėjimas, jei modelis įrenginio požymius laiko anomalija."""
        sample = np.array([features])
        prediction = self.model.predict(sample)
        score = self.model.score_samples(sample)[0]
        if prediction[0] != -1:
            return None
        return Alert(
            timestamp=now.isoformat(),
            severity="high" if score < -0.7 else "medium",
            detection_method="ml",
            alert_type="ml_anomaly",
            description=f"ML anomalija aptikta host '{host}': score={score:.3f}",
            source_host=host,
            details={
                "anomaly_score": round(score, 4),
                "features": {
                    "log_count": features[0],
                    "unique_programs": features[1],
                    "error_rate": round(features[2], 4),
                    "unique_ips": features[3],
                    "avg_msg_length": round(features[4], 2),
                },
                "training_samples": len(self.training_data),
            },
        )

    def detect(
        self, window_minutes: int = 10, now: datetime.datetime | None = None
    ) -> list[Alert]:
        """
        Kol modelis neužfiksuotas (`frozen`), dabartiniai požymiai pirma įtraukiami į mokymo imtį,
        tik tada klasifikuojami.
        """
        now = now or utcnow()
        host_features = self._metric_features(now, window_minutes)
        if not host_features or not self._train(host_features):
            return []

        if not self.is_trained:
            logger.info(
                f"ML modelis renka duomenis: "
                f"{len(self.training_data)}/{self._needed_samples()}"
            )
            return []

        alerts = []
        for host, features in host_features.items():
            try:
                alert = self._classify(host, features, now)
            except Exception as e:
                logger.warning(f"ML klasifikavimo klaida '{host}': {e}")
                continue
            if alert:
                alerts.append(alert)
        return alerts


class Engine:
    """
    Vienas aptikimo ciklas, bendras nuolatinei stebėsenai ir vertinimui: visi detektoriai ir
    pasikartojančių įspėjimų slopinimas.
    """

    def __init__(
        self,
        loki: LokiClient,
        selectors: Selectors | None = None,
        enable_ml: bool = ENABLE_ML,
        ml_every_n_cycles: int = ML_EVERY_N_CYCLES,
        ml_state_dir: str | None = DATA_DIR,
        cooldown_seconds: int = ALERT_COOLDOWN_SECONDS,
        enable_windows: bool = ENABLE_WINDOWS_RULES,
        enable_linux: bool = ENABLE_LINUX_RULES,
    ):
        self.rule_detector = RuleBasedDetector(loki, selectors)
        self.stat_detector = StatisticalDetector(loki, selectors)
        self.windows_detector = WindowsRuleDetector(loki, selectors) if enable_windows else None
        self.linux_detector = LinuxEndpointRuleDetector(loki, selectors) if enable_linux else None
        self.ml_detector = (
            MLDetector(loki, selectors=selectors, state_dir=ml_state_dir) if enable_ml else None
        )
        self.ml_every_n_cycles = max(1, ml_every_n_cycles)
        self.cooldown_seconds = cooldown_seconds
        self.iteration = 0
        # įspėjimo raktas -> paskutinio nenuslopinto tokio įspėjimo laikas
        self._cooldown: dict[str, float] = {}

    def _checks(self) -> list[Callable[..., list[Alert]]]:
        """Šio ciklo tikrinimai jų vykdymo tvarka."""
        checks: list[Callable[..., list[Alert]]] = [
            self.rule_detector.check_ssh_bruteforce,
            self.rule_detector.check_unauthorized_access,
            self.rule_detector.check_firewall_events,
        ]
        if self.windows_detector is not None:
            checks.append(self.windows_detector.check)
        if self.linux_detector is not None:
            checks.append(self.linux_detector.check)
        checks += [self.stat_detector.check_log_volume_spike, self.stat_detector.check_error_rate]
        if self.ml_detector is not None and self.iteration % self.ml_every_n_cycles == 0:
            checks.append(self.ml_detector.detect)
        return checks

    def detect(self, now: datetime.datetime) -> list[Alert]:
        """Paleidžia visus detektorius vienam laiko momentui (be slopinimo). Vieno klaida kitų nestabdo."""
        alerts: list[Alert] = []
        for check in self._checks():
            try:
                alerts.extend(check(now=now))
            except LokiError as e:
                logger.error(f"Praleistas tikrinimas {check.__qualname__}: {e}")
            except Exception as e:
                logger.error(f"Tikrinimo klaida ({check.__qualname__}): {e}", exc_info=True)

        for alert in alerts:
            if not alert.attack_techniques:
                alert.attack_techniques = attack_catalog.techniques_for(alert.alert_type)
        return alerts

    def apply_cooldown(
        self, alerts: list[Alert], now: datetime.datetime
    ) -> tuple[list[Alert], int]:
        """Grąžina (nauji įspėjimai, nuslopintų pasikartojimų skaičius)."""
        now_ts = now.timestamp()
        self._cooldown = {key: seen for key, seen in self._cooldown.items()
                          if now_ts - seen < self.cooldown_seconds}
        new_alerts = []
        suppressed = 0
        for alert in alerts:
            # details["key"] — vieno įvykio tapatybė (paskyra, komanda...): skirtingi to paties
            # tipo įvykiai tame pačiame host'e neturi vienas kito nuslopinti.
            key = (f"{alert.alert_type}:{alert.source_ip}:{alert.source_host}:"
                   f"{alert.details.get('key', '')}")
            if key in self._cooldown:
                suppressed += 1
            else:
                self._cooldown[key] = now_ts
                new_alerts.append(alert)
        return new_alerts, suppressed

    def run_cycle(self, now: datetime.datetime) -> tuple[list[Alert], list[Alert]]:
        """Grąžina (visi aptikti įspėjimai, po slopinimo likę įspėjimai)."""
        self.iteration += 1
        raw_alerts = self.detect(now)
        new_alerts, suppressed = self.apply_cooldown(raw_alerts, now)
        if suppressed:
            logger.info(f"Nuslopinta pasikartojančių įspėjimų: {suppressed} "
                        f"(slopinimo trukmė {self.cooldown_seconds} s)")
        return raw_alerts, new_alerts


# Eilučių ilgį, naudotojų ir įrenginių vardus parenka žurnalo siuntėjas: be ribų vienas suklastotas
# įspėjimas istorijoje užimtų dešimtis megabaitų.
_MAX_SAMPLE_BYTES = 65_536   # visoms vieno įspėjimo žurnalo eilutėms kartu
_MAX_FIELD_BYTES = 16_384    # kiekvienam kitam laukui
_CUT_MARK = "[…]"            # be žodžių, nes sąsaja yra dviejų kalbų


def _file_size(text: str) -> int:
    """Kiek baitų tekstas užima istorijos faile: pavyzdžiui, valdymo simbolis ten rašomas šešiais ženklais."""
    return len(json.dumps(text, ensure_ascii=False).encode("utf-8", "replace"))


def _cut_text(text: str, limit: int) -> str:
    kept = text
    while (size := _file_size(kept)) > limit:
        kept = kept[:len(kept) * limit // size]
    return text if kept == text else f"{kept} {_CUT_MARK}"


def _cut_names(names: list[str], limit: int) -> list[str]:
    """Vardai, telpantys į `limit` baitų. Pats vardas nekarpomas, kad nevirstų kito įrenginio vardu."""
    kept: list[str] = []
    for name in sorted(names, key=_file_size):   # trumpiausi pirmi, kad ilgi suklastoti vardai neišstumtų tikrų
        limit -= _file_size(name)
        if limit < 0:
            return [*sorted(kept), _CUT_MARK]
        kept.append(name)
    return names


def _shortened(alert: Alert) -> Alert:
    """Įspėjimo kopija istorijai: per ilgi tekstai nukirpti. Vertinimo duomenų įspėjimų šios ribos nekeičia."""
    def cut(value):
        if isinstance(value, str):
            return _cut_text(value, _MAX_FIELD_BYTES)
        return _cut_names(value, _MAX_FIELD_BYTES) if isinstance(value, list) else value

    lines = alert.sample_lines
    if sum(map(_file_size, lines)) > _MAX_SAMPLE_BYTES:
        lines = [_cut_text(line, _MAX_SAMPLE_BYTES // len(lines)) for line in lines]
    return replace(
        alert,
        description=cut(alert.description),
        source_ip=cut(alert.source_ip),
        source_host=", ".join(cut(alert.source_host.split(", "))),
        details={key: cut(value) for key, value in alert.details.items()},
        sample_lines=lines,
    )


class AlertHistory:
    """Įrašo įspėjimus vietoje. Pranešimus į pokalbių kanalą siunčia skydelis."""

    def __init__(self):
        self.unsaved: list[Alert] = []   # neįrašyti (pvz., pilnas diskas): bandoma kitą ciklą

    def record(self, alerts: list[Alert]):
        alerts = [_shortened(alert) for alert in alerts]
        for alert in alerts:
            logger.warning("[%s] %s: %s", alert.severity.upper(), alert.alert_type, alert.description)
        self.save_history(self.unsaved + alerts)

    def save_history(self, alerts: list[Alert]):
        """Rašo atomiškai (temp + os.replace), kad SIGKILL ar disko trūkumas nesugadintų failo."""
        try:
            history = self._load_history() + [alert.to_dict() for alert in alerts]
            os.makedirs(os.path.dirname(ANOMALY_DB_PATH), exist_ok=True)
            tmp_path = f"{ANOMALY_DB_PATH}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(history[-1000:], f, indent=2, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, ANOMALY_DB_PATH)
            self.unsaved = []
        except (OSError, ValueError) as e:
            self.unsaved = alerts[-1000:] if isinstance(e, OSError) else []
            logger.error(f"Istorijos rašymo klaida: {e}")

    @staticmethod
    def _load_history() -> list[dict]:
        """Ankstesni įspėjimai. Sugadintas failas pervadinamas, kad jo neperrašytų nauji įspėjimai."""
        if not os.path.exists(ANOMALY_DB_PATH):
            return []
        try:
            with open(ANOMALY_DB_PATH, encoding="utf-8") as f:
                history = json.load(f)
            if not isinstance(history, list):
                raise ValueError("faile ne sąrašas")
            return history
        except ValueError as e:
            damaged = f"{ANOMALY_DB_PATH}.sugadintas"
            os.replace(ANOMALY_DB_PATH, damaged)
            logger.error(f"Įspėjimų istorija sugadinta ({e}), failas pervadintas į {damaged}")
            return []


def _log_settings():
    logger.info("=" * 60)
    logger.info("Anomalijų aptikimo sistema paleista")
    logger.info(f"Loki URL: {LOKI_URL}")
    logger.info(f"Tikrinimo intervalas: {CHECK_INTERVAL}s")
    logger.info(f"SSH brute-force slenkstis: {SSH_BRUTE_THRESHOLD}")
    logger.info(f"Log spike daugiklis: {LOG_SPIKE_MULTIPLIER}")
    logger.info(f"ML sluoksnis: {'įjungtas' if ENABLE_ML else 'išjungtas'}")
    logger.info("=" * 60)


def _wait_for_loki(loki: LokiClient, max_wait: int = 300):
    logger.info("Laukiama, kol Loki bus pasiruošęs...")
    waited = 0
    while not loki.is_ready():
        if waited >= max_wait:
            logger.error(f"Loki nepasiekiamas po {max_wait}s. Stabdoma.")
            sys.exit(1)
        time.sleep(5)
        waited += 5
    logger.info("Loki pasiruošęs!")


def _write_attack_catalog():
    """ATT&CK katalogą įrašome į /data, kad dashboard galėtų parodyti aprėptį."""
    try:
        with open(os.path.join(DATA_DIR, "attack_catalog.json"), "w") as f:
            json.dump({"catalog": attack_catalog.CATALOG, "techniques": attack_catalog.TECHNIQUES,
                       "lab_technique_set": attack_catalog.LAB_TECHNIQUE_SET}, f, ensure_ascii=False)
    except OSError as e:
        logger.warning(f"Nepavyko įrašyti attack_catalog.json: {e}")


def _touch_heartbeat():
    """Heartbeat failas healthcheck'ui ir dashboard'o būklės skydeliui (bendras /data volume)."""
    try:
        with open(os.path.join(DATA_DIR, "detector.alive"), "w"):
            pass
    except OSError:
        pass


def main():
    _log_settings()
    loki = LokiClient(LOKI_URL)
    _wait_for_loki(loki)

    engine = Engine(loki)
    history = AlertHistory()
    _write_attack_catalog()

    shutdown_requested = False

    def _handle_shutdown(signum, frame):
        nonlocal shutdown_requested
        shutdown_requested = True
        logger.info("SIGTERM/SIGINT gautas, stabdoma...")

    signal.signal(signal.SIGTERM, _handle_shutdown)
    signal.signal(signal.SIGINT, _handle_shutdown)

    while not shutdown_requested:
        logger.info(f"--- Tikrinimo ciklas #{engine.iteration + 1} ---")
        _touch_heartbeat()
        all_alerts, new_alerts = engine.run_cycle(utcnow())

        if new_alerts or history.unsaved:
            history.record(new_alerts)
        elif not all_alerts:
            logger.info("Anomalijų neaptikta.")

        # Interruptible sleep — leidžia greitai reaguoti į SIGTERM
        for _ in range(CHECK_INTERVAL):
            if shutdown_requested:
                break
            time.sleep(1)

    logger.info("Anomalijų aptikimo sistema sustabdyta.")


if __name__ == "__main__":
    main()
