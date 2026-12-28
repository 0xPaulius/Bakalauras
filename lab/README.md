# Laboratorijos bandymai

Pagal šį vadovą pakartosite darbo 4.1 poskyryje aprašytus bandymus virtualiosiose mašinose. Programai peržiūrėti jų nereikia. Bandymai su viešais rinkiniais aprašyti [vertinimo vadove](../docs/vertinimas.md).

Reikia Linux kompiuterio su „libvirt“ ir bent 25 val. stebėjimui be atakų. Darbo 16–18 lentelių duomenys gauti be mašinos `linux-target`. Jei rezultatus lyginsite su jomis, šios mašinos nenaudokite.

## Mašinos

| Mašina | Sistema | Atmintis | Paskirtis |
|---|---|---|---|
| `collector` | Linux, pagrindinis kompiuteris | – | Kolektorius, adresas `192.168.122.1` |
| `win10-lab` | Windows 10 (kaip darbe) arba 11 | 4 GB | Stebimas kompiuteris („Sysmon“, „Alloy“, „Atomic Red Team“) |
| `linux-target` | Ubuntu, Debian arba RHEL | 2 GB | Atakuojamas serveris (`sshd`, „rsyslog“, `auditd`) |
| `kali` | Kali Linux | 2 GB | Atakuojantis kompiuteris (`hydra`, `nmap`) |

