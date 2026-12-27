# Laboratorijos bandymai

Virtualiųjų mašinų laboratorijoje vykdomos atakos, kurių pradžios ir pabaigos laikas užrašomas (etaloninis žymėjimas, angl. *ground truth*). Taip gauti duomenys papildo viešus AIT-LDS ir OTRF rinkinius. Virtualiosios mašinos žurnalus siunčia į tą patį kolektorių, todėl jo keisti nereikia. Kode minimi RQ1–RQ4 atitinka darbo tyrimo klausimus TK1–TK4, o vertinimo metodika aprašyta darbo 4.1 poskyryje.

Išsamesnis aprašas anglų kalba, įskaitant virtualiosios mašinos sukūrimą, pateiktas faile [QUICKSTART.en.md](QUICKSTART.en.md).

Programai peržiūrėti šių bandymų kartoti nereikia. Jiems reikia Linux kompiuterio su „libvirt“, trijų virtualiųjų mašinų ir bent 25 valandų stebėjimo be atakų. Matavimus su viešais rinkiniais galima pakartoti be laboratorijos pagal [vertinimo aprašą](../docs/vertinimas.md).

## Virtualiosios mašinos

| Mašina | Paskirtis | Atmintis | Pastabos |
| --- | --- | --- | --- |
| `collector` | Kolektorius (šis projektas) | – | Veikia pagrindiniame kompiuteryje: `docker compose --profile anomaly --profile endpoints up -d` |
| `win11-lab` | Windows 10 arba 11 darbo vieta (darbo bandymuose – Windows 10) | 4 GB | „Sysmon“ ir „Alloy“ agentas, siunčiantis Security, Sysmon ir PowerShell įvykius |
| `linux-target` | Linux serveris, kuris atakuojamas | 2 GB | sshd, „rsyslog“ per TLS ir auditd (syslog įskiepis) |
| `kali` | Atakuojantis kompiuteris | 2 GB | hydra, nmap |

Naudojamas libvirt NAT tinklas (dažniausiai `192.168.122.0/24`), o kolektorius pasiekiamas tilto adresu `192.168.122.1`. Parengę kiekvieną virtualiąją mašiną, padarykite momentinę jos kopiją, kad bandymus būtų galima kartoti.

Rengiant mašinas, joms reikia interneto ryšio. Pagrindiniame kompiuteryje veikiantis „Docker“ gali jį užblokuoti. Tokiu atveju įvykdykite `iptables` komandas iš [QUICKSTART.en.md](QUICKSTART.en.md) 1 dalies ir kartokite jas po kiekvieno pagrindinio kompiuterio paleidimo iš naujo.

## 1. Sertifikatai

