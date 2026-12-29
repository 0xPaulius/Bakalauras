#!/usr/bin/env bash
# RQ4: sistemos išteklių matavimas komanda `docker stats`, rezultatai rašomi į CSV failą.
# Matuoja RAM/CPU kiekvienam konteineriui + Loki srautų skaičių laikui bėgant,
# kad būtų galima palyginti sistemos apkrovą be Windows/Sysmon telemetrijos ir su ja.
#
#   tools/measure_resources.sh                         # 10 min, maždaug kas 12 s (apie 50 matavimų), į resources-<ts>.csv
#   DURATION=1800 INTERVAL=15 OUT=full.csv tools/measure_resources.sh
#
# Palyginimui: paleiskite be Windows kompiuterių, po to su `--profile endpoints` ir Windows VM.
set -euo pipefail
INTERVAL="${INTERVAL:-10}"
DURATION="${DURATION:-600}"
OUT="${OUT:-resources-$(date +%Y%m%d-%H%M%S).csv}"
LOKI_CONTAINER="${LOKI_CONTAINER:-loki}"
# Loki neturi host prievado, o jo atvaizde nėra wget, todėl metrikas nuskaito dashboard konteineris
DASHBOARD_CONTAINER="${DASHBOARD_CONTAINER:-dashboard}"
PROJECT="${COMPOSE_PROJECT_NAME:-kursinis}"

echo "timestamp,container,cpu_pct,mem_used_mb,mem_pct,loki_streams" > "$OUT"
end=$(( $(date +%s) + DURATION ))
echo "[*] Matuojama su ${INTERVAL} s pertrauka iki $(date -d "@$end" 2>/dev/null || echo "+${DURATION}s") -> $OUT"

while [ "$(date +%s)" -lt "$end" ]; do
  ts=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  # Loki aktyvių srautų skaičius (nuo jo labiausiai priklauso Loki RAM). Metrika turi etiketę:
  # loki_ingester_memory_streams{tenant="fake"} 10. Nepavykus užklausai rašoma NA, ne 0.
  streams=$( { timeout 10 docker exec "$DASHBOARD_CONTAINER" python -c \
      'import httpx,sys; print(httpx.get(sys.argv[1], timeout=5).text)' "http://${LOKI_CONTAINER}:3100/metrics" 2>/dev/null || true; } \
    | awk '/^loki_ingester_memory_streams[{ ]/ {sum+=$NF; n++} END {if (n) printf "%d", sum; else printf "NA"}')
  # Jei docker stats nepavyksta, momentas praleidžiamas: viena klaida neturi nutraukti kelių valandų matavimo
  stats=$(timeout 30 docker stats --no-stream --format '{{.Name}},{{.CPUPerc}},{{.MemUsage}},{{.MemPerc}}' 2>/dev/null || true)
  [ -n "$stats" ] || echo "[!] ${ts}: docker stats nepavyko — momentas praleistas" >&2
  printf '%s\n' "$stats" \
    | { grep -E "^(${PROJECT}[-_]|syslog-ng|loki|grafana|alloy|anomaly-detector|dashboard)" || true; } \
    | while IFS=',' read -r name cpu memusage mempct; do
        mem_mb=$(echo "$memusage" | awk '{
          v=$1; unit=$1;
          sub(/[0-9.]+/,"",unit); sub(/[A-Za-z]+/,"",v);
          if (unit ~ /GiB/) v*=1024; else if (unit ~ /KiB/) v/=1024;
          printf "%.1f", v }')
        echo "${ts},${name},${cpu//%/},${mem_mb},${mempct//%/},${streams}" >> "$OUT"
      done
  sleep "$INTERVAL"
done
echo "[OK] $OUT"
echo "Atminties vidurkis, MiB:"
awk -F',' 'NR>1 {s[$2]+=$4; n[$2]++} END {for (c in s) printf "  %-22s %8.1f MiB\n", c, s[c]/n[c]}' "$OUT" | sort
