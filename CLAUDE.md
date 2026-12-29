# Log Analysis System

Centralized log analysis and anomaly detection for small organizations (bachelor's thesis project).

Branches:
- `main` is the system for real use. It shows only received logs: never add generated traffic or demo devices (`test_system_does_not_generate_logs` checks this).
- `recenzentui` holds the version described in the thesis and a local demo with simulated devices (`gynimas/`). Do not merge `main` into it: that would delete the demo.

## Stack
Network devices and Linux PCs send syslog to syslog-ng 4.13, which writes files. Grafana Alloy 1.23 reads the files into Loki 3.7. Windows PCs run an Alloy agent that pushes to `alloy-gateway` over mTLS. Grafana 13.4, the Python 3.15 detector and the FastAPI dashboard read Loki. Everything runs in Docker Compose on a Linux host.

## Structure
```
docker-compose.yml            base services; profiles: anomaly, endpoints (alloy-gateway), eval (loki-eval, evaluator)
docker-compose.prod.yml       production override: HTTPS, 60 s cycle, no default passwords; on through COMPOSE_FILE in .env
setup-collector.sh            production install: .env secrets, certificates, TLS 6514, endpoint bundles, start
setup-host-syslog-ng.sh       makes this host send its own journal and a status record every minute
config/                       syslog-ng, Alloy, Loki and Grafana configuration (bind-mounted)
anomaly-detector/
  detector.py                 Engine.run_cycle(now): all detection layers
  common.py                   Alert, LokiClient, Selectors, configuration constants
  windows_rules.py            Windows Event Log and Sysmon rules
  linux_rules.py              auditd rules
  attack_catalog.py           alert type to MITRE ATT&CK techniques (the single source)
  evaluation/                 offline evaluation with public datasets
dashboard/app/
  main.py, dependencies.py    FastAPI app, dependency injection, auth guards
  routers/, services/         REST API and SSE stream, Loki queries, alerts, users, notifications
  static/                     UI: ES modules without a build step, i18n.js (LT/EN), theme.css
onboarding/                   endpoint installers that gen-certs.sh packs into the bundles
tools/                        gen-certs.sh, measure_resources.sh, build_otrf_manifest.py
lab/                          thesis lab: VM provisioning, attack and benign runners, export
docs/                         guides in Lithuanian: diegimas.md (install, upkeep), vertinimas.md (evaluation)
```

## Commands
- `./setup-collector.sh <ip>`: production install, safe to repeat. Afterwards plain `docker compose` commands use the production override.
- `docker compose --profile anomaly up -d`: trial mode over HTTP (default password, detector every 5 s).
- `docker compose up -d --build dashboard`: apply dashboard changes (the code is in the image).
- `docker compose restart anomaly-detector`: apply detector changes (the code is bind-mounted).
- `docker compose restart syslog-ng alloy grafana`: apply configuration edits (`up -d` does not notice them).
- `docker compose exec dashboard python -m app.manage_users list|add|passwd|delete`: dashboard users.
- `tools/gen-certs.sh bundle <ip> [name]` or `revoke <name>`, then `docker compose restart alloy-gateway`: endpoint bundles and certificates.
- `docker compose --profile eval run --rm evaluator fetch|ingest|run|score|report`: offline evaluation.
- Ad-hoc LogQL (Loki has no host port): `docker exec dashboard python -c 'import httpx,sys; print(httpx.get("http://loki:3100/loki/api/v1/query", params={"query": sys.argv[1]}).text)' '<LogQL>'`

### Tests
The runtime images contain no pytest, so use local environments. Node.js is needed for the frontend logic tests, otherwise they are skipped.
- Once: `cd anomaly-detector && uv venv --python 3.15 && uv pip install -r requirements-eval.txt`; `cd dashboard && uv venv --python 3.15 && uv pip install -r requirements.txt pytest`
- `.venv/bin/python -m pytest tests/ -q` in `anomaly-detector/` and in `dashboard/`
- `uvx ruff check .`

## Ports
- 514 TCP/UDP and 1514 TCP: syslog. 6514 TCP: syslog over TLS (needs `config/syslog-ng/conf.d/tls.conf`).
- 3500 TCP: Windows agents (HTTPS with pinned client certificates).
- 8080: dashboard. 3000: Grafana. HTTPS in production mode.
- Loki (3100) has no authentication and is reachable only inside the Docker network.

## Conventions
- Python: type hints, dataclasses, f-strings, docstrings. Comments and all UI and server texts are in Lithuanian.
- Every server text shown in the UI needs an English entry in `i18n.js`, and every `data-i18n` key needs both languages. Tests check this.
- UI texts say „naudotojas“, not „vartotojas“. No decorative arrows, dots between words or pulsing indicators (`test_frontend_static.py`).
- No inline scripts or handlers in the HTML. Page modules get functions of `main.js` through `init(ctx)` and never import it.

## Architecture decisions
- The Alloy pattern, the detector and the dashboard parse the syslog-ng template `${R_ISODATE} ${HOST} ${FACILITY}.${LEVEL} ${PROGRAM}[${PID}]: ${MESSAGE}`. Change them together. The time is the receive time, because RFC 3164 stamps carry no time zone.
- syslog-ng flags are deliberate: `no-multi-line` stops a line break in a message from forging a second record, `syslog-protocol` parses RFC 5424, `no-piggyback-errors` keeps malformed messages under their own host.
- The live detector and the evaluation run the same `Engine.run_cycle(now)`, live with the wall clock, offline with a virtual clock.
- Counts come from Loki metric queries. Rules that read lines filter by event ID or record type in LogQL, because a response over the 5000-line cap is an arbitrary subset.
- Log lines are attacker-controlled. Keep every pattern anchored or bounded and time a new one on a hostile 64 KB line. The SSH rules take the address only from the end of the sshd line, because the user name before it may contain anything.
- Cooldown key: `type:ip:host:details.key`. Per-event rules put the event identity into `details.key`, so different events on one host are not muted.
- The detector sends nothing itself. For the dashboard it writes `/data/anomaly_history.json` (atomically), `/data/attack_catalog.json` (at start) and the heartbeat `/data/detector.alive`. The dashboard reads them and is the only sender of notifications. A notification can repeat after an interrupted batch.
- `alloy-gateway` accepts only the client certificates listed in `certs/server/clients.pem` and reads the list at start. Containers see `certs/server/`, never the CA key.
- Linux PCs need no agent: `onboarding/linux/setup.sh` sets up rsyslog and the auditd syslog plugin over TLS, so their records arrive as `job="syslog"`.
- The device map consists of this server and the hosts found in Loki `host` labels during the last hour. Bare IP addresses are left out. A device is active when it sent logs in the last 5 minutes. The real host name of this server is not shown.
- The device page reads a status record (`bakalauras-status.sh`: CPU, memory, disk, programs) that arrives as an ordinary log line, so `host_status.py` validates it strictly.
- Dashboard users are stored in `/state/users.json` (scrypt). Tokens are signed, expire and are checked against the user list on every request. `/api/stream` takes a one-time key, because access logs record URLs.
- SSE sends an event only when its data changes. Charts, the raw log table and the device page refresh on these events at most every 10 s (`throttle.js`).
- The IsolationForest layer is off in the live loop (`ENABLE_ML=false`) because of false alerts. The evaluation measures it.

## Gotchas
- `COMPOSE_PROJECT_NAME=kursinis` in `.env.example` sets the volume names. Changing it on an installed system hides the existing data.
- Containers have fixed names, so a second copy of the stack cannot run on the same host.
- Grafana 13 migrates its database one way: copy the volume before an upgrade.
- Loki 3.7 refuses writes when its disk is 90 % full. Its image has no shell, so the health check runs `loki -health`.
- Range queries miss the newest partial step (`align_queries_with_step`): use `query_instant` for "the last N minutes".
- `stop_signal: SIGKILL` for syslog-ng is deliberate: after a graceful TLS close rsyslog clients lose a line.
- `log_volume_spike` stays silent for 1 h after a detector restart (baseline warm-up).
- The Alloy agent silently skips Windows events larger than 16 KiB.
- `loki-eval` accepts a dataset name only once. Use another name or delete its volume before a second `ingest`.
- PowerShell reads „ “ ” as quotation marks: never put them inside a string of a `.ps1` file.
- Python 3.13 and newer reject the certificates of `gen-certs.sh` unless `ssl.VERIFY_X509_STRICT` is cleared.