Virtualiosiose mašinose nustatykite lentelėje nurodytus kompiuterių vardus. Kaip parengti jų tinklą, sukurti Windows mašiną ir perkelti į ją failus, aprašyta faile [QUICKSTART.en.md](QUICKSTART.en.md). **Jo [1 dalies](QUICKSTART.en.md#1-host-network) `iptables` komandas pakartokite kaskart iš naujo paleidę pagrindinį kompiuterį**, nes kitaip mašinos gali neturėti interneto ryšio.

## 1. Kolektorius

Kolektoriaus komandas vykdykite pagrindiniame projekto kataloge.

1. Jei sistema dar neįdiegta, [sukurkite `.env` failą](../docs/diegimas.md#demonstracinis-režimas).

2. Sukurkite sertifikatus ir įjunkite syslog priėmimą per TLS. Jei prie kolektoriaus jau prijungta kompiuterių, komandoje `server` nurodykite ir adresą, kuriuo jie jungiasi.

   ```bash
   tools/gen-certs.sh ca
   tools/gen-certs.sh server 192.168.122.1
   tools/gen-certs.sh client win10-lab
   cp config/syslog-ng/conf.d/tls.conf.example config/syslog-ng/conf.d/tls.conf
   ```

3. Paleiskite sistemą be demonstracinių įrenginių žurnalų, nes jie pakeistų rezultatus.

   ```bash
   SYNTHETIC_TRAFFIC=false docker compose --profile anomaly --profile endpoints up -d
   docker compose restart syslog-ng alloy-gateway
   ```

4. Nukopijuokite failus į virtualiąsias mašinas.

   | Kolektoriuje | `win10-lab` | `linux-target` |
   |---|---|---|
   | Katalogai `lab` ir `onboarding` | `C:\bakalauras-lab` | Vienas šalia kito |
   | `certs/ca.crt` | `C:\bakalauras-lab\certs\ca.crt` | `/etc/ssl/certs/bakalauras-ca.crt` |
   | `certs/clients/win10-lab.crt` | `C:\bakalauras-lab\certs\client.crt` | – |
   | `certs/clients/win10-lab.key` | `C:\bakalauras-lab\certs\client.key` | – |

   Į `kali` nukopijuokite tik katalogą `lab`.

## 2. Virtualiosios mašinos

Windows komandas vykdykite kataloge `lab\windows` administratoriaus teisėmis, Linux ir Kali – kataloge `lab`.

1. Parenkite mašiną `win10-lab`.

   ```powershell
   powershell -ExecutionPolicy Bypass -File provision.ps1 -Collector 192.168.122.1 -CertDir C:\bakalauras-lab\certs
   ```

2. Parenkite mašiną `linux-target`.

   ```bash
   sudo COLLECTOR=192.168.122.1 CA_FILE=/etc/ssl/certs/bakalauras-ca.crt ./linux/provision.sh
   ```

3. Mašinoje `kali` išskleiskite slaptažodžių sąrašą.

   ```bash
   sudo gunzip /usr/share/wordlists/rockyou.txt.gz
   ```

4. Patikrinkite, ar skydelio puslapyje „Įrenginiai“ atsirado `win10-lab` ir `linux-target`. „Grafana“ puslapyje „Explore“ užklausos `{job="windows"}` ir `{job="syslog", host="linux-target"} |= "type="` turi rasti įrašų.

5. Padarykite momentines mašinų kopijas.

## 3. Stebėjimas be atakų

1. Įdiekite visus Windows naujinimus ir tolesnius pristabdykite, nes paleidus mašiną iš naujo stebėjimas nutrūktų.

2. Užsirašykite pradžios laiką (UTC) ir mašinų `win10-lab` bei `linux-target` konsolėse 25 val. imituokite įprastą veiklą ([patarimai](QUICKSTART.en.md#5-attack-free-window)).

   ```powershell
   powershell -ExecutionPolicy Bypass -File benign.ps1 -DurationSeconds 90000
   ```

   ```bash
   DURATION=90000 ./linux/benign.sh
   ```

3. Iki pabaigos prie mašinų nesijunkite nuotoliniu būdu, nepaleiskite iš naujo konteinerių ir nevykdykite vertinimo komandų.

## 4. Atakos

1. Mašinoje `win10-lab` sudarykite testų planą, jį peržiūrėkite ir išsaugokite.

   ```powershell
   powershell -ExecutionPolicy Bypass -File run-atomics.ps1 -OutDir C:\lab-results -ExcludeFile exclude-workgroup.txt -PlanOnly
   ```

2. Tą pačią komandą įvykdykite be `-PlanOnly`. Numatytųjų pertraukų (`-SettleMinutes`, `-BurstGapSeconds`) nekeiskite, nes jos atskiria testų įspėjimus.

3. Mašinoje `kali` paleiskite atakas, nurodę `linux-target` IP adresą.

   ```bash
   sudo TARGET=192.168.122.50 ./kali/attacks.sh
   ```

## 5. Vertinimas

Kolektoriuje komandas vykdykite po vieną.

1. Sukurkite rezultatų katalogus. Jei `id -u` rodo ne 1000, `.env` faile nurodykite `EVAL_UID` ir `EVAL_GID`.

   ```bash
   RAW=eval-results/lab-win/raw-20261102-150351
   mkdir -p datasets $RAW
   ```

2. Į katalogą `$RAW` nukopijuokite Windows katalogo `C:\lab-results` turinį ir Kali failą `ground_truth.jsonl`.

3. Sujunkite etaloninio žymėjimo failus (testų laiko žymas). Jei Kali atakų nebuvo, paskutinį failą praleiskite.

   ```bash
   python3 lab/collect_ground_truth.py $RAW/ground_truth.json $RAW/ground_truth-*.json $RAW/defender-*.json $RAW/ground_truth.jsonl
   ```

4. Praėjus 30 min. po paskutinio testo, žurnalus perkelkite į vertinimo „Loki“. Rinkinio vardas kaskart turi būti naujas.

   ```bash
   docker compose --profile eval run --rm -v "$PWD/lab:/lab:ro" --entrypoint python evaluator /lab/export_run.py --dataset lab-win --ground-truth /results/lab-win/raw-20261102-150351/ground_truth.json
   ```

   Stebėjimo be atakų žurnalams vietoj `--ground-truth` nurodykite laiką: `--dataset lab-benign --start 2026-11-03T08:00:00Z --end 2026-11-04T09:00:00Z`.

5. Įvertinkite kiekvieną rinkinį. Jei projektą išskleidėte iš archyvo, pirmąją eilutę praleiskite.

   ```bash
   export GIT_SHA=$(git describe --always --dirty)
   docker compose --profile eval run --rm evaluator run --dataset lab-win --run-id lab --step 5
   docker compose --profile eval run --rm evaluator score --dataset lab-win --run-id lab
   docker compose --profile eval run --rm evaluator report --dataset lab-win --run-id lab
   ```

   Stebėjimo be atakų rinkinius įvertinkite ir su ML sluoksniu: prie `run` pridėkite `--ml`, o visose komandose nurodykite kitą `--run-id`.

Su darbu lyginkite failo `eval-results/lab-win/runs/lab/metrics.json` laukus `layers_windowed`, `alert_counts` ir `technique_recall`, nes ekrane rodomi ciklų, o ne 5 min. langų rodikliai. Vertinama taip:

- Stebint be atakų, klaidingas yra kiekvienas įspėjimas.
- Testas aptiktas, jei įspėjime nurodyta jo technika arba tos technikos potipis. Bendresnė technika neįskaitoma.
- Neaptikti testai, kuriems trūko būtinųjų sąlygų arba kuriuos užfiksavo „Defender“, neskaičiuojami.

## 6. Išteklių matavimas

Pirmą kartą matuokite be prijungtų kompiuterių, antrą – kai `win10-lab` siunčia žurnalus. Bendra konteinerių atmintis neturi viršyti 2 GB.

```bash
docker compose stop loki-eval
DURATION=1800 OUT=res-base.csv tools/measure_resources.sh
DURATION=1800 OUT=res-sysmon-full.csv tools/measure_resources.sh
```

## Failai

| Failas | Paskirtis |
|---|---|
| `windows/provision.ps1`, `linux/provision.sh` | Parengia mašinas scenarijais iš `onboarding` |
| `windows/run-atomics.ps1`, `kali/attacks.sh` | Vykdo atakas ir užrašo jų laiką |
| `windows/benign.ps1`, `linux/benign.sh` | Imituoja įprastą veiklą |
| `windows/exclude-workgroup.txt` | Testai, netinkami kompiuteriui be domeno |
| `plans/` | Darbo bandymo planas ir atmesti testai |
| `collect_ground_truth.py` | Sujungia laiko žymas ir „Defender“ aptikimus |
| `export_run.py` | Perkelia žurnalus į vertinimo „Loki“ |
