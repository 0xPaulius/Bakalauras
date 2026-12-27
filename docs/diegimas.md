# Diegimas ir priežiūra

Šis aprašas skirtas sistemos administratoriui. Jame pateiktos komandos visai sistemai paleisti, kompiuteriams prijungti ir sistemai prižiūrėti. Jos vykdomos pagrindiniame projekto kataloge. Išsamūs vadovai pateikti darbo 4 priede. Jei norite tik peržiūrėti programą, pakanka [demonstracijos](../README.md#demonstracija), kuri veikia ir Windows bei macOS kompiuteriuose.

- [Architektūra](#architektūra)
- [Demonstracinis režimas](#demonstracinis-režimas)
- [Gamybinis režimas](#gamybinis-režimas)
- [Kolektorius Windows arba macOS kompiuteryje](#kolektorius-windows-arba-macos-kompiuteryje)
- [Tinklo įrenginiai ir serveriai](#tinklo-įrenginiai-ir-serveriai)
- [Kompiuterių prijungimas](#kompiuterių-prijungimas)
- [Skydelis](#skydelis)
- [Išteklių poreikis](#išteklių-poreikis)

## Architektūra

```
  Tinklo įrenginiai,          Linux kompiuteriai          Windows kompiuteriai
  serveriai (syslog)          (rsyslog, auditd)           (Sysmon, Alloy agentas)
         │ UDP/TCP 514               │ TLS 6514                   │ HTTPS 3500 (mTLS)
         └─────────────┬─────────────┘                            ▼
                       ▼                            ┌───────────────────────────┐
             ┌───────────────────┐                  │ telemetrijos priėmimo     │
             │     syslog-ng     │                  │ mazgas (alloy-gateway)    │
             └─────────┬─────────┘                  └─────────────┬─────────────┘
                       │ failai                                   │
                       ▼                                          │
             ┌───────────────────┐                                │
             │ Alloy kolektorius │                                │
             └─────────┬─────────┘                                │
                       ▼                                          │
             ┌───────────────────┐                                │
             │       Loki        │◄───────────────────────────────┘
             └─┬───────┬───────┬─┘
               │       │       └──────────────────────┐
               ▼       ▼                              ▼
        ┌─────────┐ ┌──────────────────┐ įspėjimų ┌──────────────────┐
        │ Grafana │ │   Anomalijų      │ istorija │ Valdymo skydelis │
        │  :3000  │ │   detektorius    ├─────────►│      :8080       │
        └─────────┘ └──────────────────┘          └──────────────────┘
```

## Demonstracinis režimas

Reikia Linux kompiuterio su „Docker Engine“ ir „Docker Compose“ (2.24 ar naujesne versija). Sertifikatams kurti naudojama „OpenSSL“.

```bash
cp .env.example .env            # vietoj CHANGE_ME įrašykite „Grafana“ ir skydelio slaptažodžius
tools/gen-certs.sh ca
tools/gen-certs.sh server 192.168.1.10          # kolektoriaus IP adresas
docker compose --profile anomaly up -d
```

Jei `.env` failo nėra arba slaptažodžiai jame tušti, „Docker Compose“ sistemos nepaleidžia. Sertifikatus sukurkite prieš pirmą paleidimą, nes kitaip „Docker“ sukurs tuščią katalogą `certs/server`. Be parinkties `--profile anomaly` paleidžiama sistema be detektoriaus.

| Sąsaja | Adresas | Naudotojas | Slaptažodis |
| --- | --- | --- | --- |
| Valdymo skydelis | http://localhost:8080 | `DASHBOARD_ADMIN_USER` reikšmė (`admin`) | `DASHBOARD_ADMIN_PASSWORD` reikšmė |
| Grafana | http://localhost:3000 | `admin` | `GF_SECURITY_ADMIN_PASSWORD` reikšmė |

„Loki“ prievadas kompiuterio tinkle neatveriamas, todėl saugyklą pasiekia tik sistemos paslaugos.

Šiuo režimu skydelis pats generuoja keturių demonstracinių įrenginių (MacBook, Windows 11, maršrutizatoriaus ir žiniatinklio serverio) srautą, todėl pirmieji duomenys grafikuose pasirodo maždaug per 30 s. Komanda `./demo.sh attack ssh|fw|full` sugeneruoja slaptažodžių spėjimo, ugniasienės blokavimų arba jungtinės atakos žurnalus (reikia `curl` ir `jq`). Įspėjimas pasirodo per 10–15 s.

Laboratorijoje Windows mašinoje vykdomi Atomic Red Team testai ([lab/windows/run-atomics.ps1](../lab/windows/run-atomics.ps1)), o Linux serveris atakuojamas iš Kali Linux virtualiosios mašinos ([lab/kali/attacks.sh](../lab/kali/attacks.sh)).

## Gamybinis režimas

```bash
./setup-collector.sh 192.168.1.10   # nekintamas kolektoriaus IP adresas
```

Scenarijus sukuria `.env` failą su atsitiktiniais slaptažodžiais (jei jų dar nėra) ir sertifikatus, įjungia syslog priėmimą per TLS (6514 prievadas), parengia Windows ir Linux diegimo paketus ir paleidžia sistemą su [docker-compose.prod.yml](../docker-compose.prod.yml) nustatymais. Gamybiniu režimu demonstracinio srauto ir demonstracinių įrenginių nėra, detektorius žurnalus tikrina kas 60 s, o „Grafana“ ir „Alloy“ nesiunčia naudojimo statistikos. Jei sistema anksčiau veikė demonstraciniu režimu, jo įrenginius ištrinkite puslapyje „Įrenginiai“.

Scenarijui reikia `openssl`, `curl` ir `python3`, o pirmą kartą – ir interneto ryšio. Pabaigoje jis parodo skydelio ir „Grafana“ adresus bei sugeneruotus slaptažodžius, kurie saugomi `.env` faile. Jei sistema jau veikė anksčiau, joje lieka ankstesnieji slaptažodžiai, o scenarijus parodo komandas jiems pakeisti.

Į `.env` įrašomos `COMPOSE_FILE` ir `COMPOSE_PROFILES` reikšmės, todėl ir vėlesnės `docker compose` komandos naudoja tuos pačius nustatymus. Scenarijų galima vykdyti pakartotinai. Norėdami grįžti prie demonstracinio srauto, ištrinkite šias dvi eilutes iš `.env` ir vykdykite `docker compose --profile anomaly up -d`.

Skydelis (`https://192.168.1.10:8080`) ir „Grafana“ (`https://192.168.1.10:3000`) naudoja kolektoriaus sertifikatą. Kad naršyklė neperspėtų, administratorių kompiuteriuose įdiekite `certs/ca.crt` kaip patikimą CA sertifikatą.

### Atnaujinimas

Prieš diegdami naujesnę projekto versiją, sustabdykite „Grafana“ ir nukopijuokite jos tomą.

```bash
docker compose stop grafana
docker run --rm -v kursinis_grafana-data:/from:ro -v "$HOME":/to alpine tar -C /from -czf /to/grafana-data.tgz .
```

Kopija `grafana-data.tgz` įrašoma į jūsų namų katalogą. Joje yra ir „Grafana“ paskyrų duomenys, todėl laikykite ją saugiai. Tada išskleiskite naują versiją ir į jos katalogą perkelkite `.env` failą ir `certs/` katalogą. Ankstesnio `tls.conf` failo neperkelkite, nes jame gali trūkti naujos versijos nustatymų. Naujame kataloge vykdykite `cp config/syslog-ng/conf.d/tls.conf.example config/syslog-ng/conf.d/tls.conf`, o po to – `docker compose up -d --build`.

Naujesnė „Grafana“ versija gali negrįžtamai pakeisti savo duomenų bazės struktūrą. Pavyzdžiui, su 13.4 versijos pakeista baze 11.5 versija nebepasileidžia, todėl grįžti galima tik atkūrus šią kopiją. Tomų vardai prasideda `COMPOSE_PROJECT_NAME` reikšme iš `.env` failo. Pagal numatytuosius nustatymus tai `kursinis`, nes projektas pradėtas kursiniame darbe.

### Kolektorius Windows arba macOS kompiuteryje

Kolektorius veikia tik Linux sistemoje: `setup-collector.sh` ir `tools/gen-certs.sh` naudoja Linux komandų parinktis, o `docker-compose.yml` prijungia Linux sistemos failus. Windows ar macOS kompiuteryje sukurkite Linux virtualiąją mašiną ir kolektorių diekite joje. Projekto keisti nereikia.

- **Virtualizacija.** Programa turi paleisti mašiną ir tada, kai prie kompiuterio niekas neprisijungęs. „Windows 10“ ir „Windows 11“ „Pro“, „Enterprise“ ir „Education“ leidimai turi „Hyper-V“, o „Windows Home“ kompiuteryje naudokite „VMware Workstation Pro“ (17 ar naujesnę versiją). „Mac“ kompiuteryje „Parallels Desktop“ (nuo 20 versijos), „VMware Fusion“ ir „UTM“ tokio nustatymo neturi. Prie „Mac“ kas nors turi būti nuolat prisijungęs, todėl kolektoriui jis mažai tinka.
- **Virtualioji mašina.** „Ubuntu Server“ 24.04 LTS arba 26.04 LTS, 2 procesoriaus branduoliai (rekomenduojama 4), 4 GB atminties ir bent 20 GB disko. Jei žurnalų daug, disko reikia daugiau, nes jie saugomi 30 dienų. Diegdami pažymėkite „Install OpenSSH server“, o sąraše „Featured server snaps“ „docker“ nežymėkite, nes „Docker“ diegiamas iš „Ubuntu“ paketų.
- **Tinklas.** Pasirinkite tilto režimą (angl. *bridged*, „Hyper-V“ – išorinį virtualųjį jungiklį), ne NAT. Tada mašina gauna savo adresą įmonės tinkle ir kompiuteriai žurnalus siunčia tiesiai į ją. Maršrutizatoriuje skirkite jai nekintamą IP adresą (DHCP rezervaciją), nes adresas įrašomas į sertifikatus. Kompiuterį geriau jungti laidu, nes per „Wi-Fi“ tilto režimas gali neveikti.
- **Paleidimas kartu su kompiuteriu.** „Hyper-V“ virtualiosios mašinos nustatyme „Automatic Start Action“ pasirinkite „Always start this virtual machine automatically“. „VMware Workstation Pro“ bibliotekoje dešiniuoju pelės klavišu spustelėkite „My Computer“, pasirinkite „Configure Auto Start VMs“ ir pažymėkite mašiną, o lange `services.msc` paslaugai „VMware Autostart Service“ nustatykite „Automatic“. Tada mašina pasileis ir po Windows naujinimų, net jei niekas neprisijungė. Kompiuteris neturi užmigti.

Virtualiojoje mašinoje vykdykite šias komandas.

```bash
sudo apt update && sudo apt install -y docker.io docker-compose-v2 docker-buildx unzip
sudo usermod -aG docker "$USER"     # po šios komandos atsijunkite ir vėl prisijunkite
unzip programos_kodas_Paulius_Turauskas.zip && cd programos_kodas_Paulius_Turauskas
./setup-collector.sh 192.168.1.10   # virtualiosios mašinos IP adresas
```

Archyvą išskleiskite pačioje virtualiojoje mašinoje, nes Windows kompiuteryje išskleisti failai praranda vykdymo teises ir scenarijai nepasileidžia.

`.env` ir `certs/` kopiją (su CA raktu `certs/ca.key`) laikykite už virtualiosios mašinos ribų, pvz., šifruotoje USB atmintinėje. Be CA rakto nesukursite naujų sertifikatų ir paketų, o sukūrus naują CA, paketus tektų iš naujo įdiegti visuose kompiuteriuose. Atkurdami kolektorių, šiuos failus grąžinkite prieš paleisdami `setup-collector.sh`, nes be `certs/ca.key` jis sukurtų naują CA.

Šie žingsniai išbandyti 2026-12-24 naujose „Ubuntu Server“ 24.04 ir 26.04 virtualiosiose mašinose (QEMU/KVM). `setup-collector.sh` kartu su atvaizdų atsiuntimu truko 72 s (sparčiu interneto ryšiu), o kolektorius užėmė apie 6 GB disko. Paleidus mašiną iš naujo su 2 branduoliais ir 4 GB atminties, visos paslaugos vėl veikė po 39 s, niekam neprisijungus, o visa mašina be apkrovos naudojo apie 1 GB atminties. Neišbandytas diegimas iš ISO failo, „Hyper-V“ ir „VMware“ nustatymai bei „Mac“ su „Apple“ M procesoriumi (jam skirtas arm64 versijas turi visi naudojami atvaizdai).

„Docker Desktop“ ir WSL 2 kolektoriui netinka. Pagal numatytuosius nustatymus be naudotojo prisijungimo jie nepasileidžia, o WSL 2 naudoja NAT ir iš įmonės tinklo tiesiogiai nepasiekiamas.

Jei per pastarąsias 5 min. negauta nė vieno žurnalo įrašo (pvz., dar neprijungtas nė vienas kompiuteris), viršutinėje skydelio juostoje rodoma „Yra trikdžių“.

## Tinklo įrenginiai ir serveriai

Kolektorius per 514 prievadą (UDP ir TCP) priima RFC 3164 ir RFC 5424 formatų syslog pranešimus. RFC 5424 pranešimo struktūriniai duomenys (angl. *structured data*) neišsaugomi, įrašomas tik pranešimo tekstas.

Linux serveryje su „rsyslog“ į `/etc/rsyslog.conf` įrašykite vieną iš šių eilučių ir paleiskite paslaugą iš naujo (`sudo systemctl restart rsyslog`).

```
*.* @@192.168.1.10:514    # TCP
*.* @192.168.1.10:514     # UDP
```

„MikroTik“ maršrutizatoriuje vykdykite šias komandas. Jos parengtos pagal [gamintojo dokumentaciją](https://manual.mikrotik.com/docs/diagnostics-monitoring-and-troubleshooting/log/), o su tikru maršrutizatoriumi neišbandytos.

```
/system/logging/action/set remote remote=192.168.1.10 remote-log-format=syslog
/system/logging/add topics=info action=remote
/system/logging/add topics=warning action=remote
/system/logging/add topics=error action=remote
/system/logging/add topics=critical action=remote
```

Senesnėse „RouterOS“ versijose vietoj `remote-log-format=syslog` nurodykite `bsd-syslog=yes`. Kad detektorius matytų ugniasienės blokavimus, `drop` taisyklėms įjunkite registravimą su priešdėliu `DROP` (`log=yes log-prefix=DROP`).

Abiem atvejais srautas nešifruojamas, todėl jį siųskite tik vidiniu tinklu. TLS palaikančius Linux kompiuterius prijunkite toliau aprašytu paketu.

## Kompiuterių prijungimas

Windows kompiuteriai gauna vieną diegimo paketą su „Sysmon“ ir „Grafana Alloy“ agentu, kuris įvykius per mTLS siunčia į telemetrijos priėmimo mazgą (3500 prievadas). Pagal numatytuosius nustatymus visi kompiuteriai naudoja tą patį kliento sertifikatą `fleet`, o mazgas priima tik sertifikatus iš savo sąrašo (`certs/server/clients.pem`).

Linux kompiuteriams papildomo agento nereikia. Jų „rsyslog“ ir auditd syslog įskiepis žurnalus per TLS siunčia į „syslog-ng“ (6514 prievadas), todėl jiems taikomos ir SSH taisyklės. Linux pakete privačiųjų raktų nėra, tik CA sertifikatas. Įdiegęs paketą, scenarijus patikrina, ar „rsyslog“ prisijungė prie kolektoriaus. Paketas išbandytas „Ubuntu“ 24.04 ir 26.04 sistemose.

### Vieną kartą kolektoriuje

Šiuos veiksmus atlieka `./setup-collector.sh`. Juos galima atlikti ir rankiniu būdu, tačiau taip gamybinis režimas neįjungiamas: lieka demonstracinis srautas ir HTTP. Todėl organizacijoje naudokite scenarijų.

```bash
tools/gen-certs.sh ca
tools/gen-certs.sh server 192.168.1.10
cp config/syslog-ng/conf.d/tls.conf.example config/syslog-ng/conf.d/tls.conf   # syslog per TLS
tools/gen-certs.sh bundle 192.168.1.10        # certs/bundles/bakalauras-windows.zip ir bakalauras-linux.tar.gz
docker compose --profile anomaly --profile endpoints up -d
docker compose restart syslog-ng alloy-gateway   # jei sistema jau veikė, kad perskaitytų naujus failus
```

Komanda `bundle` parodo `bundle-id`, kurio reikia „Intune“ aptikimo taisyklei. Konteineriams prieinamas tik katalogas `certs/server/`, kuriame CA rakto nėra. Pirmą kartą kuriant paketus reikia interneto: „Alloy“ (tikrinama pagal leidimo `SHA256SUMS`), „Sysmon“ ir „SwiftOnSecurity“ konfigūracija išsaugomi kataloge `certs/bundles/cache/`. Kad nauji paketai turėtų naujesnę „Sysmon“ versiją, ištrinkite jame esantį failą `Sysmon.zip`. Jau prijungtame kompiuteryje paketas pakeičia tik „Sysmon“ konfigūraciją, todėl norėdami atnaujinti ir programą, pirmiausia pašalinkite ankstesnį paketą (`install.ps1 -Uninstall`).

### Kiekviename kompiuteryje

```powershell
# Windows: administratoriaus „PowerShell“, išskleidus bakalauras-windows.zip
cd bakalauras-windows
powershell -ExecutionPolicy Bypass -File install.ps1               # -NoSysmon: „Sysmon“ nediegti
powershell -ExecutionPolicy Bypass -File install.ps1 -Uninstall    # -KeepSysmon: „Sysmon“ palikti
```

Kol scenarijus veikia, kompiuterio neišjunkite. Jei tuo metu dingtų elektra, Windows galėtų nebepasileisti, nes „Sysmon“ tvarkyklė įkeliama kartu su ja.

Be „Sysmon“ siunčiami tik „Security“ ir „PowerShell“ žurnalų įvykiai. Jei „Sysmon“ kompiuteryje jau naudojate kitam tikslui, paketą diekite su `-NoSysmon`, o šalinkite su `-KeepSysmon`. Kitaip scenarijus pakeis jos konfigūraciją, o šalindamas paketą pašalins ir ją. Jei kitam tikslui jau naudojate „Grafana Alloy“, šio paketo nediekite, nes jis pakeičia agento nustatymus.

Jei domene audito politiką nustato grupės strategija, ji pakeičia scenarijaus nustatymus. Tada joje įjunkite sėkmingų ir nesėkmingų įvykių registravimą subkategorijose „Logon“, „User Account Management“, „Security Group Management“ ir „Audit Policy Change“.

Šalinant paketą, audito politika ir „PowerShell“ scenarijų registravimas lieka įjungti. Prireikus juos išjunkite patys. Taip pat lieka aplankas `C:\ProgramData\GrafanaLabs`, kuriame įrašyta, iki kurio įvykio agentas perskaitė žurnalus. Paketas išbandytas Windows 11 (26H2) ir Windows 10 (22H2) sistemose: įdiegtas, atnaujintas, pašalintas ir paleistas SYSTEM teisėmis. Domene ir su „Intune“ jis nebandytas.

```bash
# Linux (Debian, Ubuntu, RHEL, Fedora)
tar xzf bakalauras-linux.tar.gz && cd bakalauras-linux && sudo ./setup.sh
```

macOS kompiuteriui skirta instrukcija rodoma skydelyje, paspaudus „Prijungti kompiuterį“. Su „Mac“ kompiuteriu ji neišbandyta.

Paketą paleidus dar kartą, atnaujinama versija, adresas arba sertifikatas. Jei kolektorius nepasiekiamas, scenarijai tik įspėja. Windows agentas siuntimą kartoja, kol pristato, o „rsyslog“ kaupia žurnalus diske (iki 1 GB). Taisyklės tikrina paskutinių 5 min. įvykius, o Windows įrašai saugomi su įvykio (ne gavimo) laiku. Todėl vėliau pristatyti Windows įvykiai lieka saugykloje, bet įspėjimų nesukelia. Senesnių nei 7 dienų įvykių saugykla nepriima, todėl ilgiau neprisijungusio kompiuterio seniausi įvykiai prarandami. Po kelių minučių kompiuteris pats atsiranda skydelio žemėlapyje. Windows įrašų etiketės yra `{job="windows", host="<kompiuterio vardas>"}`, Linux – `{job="syslog", host="<kompiuterio vardas>"}`. Windows diegimo žurnalas yra `C:\Windows\Temp\bakalauras-install.log`. Jei aplanką `C:\ProgramData\Bakalauras` atveriate „File Explorer“ lange ir spustelite „Continue“, Windows jūsų paskyrai suteikia teises į jį. Tada scenarijus paketo nebeatnaujina, kol šio aplanko neištrinate.

### Atšaukimas ir keitimas

- **Atskiras sertifikatas** nešiojamajam ar asmeniniam kompiuteriui sukuriamas komanda `tools/gen-certs.sh bundle 192.168.1.10 laptop-07`. Paketas įrašomas į `certs/bundles/laptop-07/`. Po to paleiskite mazgą iš naujo (`docker compose restart alloy-gateway`), nes kitaip jis naujo sertifikato nepriims. Vardai turi būti neutralūs, nes sąraše esančių sertifikatų vardus mato kiekvienas, kas jungiasi prie 3500 prievado.
- **Atšaukimas** atliekamas komanda `tools/gen-certs.sh revoke laptop-07 && docker compose restart alloy-gateway`. Sąrašas perskaitomas tik paleidžiant mazgą. `revoke fleet` atjungia visus bendrą sertifikatą naudojančius kompiuterius.
- **Bendro sertifikato keitimas** reikalingas jam nutekėjus arba baigiantis 825 dienų galiojimui. Sukurkite paketą su nauju vardu (`bundle 192.168.1.10 fleet-2`) ir paleiskite mazgą iš naujo. Nuo tada jis priima abu sertifikatus, todėl naują paketą galima platinti palaipsniui. Atnaujinę visus kompiuterius, atšaukite seną sertifikatą (`revoke fleet`) ir dar kartą paleiskite mazgą iš naujo.
- **Agentas su atšauktu sertifikatu** klaidos nerodo ir siuntimą kartoja toliau. Jo kompiuterio IP adresas ir įrašas `certificate signed by unknown authority` matomi mazgo žurnale: `docker compose logs alloy-gateway | grep "TLS handshake error"`.

### Diegimas daugelyje kompiuterių

- **GPO.** Išskleistą `bakalauras-windows` katalogą įdėkite į bendrinamą aplanką, į kurį rašyti gali tik administratoriai (pvz., `\\server\bakalauras$`). Skaityti jį turi galėti tik `Domain Computers`, nes jame yra kliento raktas `client.key`. „Computer Configuration“ dalyje atverkite „Policies“, „Windows Settings“, „Scripts“, „Startup“ ir nurodykite programą `powershell.exe` su parametrais `-NoProfile -ExecutionPolicy Bypass -File \\server\bakalauras$\bakalauras-windows\install.ps1`. Scenarijus vykdomas SYSTEM teisėmis kiekvieno paleidimo metu. Tačiau kai veikia greitasis paleidimas („Fast Startup“, paprastai Windows jį įjungia pati), išjungtas ir vėl įjungtas kompiuteris scenarijaus nevykdo. Todėl priskyrę GPO arba pakeitę paketą, kompiuterius paleiskite iš naujo („Restart“).
- **Intune.** „Win32“ programa kuriama iš katalogo komanda `IntuneWinAppUtil -c bakalauras-windows -s install.ps1 -o out`. Diegimo komanda yra `powershell.exe -NoProfile -ExecutionPolicy Bypass -File install.ps1`, šalinimo – ta pati su `-Uninstall`. Vykdykite SYSTEM teisėmis. „Intune“ paleidžia 32 bitų „PowerShell“, o `install.ps1` pats persijungia į 64 bitų. Aptikimo scenarijus: `if ((Get-Content "$env:ProgramData\Bakalauras\bundle-id" -ErrorAction SilentlyContinue) -eq "<bundle-id>") { "OK" }`. Pakeitę paketą, taisyklėje atnaujinkite `bundle-id`, tada „Intune“ įdiegs naują versiją.
- **Ansible.** Paketai išskleidžiami kataloguose, į kuriuos rašyti gali tik administratoriai, o Windows paketas su kliento raktu po diegimo ištrinamas. Šios užduotys pateiktos kaip pavyzdys ir neišbandytos.

  ```yaml
  - ansible.windows.win_copy: { src: certs/bundles/bakalauras-windows.zip, dest: 'C:\Program Files\' }
  - ansible.windows.win_shell: |
      Set-Location $env:ProgramFiles
      Expand-Archive bakalauras-windows.zip . -Force
      powershell -NoProfile -ExecutionPolicy Bypass -File bakalauras-windows\install.ps1
  - ansible.windows.win_file: { path: 'C:\Program Files\bakalauras-windows', state: absent }
  - ansible.windows.win_file: { path: 'C:\Program Files\bakalauras-windows.zip', state: absent }
  - ansible.builtin.unarchive: { src: certs/bundles/bakalauras-linux.tar.gz, dest: /root }
    become: true
  - ansible.builtin.command: /root/bakalauras-linux/setup.sh
    become: true
  ```

### Priežiūra

- Kolektoriaus IP adresas įrašytas serverio sertifikate ir diegimo paketuose. Jam pasikeitus, vykdykite `./setup-collector.sh <naujas IP>`. Scenarijus sukurs naują serverio sertifikatą bei paketus ir iš naujo paleis paslaugas. Kompiuteriams su atskiru sertifikatu paketus sukurkite komanda `tools/gen-certs.sh bundle <naujas IP> <vardas>`. Tada paketus iš naujo įdiekite kompiuteriuose.
- Serverio sertifikatas taip pat galioja 825 dienas, o `setup-collector.sh` jo nepratęsia. Prieš baigiantis galiojimui, vykdykite `tools/gen-certs.sh server <IP>` ir `docker compose restart syslog-ng alloy-gateway dashboard grafana`. Paketų keisti nereikia, nes CA lieka ta pati.
- Prievadus 3500 (Windows agentai), 6514 (Linux ir macOS), 514 ir 1514 (tinklo įrenginiai) atverkite tik vidiniam tinklui, o 8080 (skydelis) ir 3000 („Grafana“) – tik administratorių kompiuteriams. Ribokite juos maršrutizatoriuje ar tinklo ugniasienėje, nes „Docker“ prievadus atveria savo `iptables` taisyklėmis ir kolektoriaus `ufw` jų neriboja. Jei ugniasienė leidžia, apribokite ir tai, kiek syslog jungčių vienu metu gali atverti vienas IP adresas (pvz., iki 10). Kiekvienas syslog prievadas priima iki 100 TCP jungčių, todėl be tokio ribojimo vienas kompiuteris gali užimti jas visas ir neleisti prisijungti kitiems. Syslog siuntėjai neautentifikuojami, todėl jų įrašais galima pasitikėti tik tiek, kiek pasitikima vidiniu tinklu.
- Windows paketo neplatinkite per HTTP, nes jame yra kliento privatusis raktas. Naudokite USB atmintinę, administratorių bendrinamą aplanką, „Intune“ arba „Ansible“.
- Atsarginėje kopijoje laikykite `.env` failą, `certs/` katalogą ir „Docker“ tomus `loki-data`, `anomaly-data`, `dashboard-state` ir `grafana-data`.
- Kad į sistemą būtų siunčiami ir paties kolektoriaus žurnalai bei būsena (kas minutę – procesoriaus, atminties ir disko naudojimas), vykdykite `sudo bash setup-host-syslog-ng.sh`. Scenarijus pakeičia `/etc/syslog-ng/syslog-ng.conf` ir išsaugo ankstesnio failo kopiją. „syslog-ng“ jis pats įdiegia tik „Arch Linux“ sistemoje, o „Ubuntu“ pirmiausia vykdykite `sudo apt install syslog-ng`. Scenarijus išbandytas „Arch Linux“ ir „Ubuntu“ 26.04 sistemose.

## Skydelis

- **Naršyklės.** Naudokite naujausią „Chrome“, „Edge“, „Firefox“ arba „Safari“ versiją. Skydelio stilių naršyklėje sukuria „Tailwind CSS“ 4, todėl senesnės nei „Chrome“ ar „Edge“ 111, „Firefox“ 128 ir „Safari“ 16.4 versijos netinka.
- **Naudotojai.** Pirmasis administratorius sukuriamas paleidžiant sistemą. Paskyros tvarkomos komanda `docker compose exec dashboard python -m app.manage_users` su veiksmu `list`, `add <vardas> --role admin|viewer`, `passwd <vardas>` arba `delete <vardas>`. Slaptažodžiai saugomi kaip scrypt maišos faile `/state/users.json`.
- **Pranešimai.** Pranešimus į pokalbių kanalą siunčia tik skydelis. Puslapyje „Pranešimai“ administratorius nurodo HTTP adresą, žemiausią pavojaus lygį ir įjungia siuntimą. Ryšys patikrinamas mygtuku „Siųsti testą“. Apdorotų įspėjimų identifikatoriai saugomi faile `/state/notify_seen.json`, todėl skydeliui neveikiant sukurti įspėjimai (iki 200 naujausių) išsiunčiami jį paleidus iš naujo. Kanalui neatsakant arba grąžinus HTTP 5xx, 408 ar 429 kodą, siuntimas kartojamas kas 10 s. Pranešimas, į kurį kanalas atsako kitu 4xx kodu, praleidžiamas, o apie tai įrašoma į skydelio žurnalą. Pranešimas gali pasikartoti, jei kanalas jį priėmė, bet skydelis to nesužinojo.
- **Tiesioginiai atnaujinimai.** Kiekvienai SSE jungčiai naršyklė gauna vienkartinį raktą, galiojantį 15 s (`POST /api/stream/ticket`). Sesijos žetonas siunčiamas tik antraštėje, todėl į serverio žurnalą nepatenka.
- **API dokumentacija.** Kuriant sistemą, `/api/docs` ir `/openapi.json` galima įjungti `.env` faile nustačius `DASHBOARD_API_DOCS=true` ir įvykdžius `docker compose up -d dashboard`. Gamybiniu režimu jie išjungti.

## Išteklių poreikis

Kolektoriui reikia bent 2 procesoriaus branduolių (rekomenduojama 4), 2 GB sistemai skirtos atminties (kartu su operacine sistema rekomenduojama 4 GB) ir 20 GB disko. Laboratorijoje septyni sistemos konteineriai kartu vidutiniškai naudojo 535 MiB atminties, o daugiausia – 600 MiB (darbo 18 lentelė, matuota su ankstesnėmis komponentų versijomis).
