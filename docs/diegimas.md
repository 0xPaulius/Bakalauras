# Diegimas ir priežiūra

Vadovas skirtas įmonės administratoriui (darbo 4 priedas). Jei norite tik pamatyti, kaip programa veikia, pakanka [vietinės demonstracijos](../gynimas/README.md).

Pirmiausia įdiekite sistemą žurnalus renkančiame kompiuteryje (kolektoriuje). Tada prie kolektoriaus prijunkite kompiuterius ir tinklo įrenginius. Įspėjimus stebėkite valdymo skydelyje.

Išskleidę archyvą, kolektoriaus komandas vykdykite pagrindiniame projekto kataloge. Prijungiamo kompiuterio, serverio ar maršrutizatoriaus komandas vykdykite pačiame įrenginyje. Vietoj `192.168.1.10` visur rašykite kolektoriaus IP adresą.

## Režimo pasirinkimas

| | Gamybinis režimas | Demonstracinis režimas |
| --- | --- | --- |
| Paskirtis | Įmonės tinklui stebėti | Sistemai išbandyti tinkle su imituojamais įrenginiais |
| Valdymo skydelis | `https://192.168.1.10:8080` | `http://192.168.1.10:8080` |
| „Grafana“ | `https://192.168.1.10:3000` | `http://192.168.1.10:3000` |
| Naudotojo `admin` slaptažodis | Sugeneruojamas diegiant | `Bakalauras-demo`, kol jo nepakeisite |

## Pasirengimas

