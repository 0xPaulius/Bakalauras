#!/usr/bin/env bash
# Linux kompiuterio prijungimas be agento: rsyslog + auditd syslog įskiepis -> kolektorius
# (syslog-ng, TLS 6514). Debian/Ubuntu (apt) ir RHEL/Fedora (dnf). Paslapčių nereikia, tik CA.
#
#   tar xzf bakalauras-linux.tar.gz && cd bakalauras-linux && sudo ./setup.sh
#
# Siunčiami visi vietiniai žurnalai (sshd, sudo ...) ir auditd įrašai (USER_AUTH, ADD_USER,
# interaktyvių naudotojų EXECVE). Kolektoriuje jie matomi kaip job="syslog", host=<hostname>.
set -euo pipefail
COLLECTOR="${COLLECTOR:?nurodykite COLLECTOR=<kolektoriaus IP>}"
CA_FILE="${CA_FILE:-$(dirname "$0")/ca.crt}"
[[ $EUID -eq 0 ]] || { echo "Paleiskite su sudo" >&2; exit 1; }
[[ -f "$CA_FILE" ]] || { echo "Nerastas CA sertifikatas: $CA_FILE" >&2; exit 1; }

if command -v apt-get >/dev/null; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  apt-get install -y -qq rsyslog rsyslog-gnutls auditd audispd-plugins
elif command -v dnf >/dev/null; then
  dnf install -y -q rsyslog rsyslog-gnutls audit audispd-plugins
  # RHEL 10 audito taisyklių įkėlimo priemonė, o minimaliose sistemose ir komanda „service“ yra
  # atskiruose paketuose (RHEL 8 sistemoje „service“ yra pakete initscripts).
  command -v augenrules >/dev/null || dnf install -y -q audit-rules
  command -v service >/dev/null || dnf install -y -q initscripts-service || dnf install -y -q initscripts
else
  echo "Reikia apt-get arba dnf" >&2
  exit 1
fi
# „Ubuntu“ sistemoje „AppArmor“ neleidžia rsyslog skaityti sertifikato iš kitų /etc katalogų.
ca=/etc/rsyslog.d/bakalauras-ca.crt
install -m 644 "$CA_FILE" "$ca"

# Komandos tik žmonių sesijose (auid >= 1000), ne tarnybų — kitaip EXECVE srautas per tankus.
cat > /etc/audit/rules.d/bakalauras.rules <<'EOF'
-a always,exit -F arch=b64 -S execve -F auid>=1000 -F auid!=unset -k bakalauras_exec
-a always,exit -F arch=b32 -S execve -F auid>=1000 -F auid!=unset -k bakalauras_exec
EOF
# Fedora numatytai išjungia syscall auditą (-a task,never) — tada EXECVE taisyklės nesuveikia.
sed -i 's/^-a task,never/#&/' /etc/audit/rules.d/*.rules
augenrules --load

plugin=/etc/audit/plugins.d/syslog.conf
[[ -f $plugin ]] || plugin=/etc/audisp/plugins.d/syslog.conf   # auditd 2.x
sed -i 's/^active *=.*/active = yes/' "$plugin"
service auditd restart   # RHEL atsisako `systemctl restart auditd`

cat > /etc/rsyslog.d/90-bakalauras.conf <<EOF
# Bakalauras: visi žurnalai -> kolektorius per TLS. Serveris tikrinamas pagal CA ir vardą
# syslog-ng (tools/gen-certs.sh jį visada įrašo į kolektoriaus sertifikatą); disko eilė
# išsaugo žurnalus, kol kolektorius nepasiekiamas.
global(DefaultNetstreamDriverCAFile="${ca}")
action(type="omfwd" target="${COLLECTOR}" port="6514" protocol="tcp"
       StreamDriver="gtls" StreamDriverMode="1"
       StreamDriverAuthMode="x509/name" StreamDriverPermittedPeers="syslog-ng"
       queue.type="LinkedList" queue.filename="bakalauras_fwd" queue.maxDiskSpace="1g"
       queue.saveOnShutdown="on" action.resumeRetryCount="-1")
EOF
systemctl restart rsyslog

logger -t bakalauras-setup "linux endpoint connected (${HOSTNAME%%.*})"
sleep 5   # per tiek laiko rsyslog prisijungia; netikus sertifikatui jungtis iškart užsidaro
if [[ $(ss -Htnp state established "dport = :6514") == *rsyslogd* ]]; then
  echo "[OK] rsyslog ir auditd įrašai siunčiami į ${COLLECTOR}:6514 per TLS."
  echo "„Loki“ saugykloje juos rasite užklausa {job=\"syslog\", host=\"${HOSTNAME%%.*}\"}"
else
  echo "ĮSPĖJIMAS: rsyslog neprisijungė prie ${COLLECTOR}:6514. Įrašai kaupiami diske ir bus" >&2
  echo "išsiųsti prisijungus. Priežastį rodo: sudo journalctl -u rsyslog -n 5" >&2
fi
