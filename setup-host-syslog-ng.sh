#!/usr/bin/env bash
# Įdiegia syslog-ng (Arch Linux; kitose sistemose jį įdiekite iš anksto) ir nustato, kad visas šio
# kompiuterio sisteminis žurnalas būtų persiunčiamas į kolektorių, todėl kompiuteris matomas skydelio
# įrenginių žemėlapyje ir grafikuose.
# Taip pat įdiegia bakalauras-status.timer: kas minutę tuo pačiu keliu siunčiamas būsenos įrašas
# (veikimo laikas, CPU, atmintis, diskas, programos), rodomas įrenginio puslapyje.
#
# Naudojimas:
#   sudo bash setup-host-syslog-ng.sh
#   sudo COLLECTOR_HOST=192.168.1.10 COLLECTOR_PORT=514 bash setup-host-syslog-ng.sh
#   sudo COLLECTOR_TLS=1 bash setup-host-syslog-ng.sh        # TLS 6514, CA iš ./certs/ca.crt
# Būsenos įrašų išjungimas: sudo systemctl disable --now bakalauras-status.timer
set -euo pipefail

COLLECTOR_HOST="${COLLECTOR_HOST:-127.0.0.1}"   # 127.0.0.1: kolektorius veikia šiame pačiame kompiuteryje
COLLECTOR_TLS="${COLLECTOR_TLS:-0}"
CONF="/etc/syslog-ng/syslog-ng.conf"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TEMPLATE="${SCRIPT_DIR}/config/syslog-ng-host/syslog-ng.conf"
COLLECTOR_CA="${COLLECTOR_CA:-${SCRIPT_DIR}/certs/ca.crt}"
HOST_CA="/etc/syslog-ng/bakalauras-ca.crt"
if [[ "$COLLECTOR_TLS" == "1" ]]; then
  COLLECTOR_PORT="${COLLECTOR_PORT:-6514}"
  TRANSPORT="transport(\"tls\") tls(ca-file(\"${HOST_CA}\") peer-verify(required-trusted))"
else
  COLLECTOR_PORT="${COLLECTOR_PORT:-514}"
  TRANSPORT='transport("tcp")'
fi

if [[ $EUID -ne 0 ]]; then
  echo "Paleiskite kaip root: sudo bash $0" >&2
  exit 1
fi

if [[ ! -f "$TEMPLATE" ]]; then
  echo "Nerastas šablonas: $TEMPLATE" >&2
  exit 1
fi

if command -v syslog-ng >/dev/null 2>&1; then
  echo "[*] syslog-ng jau įdiegtas."
elif command -v pacman >/dev/null 2>&1; then
  echo "[*] Diegiamas syslog-ng..."
  pacman -S --noconfirm --needed syslog-ng
else
  echo "Pirmiausia įdiekite syslog-ng (Ubuntu sistemoje: sudo apt install syslog-ng), tada scenarijų paleiskite iš naujo." >&2
  exit 1
fi

# Kopijuojama tik pirmą kartą, nes vėliau $CONF jau būna įrašytas šio scenarijaus
if [[ -f "$CONF" && ! -f "${CONF}.bakalauras.bak" ]]; then
  cp -a "$CONF" "${CONF}.bakalauras.bak"
  echo "[*] Atsarginė kopija: ${CONF}.bakalauras.bak"
fi

if [[ "$COLLECTOR_TLS" == "1" ]]; then
  if [[ ! -f "$COLLECTOR_CA" ]]; then
    echo "Nerastas CA sertifikatas: $COLLECTOR_CA (tools/gen-certs.sh ca)" >&2
    exit 1
  fi
  install -m 0644 "$COLLECTOR_CA" "$HOST_CA"
fi
echo "[*] Rašoma $CONF  ->  ${COLLECTOR_HOST}:${COLLECTOR_PORT} ($([[ "$COLLECTOR_TLS" == "1" ]] && echo tls || echo tcp))"
sed -e "s|\"127\.0\.0\.1\"|\"${COLLECTOR_HOST}\"|" \
    -e "s|port(514)|port(${COLLECTOR_PORT})|" \
    -e "s|transport(\"tcp\")|${TRANSPORT}|" \
    "$TEMPLATE" > "$CONF"

echo "[*] Tikrinama syslog-ng konfigūracija..."
syslog-ng -s -f "$CONF"

systemctl daemon-reload
# Arch pakete yra tik šablonas syslog-ng@.service, jo egzempliorius „default“ skaito $CONF
if [[ -f /usr/lib/systemd/system/syslog-ng.service || -f /etc/systemd/system/syslog-ng.service ]]; then
  UNIT="syslog-ng.service"
else
  UNIT="syslog-ng@default.service"
fi

echo "[*] Įjungiama ir paleidžiama paslauga ${UNIT}"
systemctl enable --now "$UNIT"
systemctl restart "$UNIT"

echo "[*] Įjungiamas būsenos įrašų siuntimas kas minutę (bakalauras-status.timer)"
install -D -m 0755 "${SCRIPT_DIR}/config/syslog-ng-host/bakalauras-status.sh" /usr/local/libexec/bakalauras-status
install -m 0644 "${SCRIPT_DIR}/config/syslog-ng-host/bakalauras-status.service" \
                "${SCRIPT_DIR}/config/syslog-ng-host/bakalauras-status.timer" /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now bakalauras-status.timer
systemctl start bakalauras-status.service   # pirmas įrašas iškart

sleep 3
logger -t bakalauras-test "syslog-ng forwarding test from $(hostname)"
echo
echo "[OK] Atlikta. Bandomasis pranešimas išsiųstas kompiuterio vardu '$(hostname)'."
echo "     Būsenos įrašų siuntimą patikrinkite komanda: systemctl status bakalauras-status.timer"
echo "     Kompiuterį matysite skydelio puslapyje „Įrenginiai“."
