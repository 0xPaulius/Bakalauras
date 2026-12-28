#!/usr/bin/env bash
# Kolektoriaus paruošimas gamybiniam režimui vienu žingsniu (ne demonstracijai):
#
#   ./setup-collector.sh 192.168.1.10        # fiksuotas kolektoriaus IP arba DNS vardas
#
# Sukuria .env su atsitiktiniais slaptažodžiais, CA ir serverio sertifikatą, įjungia TLS 6514,
# paruošia Windows/Linux diegimo paketus ir paleidžia sistemą gamybiniu režimu
# (docker-compose.prod.yml). .env gauna COMPOSE_FILE ir COMPOSE_PROFILES, todėl ir vėlesnės
# `docker compose ...` komandos naudoja tuos pačius nustatymus. Kartoti saugu.
# Grįžti į demonstracinį režimą: ištrinkite COMPOSE_FILE ir COMPOSE_PROFILES eilutes iš .env.
set -euo pipefail
cd "$(dirname "$0")"
addr="${1:?Nurodykite kolektoriaus IP arba DNS vardą, pvz., $0 192.168.1.10}"

for cmd in docker openssl curl python3; do
  command -v "$cmd" >/dev/null || { echo "Trūksta programos: $cmd" >&2; exit 1; }
done
docker info >/dev/null 2>&1 || { echo "Nepavyksta prisijungti prie Docker. Paleiskite ją (sudo systemctl enable --now docker), o jei ji jau veikia, atsijunkite ir vėl prisijunkite, kad įsigaliotų narystė grupėje docker." >&2; exit 1; }

DEFAULT_PASSWORD=Bakalauras-demo   # viešai žinomas, todėl tinka tik bandymui
env_get() { sed -n "s/^$1=//p" .env | tail -n 1; }
env_set() {
  if grep -q "^$1=" .env; then sed -i "s|^$1=.*|$1=$2|" .env; else printf '%s=%s\n' "$1" "$2" >> .env; fi
}

echo "[1/5] .env"
# Recenzentų archyve .env nukreipia į demonstraciją (kataloge gynimas), todėl jis pakeičiamas.
if [ ! -f .env ] || grep -q '^COMPOSE_FILE=gynimas/' .env; then cp .env.example .env; fi
chmod 600 .env
# Jei sistema iš šio katalogo jau paleista be .env, lieka jos projekto vardas, nes nuo jo priklauso
# konteineriai ir tomai.
project=$(docker ps -a --filter "label=com.docker.compose.project.config_files=$PWD/docker-compose.yml" \
  --filter label=com.docker.compose.service=syslog-ng --format '{{.Label "com.docker.compose.project"}}' | head -n 1)
[ -z "$project" ] || env_set COMPOSE_PROJECT_NAME "$project"
generated=()
for key in GF_SECURITY_ADMIN_PASSWORD DASHBOARD_ADMIN_PASSWORD DASHBOARD_SECRET_KEY; do
  case "$(env_get "$key")" in
    ""|*CHANGE_ME*|*"$DEFAULT_PASSWORD"*) env_set "$key" "$(openssl rand -hex 16)"; generated+=("$key") ;;
  esac
done
env_set COMPOSE_FILE docker-compose.yml:docker-compose.prod.yml
env_set COMPOSE_PROFILES anomaly,endpoints

echo "[2/5] Sertifikatai"
tools/gen-certs.sh ca
if [[ "$addr" =~ ^[0-9.]+$ || "$addr" == *:* ]]; then want="IP Address:$addr"; else want="DNS:$addr"; fi
openssl x509 -in certs/collector.crt -noout -ext subjectAltName 2>/dev/null | tr ',' '\n' \
  | sed 's/^ *//' | grep -xF "$want" >/dev/null || tools/gen-certs.sh server "$addr"
env_set CERTS_GID "$(stat -c %g certs/server/collector.key)"   # Grafana raktą skaito per šią grupę