Pirmiausia sukurkite `.env` failą su slaptažodžiais ([aprašas](../docs/diegimas.md#demonstracinis-režimas)).

```bash
tools/gen-certs.sh ca
tools/gen-certs.sh server 192.168.122.1      # kolektoriaus adresas sertifikate
tools/gen-certs.sh client win11-lab          # certs/clients/win11-lab.{crt,key}, įtraukiamas į mazgo sąrašą
cp config/syslog-ng/conf.d/tls.conf.example config/syslog-ng/conf.d/tls.conf
docker compose --profile anomaly --profile endpoints up -d
docker compose restart syslog-ng alloy-gateway   # jei sistema jau veikė
```

Į `win11-lab` katalogą `C:\bakalauras-certs` nukopijuokite `certs/ca.crt`, `certs/clients/win11-lab.crt` (pavadinimu `client.crt`) ir `certs/clients/win11-lab.key` (pavadinimu `client.key`). Į `linux-target` nukopijuokite `certs/ca.crt` pavadinimu `/etc/ssl/certs/bakalauras-ca.crt`. Į abi mašinas perkelkite ir projekto katalogus `lab/` bei `onboarding/`, išlaikydami jų tarpusavio išdėstymą, nes mašinos rengiamos tais pačiais scenarijais kaip kiti prijungiami kompiuteriai (žr. [diegimo aprašą](../docs/diegimas.md#kompiuterių-prijungimas)). Į `kali` pakanka perkelti `lab/`.

Toliau Windows komandos vykdomos kataloge `lab\windows`, Linux ir Kali – kataloge `lab`, o kolektoriaus – pagrindiniame projekto kataloge.

## 2. Virtualiųjų mašinų parengimas

```powershell
# win11-lab (administratorius): onboarding/windows/install.ps1 („Sysmon“, audito politika, „Alloy“) ir Atomic Red Team
powershell -ExecutionPolicy Bypass -File provision.ps1 -Collector 192.168.122.1 -CertDir C:\bakalauras-certs
```

```bash
# linux-target (root): sshd ir onboarding/linux/setup.sh („rsyslog“ per TLS 6514, auditd syslog įskiepis)
sudo COLLECTOR=192.168.122.1 CA_FILE=/etc/ssl/certs/bakalauras-ca.crt ./linux/provision.sh
```

Skydelio (`:8080`) įrenginių puslapyje turi atsirasti `win11-lab` ir `linux-target`. Windows įrašus rasite „Grafana“ puslapyje „Explore“ įvykdę užklausą `{job="windows"}`, o Linux auditd įrašus – užklausą `{job="syslog", host="linux-target"} |= "type="`.

## 3. Demonstracinio srauto išjungimas

Bandymų metu demonstracinis srautas turi būti išjungtas, kad sugeneruotos eilutės nepakeistų statistinio sluoksnio istorijos ir klaidingų įspėjimų dažnio.

```bash
SYNTHETIC_TRAFFIC=false docker compose up -d dashboard
```

## 4. Stebėjimas be atakų (klaidingi įspėjimai)

Klaidingų įspėjimų dažniui (FPR) įvertinti 24–48 val. vykdoma tik įprasta veikla. Pirmoji valanda skirta statistinio sluoksnio istorijai sukaupti, todėl pakanka 25 val. Prieš pradėdami:

- užbaikite „Windows Update“ diegimą (jei reikia, paleiskite mašiną iš naujo) ir pristabdykite tolesnius naujinimus, nes automatinis paleidimas iš naujo nutraukia `benign.ps1`;
- nukopijuokite į virtualiąją mašiną naujausią `benign.ps1` ir padarykite momentinę jos kopiją.

Stebėjimo metu prie mašinos nesijunkite. Nuotolinis „PowerShell“ su `-EncodedCommand` pats sukelia `win_suspicious_powershell` įspėjimą.

```powershell
powershell -ExecutionPolicy Bypass -File benign.ps1 -DurationSeconds 90000   # win11-lab, iš konsolės
```

```bash
DURATION=90000 ./linux/benign.sh                                             # linux-target
```

Šis laikotarpis atakų intervalų neturi, todėl eksportuojamas pagal laiką (`--start` ir `--end`, žr. 6 dalį).

## 5. Atakos su etaloniniu žymėjimu

```powershell
# win11-lab (administratorius): 1) tik testų planas (testai nevykdomi). Peržiūrėkite jį ir užfiksuokite prieš bandymą
powershell -ExecutionPolicy Bypass -File run-atomics.ps1 -OutDir C:\lab-results -PlanOnly
# 2) vertinamas bandymas; -ExcludeFile: iš anksto atmesti netinkami testai („<guid>  # priežastis“)
powershell -ExecutionPolicy Bypass -File run-atomics.ps1 -OutDir C:\lab-results -ExcludeFile exclude-workgroup.txt
```

Prieš pirmą bandymą Kali sistemoje išskleiskite slaptažodžių sąrašą: `sudo gunzip /usr/share/wordlists/rockyou.txt.gz`. `TARGET` – `linux-target` mašinos IP adresas.

```bash
# kali: atakos prieš Linux taikinį (administratoriaus teisių reikia „nmap“ SYN skenavimui)
sudo TARGET=192.168.122.50 ./kali/attacks.sh
```

Bandymo eiga (`run-atomics.ps1`):

- Vienas laiko intervalas skirtas vienam Atomic Red Team testui (`-TestGuids`).
- Testams reikalingi failai atsiunčiami prieš matuojamą laikotarpį, po to dar laukiama `-SettleMinutes` (10 min.).
- Slaptažodžių spėjimo (4625) ir aplinkos tyrinėjimo testai atskiriami `-BurstGapSeconds` (330 s) pertraukomis, nes jų taisyklės skaičiuoja 5 min. įvykius. T1087.001 ir T1033 vykdomos kaip vienas `discovery-phase` scenarijus.
- T1070.001 vykdoma paskutinė, nes ji išvalo saugumo žurnalą.
- Rezultatai įrašomi į `ground_truth-*.json`, `defender-*.json` („Windows Defender“ aptikimai), `excluded-*.json` ir `attire-*/`. Technika, kurios aprašą pašalino „Defender“ (pvz., `T1059.001.yaml`), įrašoma į `excluded-*.json`.

Aptiktų atvejų dalis skaičiuojama funkcijoje `metrics.technique_recall`:

- Pasikartojančių įspėjimų epizodas įskaitomas tik jo pradžioje ir tik vienam intervalui. Intervalas baigiasi praėjus 5 min. po testo pabaigos arba prasidėjus kitam to paties kompiuterio testui. Kali atakų intervalai, kuriuose vietoj vardo nurodytas IP adresas, tinka bet kuriam kompiuteriui.
- Atvejis laikomas aptiktu, kai įspėjime nurodyta ta pati technika arba jos potipis (pvz., T1110.001, kai testo technika yra T1110). Jei nurodyta tik bendresnė technika (pvz., T1110 vietoj T1110.003), aptikimas žymimas kaip dalinis ir į aptiktų atvejų dalį neįskaitomas.
- Neaptikti testai, kuriems trūko būtinųjų sąlygų (`prereqs=not_met`) arba kuriuos užfiksavo „Defender“, į vardiklį neįtraukiami.
- Pateikiama aptiktų atvejų dalis (bendra ir kiekvienos technikos) su Clopperio–Pearsono 95 % pasikliautinuoju intervalu ir technikų, kurioms yra taisyklės, atkūrimo vidurkis. Vidurkiui intervalas neskaičiuojamas.

Failus `ground_truth-*.json` ir `defender-*.json` (Windows) bei `ground_truth.jsonl` (Kali) nukopijuokite į kolektoriaus katalogą `eval-results/lab-win/raw-<laikas>/`. Katalogus iš anksto sukurkite patys (`mkdir -p datasets eval-results/lab-win/raw-<laikas>`), kad jie priklausytų jums, o ne „Docker“, ir vertinimo konteineris galėtų į juos rašyti. Jei jūsų naudotojo numeris (`id -u`) ne 1000, `.env` faile nustatykite `EVAL_UID` ir `EVAL_GID`.

## 6. Žymėjimo sujungimas ir vertinimas

Komandas vykdykite po vieną, nes kitas kartu įklijuotas komandas gali perimti pirmosios paleistas konteineris.

```bash
# Vienas ground_truth.json iš visų šaltinių
RAW=eval-results/lab-win/raw-20261102-150351
python3 lab/collect_ground_truth.py $RAW/ground_truth.json \
    $RAW/ground_truth-*.json $RAW/defender-*.json $RAW/ground_truth.jsonl

# „Loki“ prievadas neatveriamas, todėl eksportuojama ir atkartojama „evaluator“ konteineryje.
# Eksportuokite tik praėjus 30 min. po paskutinio testo (numatytoji atsarga).
docker compose --profile eval run --rm -v "$PWD/lab:/lab:ro" --entrypoint python evaluator \
    /lab/export_run.py --dataset lab-win --ground-truth /results/lab-win/raw-20261102-150351/ground_truth.json \
    --live-loki http://loki:3100 --eval-loki http://loki-eval:3100 --results /results --datasets /datasets
# Stebėjimui be atakų nurodykite kitą rinkinio vardą (--dataset lab-benign), o vietoj --ground-truth –
# --start 2026-11-03T08:00:00Z --end 2026-11-04T09:00:00Z (laikas su zona). Tuo pačiu vardu eksportuoti galima tik kartą.

# Kodo versija run.json faile. „Git“ kopijos neturint, šios eilutės nereikia (bus įrašyta „unknown“).
export GIT_SHA=$(git describe --always --dirty)
# Atkartojimas tuo pačiu aptikimo varikliu kaip nuolatinės stebėsenos metu. Žingsnis – 5 s, nes tarp testų tik 20–90 s.
docker compose --profile eval run --rm evaluator run    --dataset lab-win --run-id lab --step 5
docker compose --profile eval run --rm evaluator score  --dataset lab-win --run-id lab
docker compose --profile eval run --rm evaluator report --dataset lab-win --run-id lab
```

`score` ekrane parodo kiekvieno sluoksnio tikslumą, atkūrimą, F1 ir FPR pagal detektoriaus ciklus. 5 min. langų rodikliai, aptiktų atvejų dalis pagal technikas ir įspėjimų skaičius prieš slopinimą ir po jo įrašomi į `metrics.json`. `report` sukuria LaTeX lenteles (`tables.tex`) ir laiko juostos grafiką (`timeline.pdf`).

## 7. Išteklių matavimas (RQ4)

Prieš matuodami sustabdykite `loki-eval` (`docker compose stop loki-eval`), nes vertinimo „Loki“ nėra nuolat veikiančios sistemos dalis.

```bash
# Be prijungtų kompiuterių
DURATION=1800 OUT=res-base.csv tools/measure_resources.sh
# Su Windows ir „Sysmon“ telemetrija
DURATION=1800 OUT=res-sysmon-full.csv tools/measure_resources.sh
```

Palyginus vidutinę atmintį ir „Loki“ srautų skaičių, matyti, kiek išteklių reikia kompiuterių telemetrijai ir ar sistema neviršija 2 GB ribos.

## Failai

| Failas | Paskirtis |
| --- | --- |
| `windows/provision.ps1` | Iš `-CertDir` failų parengia paketą, paleidžia `onboarding/windows/install.ps1` („Sysmon“, audito politika, scenarijų registravimas, „Alloy“) ir įdiegia Atomic Red Team |
| `../onboarding/windows/config.alloy` | „Alloy“ agento konfigūracija: Security, Sysmon ir PowerShell įvykiai siunčiami į 3500 prievadą |
| `windows/run-atomics.ps1` | Vykdo po vieną ATT&CK technikos testą, rašo etaloninį žymėjimą ir „Defender“ aptikimus, su `-PlanOnly` parengia tik planą |
| `windows/benign.ps1` | Įprasta Windows veikla klaidingiems įspėjimams vertinti |
| `windows/exclude-workgroup.txt` | Iš anksto atmesti testai, netinkami kompiuteriui be domeno |
| `plans/` | Prieš bandymą užfiksuotas testų planas ir atmestų testų sąrašas |
| `linux/provision.sh` | Taikinyje įdiegia sshd ir paleidžia `onboarding/linux/setup.sh` |
| `linux/benign.sh` | Įprasta Linux veikla klaidingiems įspėjimams vertinti |
| `kali/attacks.sh` | hydra ir nmap atakos su etaloniniu žymėjimu |
| `collect_ground_truth.py` | Sujungia etaloninio žymėjimo failus ir testams priskiria „Defender“ aptikimus |
| `export_run.py` | Pasirinkto laikotarpio žurnalus perkelia į `loki-eval`, kad juos būtų galima atkartoti |
