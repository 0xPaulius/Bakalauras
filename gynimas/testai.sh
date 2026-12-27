#!/usr/bin/env bash
# Visi automatiniai testai laikiname konteineryje (paslauga „testai“ faile compose.yaml), todėl
# kompiuteryje nereikia nei „Python“ 3.15, nei „Node.js“. Kataloge gynimas vykdykite:
#
#   docker compose run --rm testai
set -euo pipefail
[ -f /.dockerenv ] || { echo "Šis scenarijus vykdomas tik konteineryje: docker compose run --rm testai" >&2; exit 1; }
# Kopija konteineryje: iš Windows aplanko failai skaitomi lėtai, todėl testai truktų kelis kartus ilgiau.
mkdir -p /tmp/kodas
tar -C "$(dirname "$0")/.." --exclude=.venv --exclude=__pycache__ -cf - anomaly-detector dashboard config lab | tar -C /tmp/kodas -xf -
cd /tmp/kodas
export PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1

# testuoti <katalogas> <pip install argumentai...>
testuoti() {
  local venv="/tmp/$1"
  cd "$1"; shift
  python -m venv "$venv"
  "$venv/bin/pip" install -q "$@"
  # setsid: būsenos scenarijus praleidžia savo sesijos procesus, o kitų konteineryje nėra. Atskiroje
  # sesijoje jis mato bent pagrindinį konteinerio procesą.
  setsid -w "$venv/bin/python" -m pytest tests -q -p no:cacheprovider
}

echo "Diegiamos testų priklausomybės (iki kelių minučių)..."
apt-get update -qq
apt-get install -y -qq --no-install-recommends nodejs > /tmp/apt.log 2>&1 || { cat /tmp/apt.log; exit 1; }

testuoti anomaly-detector -r requirements-eval.txt > /tmp/detektorius.log 2>&1 & detektorius=$!
testuoti dashboard -r requirements.txt pytest==9.2.0 > /tmp/skydelis.log 2>&1 & skydelis=$!

klaida=0
wait "$detektorius" || klaida=1
printf '\n== Detektoriaus testai\n'; cat /tmp/detektorius.log
wait "$skydelis" || klaida=1
printf '\n== Skydelio testai\n'; cat /tmp/skydelis.log
exit "$klaida"