echo "[3/5] TLS 6514 (Linux, macOS)"
[ -f config/syslog-ng/conf.d/tls.conf ] \
  || cp config/syslog-ng/conf.d/tls.conf.example config/syslog-ng/conf.d/tls.conf

echo "[4/5] Diegimo paketai"
tools/gen-certs.sh bundle "$addr"

echo "[5/5] Paleidimas"
docker compose up -d --build
# up -d nemato sertifikatų ir tls.conf turinio pakeitimų
docker compose restart syslog-ng alloy-gateway dashboard grafana
# Jei sistema jau veikė su numatytuoju slaptažodžiu, jis išlieka tomuose, todėl pakeičiamas .env reikšme.
wait_for() {   # iki 2 min.
  curl -ksf --noproxy localhost -o /dev/null --retry 120 --retry-delay 1 --retry-all-errors "$1" \
    || { echo "Neatsako $1, todėl nepatikrinta, ar nebegalioja numatytasis slaptažodis. Paleiskite scenarijų dar kartą." >&2; exit 1; }
}
wait_for https://localhost:8080/login
# Tikrinamos visos paskyros, nes DASHBOARD_ADMIN_USER .env faile po bandymo galėjo būti pakeistas.
# Administratoriui nustatomas .env slaptažodis, o stebėtojui – atsitiktinis (naują nustato administratorius).
admins=$(docker compose exec -T dashboard python -c '
import os, secrets, sys
from app.services.user_store import DEFAULT_PASSWORD, UserStore

store = UserStore()
users = store.list_users()
for user, role in users.items():
    if store.verify(user, DEFAULT_PASSWORD):
        password = os.environ["DASHBOARD_ADMIN_PASSWORD"] if role == "admin" else secrets.token_hex(16)
        store.set_user(user, password, role)
        print(f"Slaptažodis pakeistas: {user}", file=sys.stderr)
print(*(user for user, role in users.items() if role == "admin"), sep=", ")
')
wait_for https://localhost:3000/api/health
if curl -ksf --noproxy localhost -o /dev/null -u "admin:$DEFAULT_PASSWORD" https://localhost:3000/api/org; then
  docker compose exec -T grafana sh -c \
    'grafana cli admin reset-admin-password "$GF_SECURITY_ADMIN_PASSWORD"' | grep -v -e '^logger=' -e '^$'
fi
docker compose ps --format 'table {{.Service}}\t{{.Status}}'

cat <<EOF

Kolektorius paruoštas (gamybinis režimas).
  Skydelis:  https://$addr:8080  (naudotojas: $admins)
  Grafana:   https://$addr:3000  (naudotojas: admin)
  Naršyklės įspėjimas dings, kai administratorių kompiuteriuose certs/ca.crt
  įdiegsite kaip patikimą CA sertifikatą.
EOF
for key in "${generated[@]}"; do
  [ "$key" = DASHBOARD_SECRET_KEY ] || echo "  Naujas slaptažodis (saugomas .env): $key=$(env_get "$key")"
done
cat <<EOF

Įrenginiai (žr. docs/diegimas.md, „Kompiuterių prijungimas“):
  Windows:          certs/bundles/bakalauras-windows.zip, administratoriaus PowerShell: install.ps1
  Linux:            certs/bundles/bakalauras-linux.tar.gz, sudo ./setup.sh
  Maršrutizatorius: syslog į $addr:514 (UDP)
  Ugniasienėje prievadus 514, 1514, 6514 ir 3500 leiskite pasiekti tik iš biuro tinklo, o 8080 ir
  3000 – tik iš administratorių kompiuterių.

Jei sistema jau veikė anksčiau, joje lieka ankstesnieji slaptažodžiai (tik numatytasis pakeistas).
Prireikus juos pakeiskite:
  docker compose exec dashboard python -m app.manage_users passwd <vardas>
  docker compose exec grafana grafana cli admin reset-admin-password <naujas slaptažodis>
Senus demonstracinius įrenginius ištrinkite skydelio puslapyje „Įrenginiai“.
EOF
