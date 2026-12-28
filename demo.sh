#!/usr/bin/env bash
# Pristatymo komandos veikiančiai sistemai (docker compose --profile anomaly up -d).
#
#   ./demo.sh health      paslaugų būklė (be žetono – HTTP 401, su žetonu – būklė)
#   ./demo.sh log         syslog eilutė -> syslog-ng -> Alloy -> Loki
#   ./demo.sh traffic     srautas per 5 min
#   ./demo.sh attack ssh  SSH brute-force (web-server-01)
#   ./demo.sh attack fw   ugniasienės DROP šuolis (router-01)
#   ./demo.sh attack full jungtinė ataka
#   ./demo.sh alerts      naujausi įspėjimai su ATT&CK technikomis
#   ./demo.sh coverage    ATT&CK aprėptis
#   ./demo.sh roles       viewer rolė: skaito, bet negali paleisti atakos
#
# Prisijungia .env faile nurodytu administratoriumi, o be .env – numatytuoju slaptažodžiu.
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-}" in
  health|log|traffic|attack|alerts|coverage|roles) ;;
  *) sed -n '4,12s/^# *//p' demo.sh; exit ;;
esac
URL="${DASHBOARD_URL:-http://localhost:8080}"
if [ -f .env ]; then set -a; . ./.env; set +a; fi

login() {
  jq -n --arg user "$1" --arg password "$2" '{username: $user, password: $password}' \
    | curl -sf -X POST "$URL/api/auth/login" -H 'Content-Type: application/json' -d @- | jq -r .token
}
api() { curl -s -H "Authorization: Bearer $TOKEN" "$@"; }
TOKEN=$(login "${DASHBOARD_ADMIN_USER:-admin}" "${DASHBOARD_ADMIN_PASSWORD:-Bakalauras-demo}") \
  || { echo "Nepavyko prisijungti prie $URL: patikrinkite, ar skydelis veikia ir ar slaptažodis galioja" >&2; exit 1; }

case "$1" in
  health)
    echo "be žetono: HTTP $(curl -s -o /dev/null -w '%{http_code}' "$URL/api/health/status")"
    api "$URL/api/health/status" | jq '{overall, services: [.services[] | {name, status}]}' ;;
  log)
    msg="Pristatymo testas $(date +%H:%M:%S)"
    TZ=UTC logger --server 127.0.0.1 --port 514 --udp --rfc3164 --tag demo-app "$msg"
    sleep 5
    # Loki atvaizde nėra nei apvalkalo, nei wget, todėl užklausą siunčia dashboard konteineris
    docker compose exec -T dashboard python -c \
      'import httpx,sys; print(httpx.get("http://loki:3100/loki/api/v1/query_range", params={"query": sys.argv[1], "limit": 3}).text)' \
      '{job="syslog",program="demo-app"}' \
      | jq -r '.data.result[] | "labels: \(.stream | {host, program, severity})\n\(.values[0][1])"' ;;
  traffic)
    api "$URL/api/traffic/current" | jq ;;
  attack)
    case "${2:-}" in ssh) a=ssh_bruteforce ;; fw) a=firewall_spike ;; full) a=full ;;
      *) echo "naudojimas: $0 attack ssh|fw|full" >&2; exit 1 ;; esac
    api -X POST "$URL/api/devices/demo/scenario" -H 'Content-Type: application/json' \
      -d "{\"attack\":\"$a\"}" | jq
    echo "Įspėjimai po ~10 s: ./demo.sh alerts (tas pats įspėjimas kartojamas ne dažniau nei kas 5 min)" ;;
  alerts)
    api "$URL/api/alerts/recent?limit=${2:-8}" \
      | jq -r '.alerts[] | "\(.timestamp[0:19])  \(.severity)  \(.alert_type)  \(.source_ip // "")  ATT&CK=\(.attack_techniques | join(","))"' ;;
  coverage)
    api "$URL/api/attack/coverage" | jq '{total, with_rule, detected}' ;;
  roles)
    pw=$(head -c 16 /dev/urandom | od -An -tx1 | tr -d ' \n')
    trap 'docker compose exec -T dashboard python -m app.manage_users delete demo-viewer >/dev/null' EXIT
    docker compose exec -T dashboard python -m app.manage_users add demo-viewer --role viewer --password "$pw" >/dev/null
    VT=$(login demo-viewer "$pw")
    echo "viewer skaito įspėjimus:  HTTP $(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $VT" "$URL/api/alerts/recent")"
    echo "viewer paleidžia ataką:   HTTP $(curl -s -o /dev/null -w '%{http_code}' -X POST -H "Authorization: Bearer $VT" \
      -H 'Content-Type: application/json' -d '{"attack":"ssh_bruteforce"}' "$URL/api/devices/demo/scenario")" ;;
esac
