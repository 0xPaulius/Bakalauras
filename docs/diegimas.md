# Diegimas ir priežiūra

Šis vadovas skirtas administratoriui, kuris sistemą diegia įmonėje. Programai peržiūrėti pakanka [demonstracijos](../gynimas/README.md). Išsami instrukcija pateikta darbo 4 priede.

Kolektorius yra kompiuteris, kuriame veikia sistema. Jame komandas vykdykite pagrindiniame projekto kataloge, o vietoj `192.168.1.10` rašykite jo IP adresą.

## Režimo pasirinkimas

| | Gamybinis režimas | Demonstracinis režimas |
| --- | --- | --- |
| Paskirtis | Įmonės tinklui stebėti | Sistemai išbandyti su imituojamais (demonstraciniais) įrenginiais |
| Valdymo skydelis | `https://192.168.1.10:8080` | `http://192.168.1.10:8080` |
| „Grafana“ | `https://192.168.1.10:3000` | `http://192.168.1.10:3000` |
| Naudotojo `admin` slaptažodis | Sugeneruojamas diegiant | `Bakalauras-demo`, kol jo nepakeisite |

## Pasirengimas

Kolektorius veikia tik Linux sistemoje. Jei turite tik Windows arba macOS kompiuterį, pirmiausia sukurkite [virtualiąją mašiną](#linux-virtualioji-mašina). Kolektoriui reikia:

- „Docker Engine“, „Docker Compose“ (2.24 ar naujesnės versijos), `openssl`, `curl` ir `python3`;
- 2 procesoriaus branduolių (rekomenduojama 4), 4 GB atminties ir bent 20 GB disko, nes žurnalai saugomi 30 dienų;
- nekintamo IP adreso (rezervuokite jį maršrutizatoriuje), geriausia – atskirame potinklyje (VLAN), nes maršrutizatorius neriboja prieigos iš to paties potinklio;
- interneto ryšio diegimo metu.

Ubuntu sistemoje atlikite šiuos veiksmus:

1. **Įdiekite „Docker“, tada atsijunkite ir vėl prisijunkite.**

   ```bash
   sudo apt update && sudo apt install -y docker.io docker-compose-v2 docker-buildx curl unzip
   sudo usermod -aG docker "$USER"
   ```

2. **Archyvą išskleiskite pačiame kolektoriuje**, nes Windows kompiuteryje išskleisti scenarijai nepasileidžia.

   ```bash
   unzip programos_kodas_Paulius_Turauskas.zip && cd programos_kodas_Paulius_Turauskas
   ```

### Linux virtualioji mašina

„Docker Desktop“ ir WSL 2 kolektoriui netinka, nes paprastai pasileidžia tik prisijungus naudotojui.

- **Programa.** Windows Home kompiuteryje naudokite „VMware Workstation Pro“ (17 ar naujesnę versiją), kituose Windows leidimuose – „Hyper-V“. „Mac“ mažai tinka, nes jame mašina pasileidžia tik prisijungus naudotojui.
- **Operacinė sistema.** Įdiekite Ubuntu Server 24.04 arba 26.04 LTS. Nuimkite žymą nuo „Set up this disk as an LVM group“, nes kitaip sistema gaus tik dalį disko. Pažymėkite „Install OpenSSH server“, o sąraše „Featured server snaps“ nežymėkite „docker“.
- **Tinklas.** Pasirinkite tilto režimą (angl. *bridged*, „Hyper-V“ – išorinį virtualųjį jungiklį), ne NAT.
- **Paleidimas su „Hyper-V“.** Nustatyme „Automatic Start Action“ pasirinkite „Always start this virtual machine automatically“.
- **Paleidimas su „VMware“.** Bibliotekoje dešiniuoju pelės klavišu spustelėkite „My Computer“, pasirinkite „Configure Auto Start VMs“ ir pažymėkite mašiną. Lange `services.msc` paslaugai „VMware Autostart Service“ nustatykite „Automatic“.
- **Kompiuteris.** Prijunkite jį prie tinklo laidu ir išjunkite miego režimą.

Tada mašinoje atlikite 1 ir 2 [pasirengimo](#pasirengimas) žingsnius.

## Gamybinis režimas

1. **Paleiskite diegimo scenarijų.**

   ```bash
   ./setup-collector.sh 192.168.1.10
   ```

   Jis sukuria sertifikatus ir diegimo paketus, paleidžia sistemą ir parodo slaptažodžius. Vėliau juos rasite `.env` faile. Visų septynių paslaugų būsena turi būti „Up“.

2. **Administratorių kompiuteriuose įdiekite `certs/ca.crt` kaip patikimą CA sertifikatą**, kad naršyklė neperspėtų apie nesaugų ryšį.

3. **Atverkite valdymo skydelį ir prisijunkite.** Kol kolektorius negauna žurnalų, viršutinėje juostoje rodoma „Yra trikdžių“.

4. **`.env` failo ir `certs/` katalogo kopiją laikykite ne kolektoriuje**, pvz., šifruotoje USB atmintinėje. Praradus CA raktą `certs/ca.key`, diegimo paketus reikėtų iš naujo įdiegti visuose kompiuteriuose. Atkurdami kolektorių, kopiją grąžinkite prieš paleisdami scenarijų.

5. **Maršrutizatoriuje arba tinklo ugniasienėje apribokite prieigą prie prievadų.** Kolektoriaus `ufw` tam netinka, nes „Docker“ apeina jos taisykles.

   - 3500 (Windows), 6514 (Linux ir macOS), 514 ir 1514 (tinklo įrenginiai) – tik vidiniam tinklui.
   - 8080 (valdymo skydelis) ir 3000 („Grafana“) – tik administratorių kompiuteriams.
   - Jei galima, vienam IP adresui leiskite iki 10 syslog jungčių, nes kitaip vienas kompiuteris gali užimti visas 100.

Jei sistema anksčiau veikė demonstraciniu režimu, joje lieka jūsų nustatyti slaptažodžiai ir demonstraciniai įrenginiai. Įrenginius pašalinkite puslapyje „Įrenginiai“, įjungę „Rodyti neaktyvius“.

Kad grįžtumėte į demonstracinį režimą, iš `.env` ištrinkite eilutes `COMPOSE_FILE` ir `COMPOSE_PROFILES`, tada įvykdykite `docker compose --profile anomaly up -d`.

## Demonstracinis režimas

1. **Sukurkite nustatymų failą.** Jis pakeičia archyvo `.env`, skirtą tik katalogo `gynimas` demonstracijai.

   ```bash
   cp .env.example .env
   ```

2. **Faile `.env` pakeiskite abi `Bakalauras-demo` reikšmes (naudokite tik raides ir skaitmenis).** Šis slaptažodis viešai žinomas, o skydelis ir „Grafana“ pasiekiami iš tinklo.

3. **Sukurkite sertifikatus ir paleiskite sistemą.**

   ```bash
   tools/gen-certs.sh ca
   tools/gen-certs.sh server 192.168.1.10
   docker compose --profile anomaly up -d
   ```

4. **Atverkite valdymo skydelį.** Pirmieji duomenys pasirodo maždaug per 30 s.

5. **Imituokite ataką komanda `./demo.sh attack full`** (reikia `curl` ir `jq`). Įspėjimas pasirodo per 10–15 s.

## Tinklo įrenginiai ir serveriai

Syslog pranešimai priimami per 514 prievadą (UDP ir TCP). Jie nešifruojami, o siuntėjo tapatybė netikrinama, todėl siųskite juos tik vidiniu tinklu.

**Linux serveris su „rsyslog“.** Jei [diegimo paketas](#linux) netinka, į `/etc/rsyslog.conf` įrašykite vieną iš šių eilučių ir įvykdykite `sudo systemctl restart rsyslog`.

```
*.* @@192.168.1.10:514    # TCP
*.* @192.168.1.10:514     # UDP
```

**„MikroTik“ maršrutizatorius.** Įvykdykite šias komandas. Su tikru įrenginiu jos neišbandytos.

```
/system/logging/action/set remote remote=192.168.1.10 remote-log-format=syslog
/system/logging/add topics=info action=remote
/system/logging/add topics=warning action=remote
/system/logging/add topics=error action=remote
/system/logging/add topics=critical action=remote
```

Senesnėse „RouterOS“ versijose vietoj `remote-log-format=syslog` rašykite `bsd-syslog=yes`. Kad detektorius matytų ugniasienės blokavimus, `drop` taisyklėms nustatykite `log=yes log-prefix=DROP`.

## Kompiuterių prijungimas

Gamybiniu režimu diegimo paketai sukuriami kolektoriaus kataloge `certs/bundles/`. Prijungtas kompiuteris po kelių minučių atsiranda skydelio puslapyje „Įrenginiai“.

### Windows

Paketą `bakalauras-windows.zip` perduokite USB atmintinėje arba bendrinamame aplanke, kurį pasiekia tik administratoriai. Pakete yra privatusis raktas, todėl nesiųskite jo per HTTP, o po diegimo paketą ištrinkite iš kompiuterio. Nešiojamiesiems kompiuteriams pirmiausia sukurkite [atskirus paketus](#sertifikatai).

1. **Išskleiskite paketą ir administratoriaus teisėmis paleiskite „PowerShell“.**

2. **Pereikite į katalogą, kuriame yra `install.ps1`, ir įvykdykite šią komandą. Kol ji vykdoma, kompiuterio neišjunkite.** Dingus elektrai, Windows gali nebepasileisti.

   ```powershell
   powershell -ExecutionPolicy Bypass -File install.ps1
   ```

   Pabaigoje turi būti rodoma „Paruošta“.

| Atvejis | Ką daryti |
| --- | --- |
| „Sysmon“ nereikia arba ji jau naudojama kitam tikslui | Pridėkite `-NoSysmon`. Jei „Sysmon“ kompiuteryje nėra, siunčiami tik Security ir PowerShell žurnalų įvykiai. |
| Reikia naujesnės „Sysmon“ versijos | Kolektoriuje ištrinkite `certs/bundles/cache/Sysmon.zip` ir iš naujo sukurkite paketą. Kompiuteryje pašalinkite ankstesnį paketą, tada įdiekite naująjį. |
| „Grafana Alloy“ jau naudojama kitam tikslui | Paketo nediekite, nes jis pakeičia „Alloy“ nustatymus. |
| Audito politiką nustato domenas | Grupės strategijoje įjunkite sėkmingų ir nesėkmingų įvykių registravimą subkategorijose „Logon“, „User Account Management“, „Security Group Management“ ir „Audit Policy Change“. |
| Diegimas nepavyko | Priežastį rasite faile `C:\Windows\Temp\bakalauras-install.log`. |
| Atveriant `C:\ProgramData\Bakalauras`, siūloma spausti „Continue“ | Šio mygtuko nespauskite. Jei jau paspaudėte, prieš atnaujindami paketą ištrinkite šį katalogą. |
| Paketą reikia pašalinti | Pridėkite `-Uninstall`. Kad „Sysmon“ liktų, pridėkite ir `-KeepSysmon`. Audito politika ir PowerShell registravimas lieka įjungti. |

### Linux

Debian, Ubuntu, RHEL arba Fedora sistemoje įvykdykite šią komandą.

```bash
tar xzf bakalauras-linux.tar.gz && cd bakalauras-linux && sudo ./setup.sh
```

Pabaigoje turi būti rodoma `[OK]`.

### macOS

Skydelio puslapyje „Įrenginiai“ paspauskite „Prijungti kompiuterį“, pasirinkite macOS ir vykdykite rodomus nurodymus. Su „Mac“ kompiuteriu jie neišbandyti.

### Jei kolektorius nepasiekiamas

Windows agentas siuntimą kartoja, o Linux kompiuteris įrašus kaupia diske (iki 1 GB). Windows įvykiai, gauti vėliau nei po 5 min., išsaugomi, bet įspėjimų nesukelia, o senesni nei 7 dienų – prarandami.

### Diegimas daugelyje kompiuterių

Šie būdai neišbandyti, todėl pirmiausia paketą įdiekite viename kompiuteryje.

- **GPO.** Išskleistą `bakalauras-windows` katalogą įkelkite į bendrinamą aplanką, kurį skaityti gali tik `Domain Computers`, o keisti – tik administratoriai. Paleisties scenarijui („Computer Configuration“, „Policies“, „Windows Settings“, „Scripts“, „Startup“) nurodykite programą `powershell.exe` ir parametrus `-NoProfile -ExecutionPolicy Bypass -File \\server\bakalauras$\bakalauras-windows\install.ps1`. Priskyrę GPO ir kaskart pakeitę paketą, kompiuterius paleiskite iš naujo („Restart“).
- **„Intune“.** Programą sukurkite komanda `IntuneWinAppUtil -c bakalauras-windows -s install.ps1 -o out` ir vykdykite SYSTEM teisėmis. Diegimo komanda yra `powershell.exe -NoProfile -ExecutionPolicy Bypass -File install.ps1`, šalinimo – ta pati su `-Uninstall`. Aptikimo scenarijus – `if ((Get-Content "$env:ProgramData\Bakalauras\bundle-id" -ErrorAction SilentlyContinue) -eq "<bundle-id>") { "OK" }`. Vietoj `<bundle-id>` įrašykite paketo failo `bundle-id` turinį ir atnaujinkite jį kaskart pakeitę paketą.
- **„Ansible“.** Paketą išskleiskite kataloge, į kurį rašyti gali tik administratoriai, ir paleiskite `install.ps1` arba `setup.sh`.

## Priežiūra

- **Kolektoriaus IP adreso keitimas.** Įvykdykite `./setup-collector.sh <naujas IP>`, o kompiuteriams su atskiru sertifikatu – `tools/gen-certs.sh bundle <naujas IP> <vardas>`. Naujus paketus įdiekite visuose kompiuteriuose (ankstesnių nešalinkite), o tinklo įrenginiuose pakeiskite adresą.
- **Pranešimai į pokalbių kanalą.** Puslapyje „Pranešimai“ nurodykite kanalo HTTP adresą ir žemiausią pavojaus lygį, įjunkite pranešimus ir paspauskite „Išsaugoti“. „Discord“ adreso pabaigoje pridėkite `/slack`. Ryšį patikrinkite mygtuku „Siųsti testą“.
- **Paties kolektoriaus žurnalai.** Kad skydelis juos rodytų, įvykdykite `sudo bash setup-host-syslog-ng.sh` (Ubuntu sistemoje prieš tai – `sudo apt install syslog-ng`). Scenarijus pakeičia `/etc/syslog-ng/syslog-ng.conf` ir išsaugo ankstesnio failo kopiją.

### Naudotojai ir slaptažodžiai

Slaptažodžiai iš `.env` naudojami tik pirmą kartą paleidžiant sistemą. Vėliau juos keiskite šiomis komandomis:

```bash
docker compose exec dashboard python -m app.manage_users passwd admin
docker compose exec grafana grafana cli admin reset-admin-password <naujas slaptažodis>
```

Kitoms skydelio paskyroms tvarkyti vietoj `passwd admin` nurodykite `list`, `add <vardas> --role viewer` (arba `admin`) ar `delete <vardas>`.

### Atsarginė kopija

Šios komandos sustabdo sistemą, jos duomenis įrašo į jūsų namų katalogo failą `kolektorius.tgz` ir sistemą vėl paleidžia.

```bash
docker compose stop
docker run --rm --volumes-from loki --volumes-from dashboard --volumes-from anomaly-detector --volumes-from grafana -v "$HOME":/kopija alpine tar -czf /kopija/kolektorius.tgz /loki /data /state /var/lib/grafana/grafana.db
docker compose start
```

Kad atkurtumėte duomenis iš kopijos, įvykdykite šias komandas. Dabartiniai duomenys bus ištrinti.

```bash
docker compose down -v
docker compose create
docker run --rm --volumes-from loki --volumes-from dashboard --volumes-from anomaly-detector --volumes-from grafana -v "$HOME":/kopija alpine tar -xzf /kopija/kolektorius.tgz -C /
docker compose start
```

### Gamybinio režimo atnaujinimas

1. **Padarykite [atsarginę kopiją](#atsarginė-kopija).** Naujesnė „Grafana“ gali negrįžtamai pakeisti duomenų bazę, o ankstesnę versiją atkursite tik iš kopijos.

2. **Naują programos versiją išskleiskite į kitą katalogą ir nukopijuokite į jį ankstesnį `.env` failą bei `certs/` katalogą.**

3. **Naujajame kataloge įvykdykite šias komandas. Įsitikinę, kad sistema veikia, senąjį katalogą ištrinkite.**

   ```bash
   cp config/syslog-ng/conf.d/tls.conf.example config/syslog-ng/conf.d/tls.conf
   docker compose up -d --build
   ```

### Sertifikatai

Windows kompiuteriai naudoja bendrą kliento sertifikatą `fleet`. Kliento ir serverio sertifikatai galioja 825 dienas ir patys neatsinaujina.

**Po kiekvienos `tools/gen-certs.sh` komandos įvykdykite `docker compose restart alloy-gateway`.**

- **Atskiras sertifikatas.** Nešiojamajam ar darbuotojo nuosavam kompiuteriui sukurkite atskirą paketą (`tools/gen-certs.sh bundle 192.168.1.10 laptop-07`), kad prireikus atjungtumėte tik tą kompiuterį. Vardas turi būti neutralus, nes jį mato kiekvienas, kas jungiasi prie 3500 prievado.
- **Atšaukimas.** Įvykdykite `tools/gen-certs.sh revoke laptop-07`. Atmestus kompiuterius rodo `docker compose logs alloy-gateway | grep "TLS handshake error"`.
- **Nutekėjęs arba baigiantis galioti kliento sertifikatas.** Nauju vardu sukurkite paketą (`tools/gen-certs.sh bundle 192.168.1.10 fleet-2`), nes su senuoju sertifikatas nepasikeistų. Įdiekite jį kompiuteriuose, kurie naudoja senąjį sertifikatą, tada senąjį atšaukite: `tools/gen-certs.sh revoke fleet`.
- **Baigiantis galioti serverio sertifikatas.** Įvykdykite `tools/gen-certs.sh server 192.168.1.10` ir `docker compose restart syslog-ng alloy-gateway dashboard grafana`.