Kolektorius veikia tik Linux sistemoje. Jei turite tik Windows arba macOS kompiuterį, pirmiausia sukurkite [virtualiąją mašiną](#linux-virtualioji-mašina). Kolektoriui reikia:

- „Docker Engine“, „Docker Compose“ (2.24 ar naujesnės versijos), `openssl`, `curl` ir `python3`;
- 2 procesoriaus branduolių (rekomenduojama 4), 4 GB atminties ir bent 20 GB disko, nes žurnalai saugomi 30 dienų;
- nekintamo IP adreso (rezervuokite jį maršrutizatoriuje);
- interneto ryšio diegimo metu.

Kolektoriui geriausia skirti atskirą potinklį (VLAN). Maršrutizatorius negali apriboti prieigos prie kolektoriaus iš to paties potinklio.

Ubuntu sistemoje atlikite šiuos veiksmus:

1. **Įdiekite „Docker“, tada atsijunkite ir vėl prisijunkite.**

   ```bash
   sudo apt update && sudo apt install -y docker.io docker-compose-v2 docker-buildx curl unzip
   sudo usermod -aG docker "$USER"
   ```

2. **Archyvą nukopijuokite į kolektorių ir išskleiskite jame**, nes Windows kompiuteryje išskleisti scenarijai nepasileidžia. Iš kito kompiuterio jį nukopijuosite komanda `scp programos_kodas_Paulius_Turauskas.zip <naudotojas>@192.168.1.10:`.

   ```bash
   unzip programos_kodas_Paulius_Turauskas.zip && cd programos_kodas_Paulius_Turauskas
   ```

### Linux virtualioji mašina

„Docker Desktop“ ir WSL 2 kolektoriui netinka, nes paprastai pasileidžia tik prisijungus naudotojui.

- **Programa.** Windows Home kompiuteryje naudokite „VMware Workstation Pro“ (17 ar naujesnę versiją), kituose Windows leidimuose – „Hyper-V“. „Mac“ mažai tinka, nes jame mašina pasileidžia tik prisijungus naudotojui.
- **Operacinė sistema.** Įdiekite Ubuntu Server 24.04 arba 26.04 LTS. Nuimkite žymą nuo „Set up this disk as an LVM group“, nes kitaip sistema gaus tik dalį disko. Pažymėkite „Install OpenSSH server“, o sąraše „Featured server snaps“ nežymėkite „docker“. Jei „Hyper-V“ mašina yra 2 kartos („Generation 2“), prieš pirmą paleidimą jos nustatymų skiltyje „Security“ pasirinkite šabloną „Microsoft UEFI Certificate Authority“, nes kitaip diegimo programa nepasileis.
- **Tinklas.** Pasirinkite tilto režimą (angl. *bridged*), ne NAT. „Hyper-V“ lange „Virtual Switch Manager“ pirmiausia sukurkite išorinį („External“) virtualųjį jungiklį ir priskirkite jį mašinai.
- **Paleidimas su „Hyper-V“.** Nustatyme „Automatic Start Action“ pasirinkite „Always start this virtual machine automatically“.
- **Paleidimas su „VMware“.** Bibliotekoje dešiniuoju pelės klavišu spustelėkite „My Computer“, pasirinkite „Configure Auto Start VMs“ ir pažymėkite mašiną. Lange `services.msc` paslaugai „VMware Autostart Service“ nustatykite „Automatic“.
- **Kompiuteris.** Prijunkite jį prie tinklo laidu ir išjunkite miego režimą.

Tada mašinoje atlikite 1 ir 2 [pasirengimo](#pasirengimas) žingsnius.

## Gamybinis režimas

Jei keičiate kolektorių, senajame [sukurkite atsarginę kopiją](#atsarginė-kopija). Prieš diegimą į naujo kolektoriaus projekto katalogą nukopijuokite `.env` ir `certs/`, į namų katalogą – `kolektorius.tgz`. Tada senąjį kolektorių išjunkite, o naujajam skirkite jo IP adresą. Po diegimo [atkurkite duomenis](#atsarginė-kopija). Jei naujojo kolektoriaus adresas kitas, vykdykite ir [IP adreso keitimo](#priežiūra) nurodymus.

1. **Paleiskite diegimo scenarijų su kolektoriaus IP adresu.**

   ```bash
   ./setup-collector.sh 192.168.1.10
   ```

   Scenarijus sukuria sertifikatus ir diegimo paketus, paleidžia sistemą ir parodo slaptažodžius. Pradiniai slaptažodžiai lieka faile `.env`. Scenarijaus pabaigoje terminale prie visų septynių paslaugų turi būti „Up“.

2. **Iš kolektoriaus į administratorių kompiuterius saugiai nukopijuokite `certs/ca.crt` ir įdiekite kaip patikimą CA sertifikatą.** Windows 11 kompiuteryje atverkite administratoriaus terminalą kataloge, į kurį nukopijavote failą. Įvykdykite `certutil -addstore -f Root ca.crt`. Atveriant skydelį, „Edge“ nebeturi įspėti apie nesaugų ryšį. Kitos sistemos ir naršyklės netikrintos.

3. **Atverkite valdymo skydelį ir prisijunkite.** Kol kolektorius negauna žurnalų, viršutinėje juostoje rodoma „Yra trikdžių“.

4. **Failo `.env` ir katalogo `certs/` kopijas laikykite atskirai nuo kolektoriaus**, pvz., šifruotoje USB atmintinėje. Praradus CA raktą `certs/ca.key`, paketus reikėtų iš naujo įdiegti visuose kompiuteriuose.

5. **Maršrutizatoriuje arba tinklo ugniasienėje apribokite prieigą prie prievadų.** Kolektoriaus `ufw` tam netinka, nes „Docker“ apeina jos taisykles.

   - 3500 (Windows), 6514 (Linux ir macOS), 514 ir 1514 (tinklo įrenginiai) – tik vidiniam tinklui.
   - 8080 (valdymo skydelis) ir 3000 („Grafana“) – tik administratorių kompiuteriams.
   - Jei galima, vienam IP adresui leiskite iki 10 syslog jungčių. Kiekvienas syslog TCP prievadas (514, 1514 ir 6514) vienu metu priima iki 100 jungčių. Užėmus visas jungtis, kiti įrenginiai prisijungti negali.

Jei sistema anksčiau veikė demonstraciniu režimu, joje lieka jūsų nustatyti slaptažodžiai ir demonstraciniai įrenginiai. Įrenginius pašalinkite puslapyje „Įrenginiai“, įjungę „Rodyti neaktyvius“.

Kad grįžtumėte į demonstracinį režimą, iš `.env` ištrinkite eilutes `COMPOSE_FILE` ir `COMPOSE_PROFILES`, tada įvykdykite `docker compose --profile anomaly up -d`.

## Demonstracinis režimas

1. **Parenkite sistemą bandymui tinkle.** Archyvo `.env` skirtas vietinei demonstracijai. Komanda perrašo `.env` visos sistemos nustatymais iš šablono `.env.example`. Vietinė demonstracija iš katalogo `gynimas` veiks toliau.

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

**Linux serveris su „rsyslog“.** [Diegimo paketui](#linux) reikia interneto ryšio ir `apt` arba `dnf`. Demonstraciniu režimu kolektorius paketo nesukuria.

Jei paketas netinka, į `/etc/rsyslog.conf` įrašykite vieną eilutę ir įvykdykite `sudo systemctl restart rsyslog`. Rinkitės TCP, nes siuntėjas nesužino apie dingusius UDP pranešimus.

```
*.* @@192.168.1.10:514    # TCP
*.* @192.168.1.10:514     # UDP
```

**„MikroTik“ maršrutizatorius.** Įvykdykite šias komandas. Jos išbandytos tik virtualiuose „RouterOS“ 7.25 ir 7.12 maršrutizatoriuose.

```
/system/logging/action/set remote remote=192.168.1.10 remote-log-format=syslog
/system/logging/add topics=info action=remote
/system/logging/add topics=warning action=remote
/system/logging/add topics=error action=remote
/system/logging/add topics=critical action=remote
```

Jei pirmoji komanda baigiasi klaida `expected end of command` (taip yra 7.12 versijoje), vietoj `remote-log-format=syslog` rašykite `bsd-syslog=yes`. Ugniasienės `drop` taisyklėms nustatykite `log=yes log-prefix=DROP`. Pagal įraše pridėtą žodį DROP sistema atpažįsta užblokuotą jungtį. Jei per 5 min. užblokuojama daugiau kaip 50 jungčių, rodomas įspėjimas „Padidėjęs blokuojamų jungčių kiekis“.

## Kompiuterių prijungimas

Gamybiniu režimu diegimo paketai sukuriami kolektoriaus kataloge `certs/bundles/`. Prijungtas kompiuteris po kelių minučių atsiranda skydelio puslapyje „Įrenginiai“.

### Windows

Paketą `bakalauras-windows.zip` perduokite USB atmintinėje arba bendrinamame aplanke, kurį pasiekia tik administratoriai. Pakete yra privatusis raktas, todėl nesiųskite jo per HTTP, o po diegimo paketą ištrinkite iš kompiuterio. Nešiojamiesiems kompiuteriams pirmiausia sukurkite [atskirus paketus](#sertifikatai).

1. **Išskleiskite paketą ir administratoriaus teisėmis paleiskite „PowerShell“.**

2. **Pereikite į katalogą, kuriame yra `install.ps1`, ir įvykdykite šią komandą. Kol ji vykdoma, kompiuterio neišjunkite.** Paketas įdiegia „Microsoft“ programą „Sysmon“, kuri registruoja paleidžiamas programas, tinklo ryšius ir kuriamus failus. Jos tvarkyklė įkeliama kartu su Windows. Jei elektra dingsta nebaigus įrašyti tvarkyklės, Windows gali nebepasileisti.

   ```powershell
   powershell -ExecutionPolicy Bypass -File install.ps1
   ```

   Pabaigoje turi būti rodoma „Paruošta“.

| Atvejis | Ką daryti |
| --- | --- |
| „Sysmon“ nereikia arba ji jau naudojama kitam tikslui | Diegimo komandos gale pridėkite `-NoSysmon`. Jei „Sysmon“ kompiuteryje nėra, siunčiami tik Security ir PowerShell žurnalų įvykiai. |
| Reikia naujesnės „Sysmon“ versijos | Kolektoriuje ištrinkite `certs/bundles/cache/Sysmon.zip`. Bendrą paketą sukurkite komanda `tools/gen-certs.sh bundle 192.168.1.10`. [Iš naujo paleiskite paslaugą `alloy-gateway`](#sertifikatai). Kompiuteryje pašalinkite ankstesnį paketą ir įdiekite naująjį. |
| „Grafana Alloy“ jau naudojama kitam tikslui | Paketo nediekite, nes jis pakeičia „Alloy“ nustatymus. |
| Audito politiką nustato domenas | Grupės strategijoje įjunkite sėkmingų ir nesėkmingų įvykių registravimą subkategorijose „Logon“, „User Account Management“, „Security Group Management“ ir „Audit Policy Change“. |
| Diegimas nepavyko | Priežastį rasite faile `C:\Windows\Temp\bakalauras-install.log`. |
| Atveriant `C:\ProgramData\Bakalauras`, siūloma spausti „Continue“ | Šio mygtuko nespauskite. Windows suteiktų naudotojui prieigą prie katalogo ir diegimo scenarijus paketo nebeatnaujintų. Jei jau paspaudėte, prieš atnaujindami paketą ištrinkite šį katalogą. |
| Paketą reikia pašalinti | Diegimo komandos gale pridėkite `-Uninstall`. Kad „Sysmon“ liktų, pridėkite ir `-KeepSysmon`. Audito politika ir PowerShell registravimas lieka įjungti. |

### Linux

Iš kolektoriaus katalogo `certs/bundles/` nukopijuokite `bakalauras-linux.tar.gz` į prijungiamą kompiuterį. Pakete privačiojo rakto nėra. Debian, Ubuntu, RHEL arba Fedora sistemoje komandą vykdykite paketo kataloge.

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

Slaptažodžiai iš `.env` naudojami tik pirmą kartą paleidžiant sistemą. Vėliau slaptažodžius keiskite šiomis komandomis. Jos failo neatnaujina.

```bash
docker compose exec dashboard python -m app.manage_users passwd admin
docker compose exec grafana grafana cli admin reset-admin-password <naujas slaptažodis>
```

Kitoms skydelio paskyroms tvarkyti vietoj `passwd admin` nurodykite `list`, `add <vardas> --role viewer` (arba `admin`) ar `delete <vardas>`.

### Atsarginė kopija

Komandos sustabdo sistemą, išsaugo duomenis namų kataloge (failas `kolektorius.tgz`) ir vėl paleidžia sistemą.

```bash
docker compose stop
docker run --rm --volumes-from loki --volumes-from dashboard --volumes-from anomaly-detector --volumes-from grafana -v "$HOME":/kopija alpine tar -czf /kopija/kolektorius.tgz /loki /data /state /var/lib/grafana/grafana.db
docker compose start
```

Prieš atkurdami duomenis patikrinkite, ar namų kataloge yra `kolektorius.tgz`. **Šios komandos ištrina dabartinius duomenis ir atkuria kopiją.**

```bash
docker compose down -v
docker compose create
docker run --rm --volumes-from loki --volumes-from dashboard --volumes-from anomaly-detector --volumes-from grafana -v "$HOME":/kopija alpine tar -xzf /kopija/kolektorius.tgz -C /
docker compose start
```

### Gamybinio režimo atnaujinimas

1. **Padarykite [atsarginę kopiją](#atsarginė-kopija).** Naujesnė „Grafana“ gali negrįžtamai pakeisti duomenų bazę, o ankstesnę versiją atkursite tik iš kopijos.

2. **Naują programos versiją išskleiskite į kitą katalogą ir nukopijuokite į jį ankstesnį `.env` failą bei `certs/` katalogą.**

3. **Naujajame kataloge įvykdykite šias komandas.** Pirmoji sukuria failą `tls.conf`, kuris įjungia šifruotų syslog pranešimų priėmimą iš Linux ir macOS kompiuterių per 6514 prievadą. Diegiant sistemą šį failą sukuria `setup-collector.sh`. Antroji komanda paleidžia atnaujintą sistemą. Įsitikinę, kad sistema veikia, senąjį katalogą ištrinkite.

   ```bash
   cp config/syslog-ng/conf.d/tls.conf.example config/syslog-ng/conf.d/tls.conf
   docker compose up -d --build
   ```

### Sertifikatai

Windows kompiuteriai naudoja bendrą kliento sertifikatą `fleet`. Kliento ir serverio sertifikatai galioja 825 dienas ir patys neatsinaujina.

**Veikiančioje gamybinėje sistemoje po kiekvienos `tools/gen-certs.sh` komandos įvykdykite `docker compose restart alloy-gateway`.** Paslauga `alloy-gateway` priima Windows kompiuterių įvykius ir tikrina sertifikatus. Sertifikatų sąrašą ji perskaito tik paleidžiama.

- **Atskiras sertifikatas.** Nešiojamajam ar darbuotojo nuosavam kompiuteriui sukurkite atskirą paketą (`tools/gen-certs.sh bundle 192.168.1.10 laptop-07`), kad prireikus atjungtumėte tik tą kompiuterį. Vardas turi būti neutralus, nes jį mato kiekvienas, kas jungiasi prie 3500 prievado.
- **Atšaukimas.** Įvykdykite `tools/gen-certs.sh revoke laptop-07`. Atmestus kompiuterius rodo `docker compose logs alloy-gateway | grep "TLS handshake error"`.
- **Nutekėjęs arba baigiantis galioti kliento sertifikatas.** Nauju vardu sukurkite paketą (`tools/gen-certs.sh bundle 192.168.1.10 fleet-2`). Senuoju vardu sukurtame pakete liktų tas pats sertifikatas. Naują paketą įdiekite visuose senąjį sertifikatą naudojančiuose kompiuteriuose. Tada atšaukite senąjį sertifikatą komanda `tools/gen-certs.sh revoke fleet`.
- **Baigiantis galioti serverio sertifikatas.** Įvykdykite `tools/gen-certs.sh server 192.168.1.10` ir `docker compose restart syslog-ng alloy-gateway dashboard grafana`.
