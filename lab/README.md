# Laboratorijos bandymai

Jei norite tik pamatyti, kaip programa veikia, šių bandymų atlikti nereikia. Darbo 4.1 poskyryje aprašyta laboratorija. Viešiems rinkiniams skirtas [vertinimo vadovas](../docs/vertinimas.md).

Stebėjimui skirkite 25 val. Darbo 16–18 lentelių bandymams parenkite Linux kolektorių su „libvirt“, `win10-lab` ir atakoms imituoti skirtą `kali`. Veiksmus su `linux-target` praleiskite.

## Mašinos

| Mašina | Sistema | Atmintis | Paskirtis |
|---|---|---|---|
| `collector` | Linux, pagrindinis kompiuteris | – | Kolektorius, adresas `192.168.122.1` |
| `win10-lab` | Windows 10 (kaip darbe) arba 11 | 4 GB | Stebimas kompiuteris („Sysmon“, „Alloy“, „Atomic Red Team“) |
| `linux-target` | Ubuntu, Debian arba RHEL | 2 GB | Atakuojamas serveris (`sshd`, „rsyslog“, `auditd`) |
| `kali` | Kali Linux | 2 GB | Atakuojantis kompiuteris (`hydra`, `nmap`) |

Virtualiosiose mašinose nustatykite lentelėje nurodytus kompiuterių vardus. Tinklo ir Windows parengimas aprašytas [QUICKSTART.en.md](QUICKSTART.en.md). **Kaskart paleidę kolektorių iš naujo, pakartokite [1 dalies](QUICKSTART.en.md#1-host-network) `iptables` komandas**, kad mašinos turėtų interneto ryšį.

## 1. Kolektorius

Kolektoriaus komandas vykdykite pagrindiniame projekto kataloge.

1. Jei sistema dar neįdiegta, [sukurkite `.env` failą](../docs/diegimas.md#demonstracinis-režimas).

2. Sukurkite sertifikatus ir įjunkite syslog priėmimą per TLS. Jei kompiuteriai jau jungiasi kitu adresu, pridėkite jį komandos `server` gale, pvz., `tools/gen-certs.sh server 192.168.122.1 192.168.1.10`.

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

4. [Įjunkite kolektoriaus žurnalų siuntimą](../docs/diegimas.md#priežiūra) (16 ir 18 lentelės). Ubuntu sistemoje pirmiausia įvykdykite `sudo apt install syslog-ng`. **Scenarijus išsaugo `/etc/syslog-ng/syslog-ng.conf` kopiją ir pakeičia failą.** Įvykdykite `sudo bash setup-host-syslog-ng.sh`. Pabaigoje turi būti rodoma `[OK]`.

5. Nukopijuokite failus į virtualiąsias mašinas.

   | Kolektoriuje | `win10-lab` | `linux-target` |
   |---|---|---|
   | Katalogai `lab` ir `onboarding` | `C:\bakalauras-lab` | Abu į tą patį katalogą |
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

5. Padarykite momentines kopijas pradinei būsenai prieš bandymus atkurti.

## 3. Stebėjimas be atakų

1. Atnaujinkite Windows ir pristabdykite naujinimus, kad stebėjimo nenutrauktų automatinis paleidimas iš naujo.

2. Užsirašykite pradžios laiką (UTC). Mašinos `win10-lab` konsolėje 25 val. imituokite įprastą veiklą ([patarimai](QUICKSTART.en.md#5-attack-free-window)). Antroji komanda skirta tik papildomam `linux-target` bandymui.

   ```powershell
   powershell -ExecutionPolicy Bypass -File benign.ps1 -DurationSeconds 90000
   ```

   ```bash
   DURATION=90000 ./linux/benign.sh
   ```

3. Stebėdami nesijunkite nuotoliniu būdu, nepaleiskite konteinerių iš naujo ir nevykdykite vertinimo komandų. Užsirašykite stebėjimo pabaigos laiką (UTC).

## 4. Atakos

1. Mašinoje `win10-lab` peržiūrėkite komandos sukurtą testų sąrašą `C:\lab-results\plan-<laikas>.json`. Parinkus `-PlanOnly`, testai nevykdomi. Atmetimo priežastis rasite faile `excluded-<laikas>.json`.

   ```powershell
   powershell -ExecutionPolicy Bypass -File run-atomics.ps1 -OutDir C:\lab-results -ExcludeFile exclude-workgroup.txt -PlanOnly
   ```

2. Tą pačią komandą įvykdykite be `-PlanOnly`. Numatytųjų pertraukų (`-SettleMinutes`, `-BurstGapSeconds`) nekeiskite, nes jos atskiria testų įspėjimus.

3. Mašinoje `kali` paleiskite atakas, nurodę `linux-target` IP adresą.

   ```bash
   sudo TARGET=192.168.122.50 ./kali/attacks.sh
   ```

## 5. Vertinimas

Kolektoriuje komandas vykdykite po vieną. Jei vertinate stebėjimą be atakų, praleiskite 2 ir 3 žingsnius.

1. Sukurkite rezultatų katalogus. Jei `id -u` rodo ne 1000, faile `.env` nurodykite `EVAL_UID` ir `EVAL_GID`. Katalogo vardą `raw-20261102-150351` galite palikti arba pakeisti čia ir 4 žingsnyje.

   ```bash
   RAW=eval-results/lab-win/raw-20261102-150351
   mkdir -p datasets $RAW
   ```

2. Į `$RAW` nukopijuokite `C:\lab-results` turinį. **17 lentelei pakanka Windows duomenų.** Tik papildomiems bandymams pridėkite `ground_truth.jsonl` iš Kali katalogo `lab`.

3. Sujunkite etaloninio žymėjimo failus. Juose nurodytas kiekvieno testo laikas ir technika. **17 lentelei komandos gale praleiskite `$RAW/ground_truth.jsonl`.**

   ```bash
   python3 lab/collect_ground_truth.py $RAW/ground_truth.json $RAW/ground_truth-*.json $RAW/defender-*.json $RAW/ground_truth.jsonl
   ```

4. Tik po atakų palaukite 30 min., nes perkeliami ir šio laikotarpio žurnalai. Perkeldami žurnalus į vertinimo „Loki“, kaskart keiskite rinkinio vardą.

   ```bash
   docker compose --profile eval run --rm -v "$PWD/lab:/lab:ro" --entrypoint python evaluator /lab/export_run.py --dataset lab-win --ground-truth /results/lab-win/raw-20261102-150351/ground_truth.json
   ```

   Jei stebėjote be atakų, po `export_run.py` vietoj `--dataset lab-win` ir `--ground-truth` su failu rašykite `--dataset lab-benign --start 2026-11-03T08:00:00Z --end 2026-11-04T09:00:00Z`. Įrašykite savo stebėjimo pradžią ir pabaigą (UTC).

5. Nurodykite vertinamo rinkinio vardą. Jei naudojate archyvą, pirmąją eilutę praleiskite.

   ```bash
   export GIT_SHA=$(git describe --always --dirty)
   docker compose --profile eval run --rm evaluator run --dataset lab-win --run-id lab --step 5
   docker compose --profile eval run --rm evaluator score --dataset lab-win --run-id lab
   docker compose --profile eval run --rm evaluator report --dataset lab-win --run-id lab
   ```

   Atakų rinkinį vertinkite kartą, be atakų – dukart. Antrąkart prie `run` pridėkite `--ml`. Visose antrojo vertinimo komandose pakeiskite `--run-id`, kad išliktų pirmieji rezultatai.

Su 17 lentelės stulpeliu „Papildytos taisyklės“ lyginkite failo `eval-results/lab-win/runs/lab/metrics.json` lauką `technique_recall`. Technikos eilutę atitinka jos reikšmės `detected_mapped` ir `evaluable`, o eilutę „Iš viso“ – `rule_covered` reikšmės `hits` ir `tests`.

Su 16 lentele lyginkite rinkinių be atakų failus `eval-results/<rinkinys>/runs/<run-id>/metrics.json`.

| Duomenys | Laukas | Reikšmė |
|---|---|---|
| Pažymėti 5 min. langai (skliaustuose) | `layers_windowed` | `fp` |
| Įspėjimų skaičius | `alert_counts` | `after_cooldown` |

Tipai `log_volume_spike` ir `high_error_rate` priklauso statistiniam sluoksniui, `ml_anomaly` – mašininio mokymosi (ML), kiti – taisyklių. ML eilutei naudokite rezultatus su `--ml`.

- Stebint be atakų, klaidingas yra kiekvienas įspėjimas.
- Testas aptiktas, jei įspėjime nurodyta jo technika arba tos technikos potipis. Bendresnė technika neįskaitoma.
- Neaptikti testai, kuriems trūko būtinųjų sąlygų arba kuriuos užfiksavo „Defender“, neskaičiuojami.

## 6. Išteklių matavimas

Sustabdykite `loki-eval`, kad neįskaičiuotumėte vertinimo paslaugos atminties. Kita vertinimo komanda ją vėl paleis.

```bash
docker compose stop loki-eval
```

Išjunkite virtualiąsias mašinas. Kolektoriaus žurnalų siuntimą palikite įjungtą. Abu matavimai trunka po 30 min.

```bash
DURATION=1800 OUT=res-base.csv tools/measure_resources.sh
```

Tada įjunkite `win10-lab`. Kai mašina siųs žurnalus, pradėkite antrą matavimą.

```bash
DURATION=1800 OUT=res-sysmon-full.csv tools/measure_resources.sh
```

Sudėkite parodytus konteinerių atminties vidurkius. Suma neturi viršyti 2 GB.

Su 18 lentele lyginkite tik antrą matavimą. Naujesnės komponentų versijos, ypač „Grafana“, naudoja daugiau atminties.

Jei vėliau vertinimo vadovo komanda `ingest` praneša `is already in use`, įvykdykite `docker rm -f loki-eval` ir pakartokite `ingest`. Bandymų duomenys išliks. **Kol reikia laboratorijos rezultatų, netrinkite katalogo `eval-results`.**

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
