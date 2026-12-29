# Demonstracijos vadovas

Sistemos paleidimas, patikra ir testai aprašyti [pagrindiniame vadove](../README.md#paleidimas). Šio vadovo `docker compose` komandas vykdykite kataloge `gynimas`.

## Docker diegimas

Jei „Docker Desktop“ jau yra „Start“ meniu (macOS – kataloge „Applications“), tęskite nuo [paleidimo](../README.md#paleidimas) 3 žingsnio.

Asmeniniais ir mokymosi tikslais „Docker Desktop“ galima naudoti nemokamai, o valstybės finansuojamoms įstaigoms [reikia mokamos prenumeratos](https://docs.docker.com/subscription-billing/desktop-license/). Jei kompiuteris priklauso universitetui, pasitarkite su IT skyriumi arba naudokite [„Rancher Desktop“](#rancher-desktop). Jei programų diegti negalite, peržiūrėkite šio vadovo paveikslus ir darbo 5 priedą.

### Windows

Reikia Windows 11 (23H2 ar naujesnės versijos) arba Windows 10 (22H2), 8 GB atminties ir 14 GB vietos diske (kartu su demonstracija).

1. **Atverkite administratoriaus terminalą.** Dešiniuoju pelės klavišu spustelėkite „Start“ ir pasirinkite „Terminal (Admin)“ (liet. „Terminalas (administratorius)“) arba „Windows PowerShell (Admin)“.

2. **Šia komanda įdiekite WSL 2 – Windows dalį, kurioje veikia „Docker“.**

   ```powershell
   wsl --install --no-distribution
   ```

3. **Paleiskite kompiuterį iš naujo ir vėl atverkite šį vadovą.**

4. **Įdiekite „Docker Desktop“.** Iš [„Docker“ puslapio](https://docs.docker.com/desktop/setup/install/windows-install/) atsisiųskite „Docker Desktop for Windows - x86_64“ (kompiuteriui su ARM procesoriumi – „Arm“) ir paleiskite atsisiųstą failą. Palikite pažymėtą parinktį „Per-user installation“, pasirinkite „WSL 2“ ir spustelėkite „OK“.

5. **Paleiskite „Docker Desktop“ iš „Start“ meniu.** Sutikite su naudojimo sąlygomis („Accept“), o apklausą ir prisijungimą praleiskite („Skip“).

6. **Kai lango apačioje pasirodys „Engine running“, tęskite nuo [paleidimo](../README.md#paleidimas) 4 žingsnio.** Jei rodoma klaida, ieškokite jos [klaidų lentelėje](#klaidos).

### macOS

Reikia macOS 15 ar naujesnės versijos, 4 GB atminties ir 10 GB vietos diske (kartu su demonstracija). Su „Mac“ kompiuteriu demonstracija neišbandyta.

1. **Sužinokite, koks kompiuterio procesorius.** „Apple“ meniu pasirinkite „About This Mac“. Lange nurodyta „Apple“ arba „Intel“.

2. **Įdiekite „Docker Desktop“.** Iš [„Docker“ puslapio](https://docs.docker.com/desktop/setup/install/mac-install/) atsisiųskite savo procesoriui skirtą `Docker.dmg` („Apple silicon“ arba „Intel chip“). Atverkite šį failą ir nutempkite „Docker“ į „Applications“.

3. **Paleiskite „Docker“ iš katalogo „Applications“.** Sutikite su naudojimo sąlygomis („Accept“), o apklausą ir prisijungimą praleiskite („Skip“).

4. **Kai lango apačioje pasirodys „Engine running“, tęskite nuo [paleidimo](../README.md#paleidimas) 4 žingsnio.**

### Linux

Reikia „Docker Compose“ 2.24 ar naujesnės versijos, 4 GB atminties ir 6 GB vietos diske.

| Sistema | Diegimas |
| --- | --- |
| Ubuntu 24.04, 26.04 | `sudo apt update && sudo apt install docker.io docker-compose-v2 docker-buildx` |
| Debian 13 | `sudo apt update && sudo apt install docker.io docker-cli docker-compose` |
| Fedora ir kitos | Pagal [„Docker“ instrukciją](https://docs.docker.com/engine/install/) („Podman“ netinka) |

Įdiegę tęskite nuo [paleidimo](../README.md#paleidimas) 3 žingsnio.

### Rancher Desktop

Windows 11 kompiuteryje vietoj „Docker Desktop“ tinka nemokama [„Rancher Desktop“](https://rancherdesktop.io/) (macOS sistemoje neišbandyta). Reikia 18 GB vietos diske.

1. **Įdiekite WSL 2** (skyriaus [„Windows“](#windows) 1–3 žingsniai).

2. **Įdiekite ir paleiskite „Rancher Desktop“.** Pirmame lange nuimkite žymą nuo „Enable Kubernetes“, palikite „dockerd (moby)“ ir spustelėkite „OK“.

3. **Kai lango apačioje nebeliks eigos juostos, tęskite nuo [paleidimo](../README.md#paleidimas) 4 žingsnio.**

## Ką peržiūrėti

Skliausteliuose nurodyti darbo 5 priedo paveikslų numeriai. Paveikslai šviesūs, o skydelis iš pradžių tamsus.

Per matavimus mašininio mokymosi sluoksnis dažnai įspėdavo be reikalo (darbo 4.3 poskyris). Todėl jis išjungtas ir demonstracijoje, ir nuolat stebint įmonės kompiuterius.

1. **Apžvalga** (29 pav.). Po minutės viršuje turi būti rodoma „Sistema veikia“, o lentelėje „Naujausi įspėjimai“ – trys įspėjimai. Demonstracija imituoja vieną ataką. Dėl slaptažodžių spėjimo rodomi du įspėjimai – „Bandymas įsilaužti per SSH“ ir „Nežinomi naudotojai bando jungtis“. Ugniasienei užblokavus daug jungčių, rodomas trečias įspėjimas „Padidėjęs blokuojamų jungčių kiekis“.

   ![Apžvalgos puslapis: rodikliai, žurnalų srauto grafikas ir naujausi įspėjimai](img/apzvalga.png)

2. **Anomalijos** (30 ir 27 pav.). Lentelėje „Įspėjimų istorija“ spustelėkite „Bandymas įsilaužti per SSH“. Lange matysite paaiškinimą, rekomendaciją, ATT&CK techniką ir žurnalo eilutes, dėl kurių įspėjimas sukurtas. ATT&CK yra viešas atakų būdų (technikų) sąrašas. Kiekviena technika turi kodą. Eilučių laikas nurodytas pagal UTC.

   ![Įspėjimo langas: paaiškinimas, rekomendacija, techninė informacija ir žurnalo eilutės](img/ispejimas.png)

3. **Įrenginiai** (31 ir 33 pav.). Raudonai pažymėti įrenginiai, dėl kurių per pastarąją valandą sukurta įspėjimų. Spustelėkite „Web serveris“ ir peržiūrėkite skiltis „Veiksmai“ ir „Visi logai“. Mygtuko „Prijungti kompiuterį“ (darbo 31 ir 32 pav.) demonstracijoje nėra, nes kiti kompiuteriai prie jos nejungiami.

   ![Įrenginių puslapis: žemėlapis su keturiais įrenginiais](img/irenginiai.png)

4. **ATT&CK aprėptis** (34 pav.). Žaliai pažymėtos aptiktos technikos: T1110.001 (slaptažodžių spėjimas) ir T1046 (tinklo paslaugų tyrinėjimas). Mėlynai pažymėtas technikas aptinka kitos taisyklės, skirtos Windows ir Linux kompiuterių įvykiams. Demonstracijoje tokių įvykių nėra.

   ![ATT&CK aprėpties puslapis: technikų matrica](img/attack.png)

5. **Pranešimai** (35 pav.). Čia nurodomas pokalbių kanalas, į kurį siunčiami įspėjimai. Peržiūrai nieko pildyti nereikia.

6. **„Grafana“.** Atverkite http://127.0.0.1:13000/d/log-analysis-overview ir prisijunkite tuo pačiu vardu ir slaptažodžiu. Čia tuos pačius įrašus galima nagrinėti pagal svarbos lygį, įrenginį ir programą.

   ![„Grafana“ skydelis: žurnalų srautas, lygiai, įrenginiai ir programos](img/grafana.png)

## Bandymas su savo įrašais

Šis bandymas neprivalomas. Komanda siunčia šešis bandomuosius žurnalo įrašus apie nesėkmingus prisijungimus per SSH. Įrašuose nurodytas vardas `mano-serveris` išgalvotas. Tikro serverio nereikia.

Jei norite patikrinti, ar sistema pastebės naują ataką, terminale įvykdykite šią komandą.

```sh
docker compose exec dashboard python -c "import socket; s=socket.socket(type=socket.SOCK_DGRAM); [s.sendto(f'<86>Jan 10 10:00:00 mano-serveris sshd[77]: Failed password for root from 198.51.100.77 port {50000+i} ssh2'.encode(), ('syslog-ng', 514)) for i in range(6)]"
```

Terminale komanda nieko neparodo. Maždaug po 10 s puslapyje „Anomalijos“ atsiranda įspėjimas „Bandymas įsilaužti per SSH“ su adresu 198.51.100.77. Sistema įrenginius atpažįsta pagal gautus įrašus, todėl puslapyje „Įrenginiai“ kurį laiką matysite ir `mano-serveris`.

Jei komandą iškart pakartosite, naujo įspėjimo dar nebus. Dėl to paties adreso ir serverio sistema tokį pat įspėjimą kartoja ne dažniau kaip kas 5 min. (F8 reikalavimas).

Dabar patikrinkite, ar keturi bandymai sukels įspėjimą. Kad nereikėtų laukti penkių minučių, komandoje pakeiskite adresą `198.51.100.77` į `198.51.100.78`. Vietoj `range(6)` įrašykite `range(4)` ir įvykdykite pakeistą komandą.

Įspėjimo su adresu 198.51.100.78 neturi būti. Taisyklė įspėja, kai per 5 min. iš vieno adreso užfiksuojami bent 5 nesėkmingi bandymai prisijungti.

## Reikalavimų patikra

Ši patikra neprivaloma. Jei norite patikrinti dalį darbo 5–7 lentelėse nurodytų reikalavimų, atlikite toliau pateiktus veiksmus iš eilės.

Stebėtojas yra naudotojas be administratoriaus teisių. Jo paskyros reikia tik F11 ir S3 patikrai. Ją sukurkite šia komanda.

```sh
docker compose exec dashboard python -m app.manage_users add stebetojas --role viewer --password Perziura2026
```

Terminale turite matyti `Pridėta: stebetojas (viewer)`.

| Reikalavimas | Ką daryti | Ką turite matyti |
| --- | --- | --- |
| F5, F10: aptikimas ir tiesioginiai atnaujinimai | Atverkite puslapį „Anomalijos“ ir terminale įvykdykite `docker compose restart dashboard`. Komanda iš naujo paleidžia skydelį. Kaskart paleistas skydelis imituoja ataką. | Vietoj „Gyvai“ trumpam gali pasirodyti „Jungiamasi…“. Maždaug po pusės minutės nauji įspėjimai atsiranda savaime. |
| F9, N7: dvi kalbos | Spustelėkite „EN“ ir atverkite bet kurį įspėjimą. Peržiūrėję uždarykite langą ir spustelėkite „LT“. | Paaiškinimas ir rekomendacija rodomi angliškai. Skilties „Veiksmai“ aprašymai įrenginio puslapyje lieka angliški ir pasirinkus lietuvių kalbą. |
| F12: komponentų būklė | „Alloy“ perduoda žurnalų įrašus į saugyklą „Loki“. Įvykdykite `docker compose stop alloy`, o pamatę pokytį – `docker compose start alloy`. | Per minutę viršuje pasirodo „Sistemos sutrikimas“, o vėl paleidus – „Sistema veikia“. |
| S1: duomenys tik prisijungus | Atverkite http://127.0.0.1:18080/api/alerts/recent. | Net prisijungus rodoma „Reikalingas sesijos žetonas“. Skydelis prie užklausos prideda sesijos žetoną (prisijungimo patvirtinimą). Atvėrus adresą tiesiai naršyklėje, žetonas nepridedamas. |
| F11, S3: rolės | Atsijunkite, prisijunkite vardu `stebetojas` ir slaptažodžiu `Perziura2026`, tada atverkite puslapį „Pranešimai“. | „Reikalingos administratoriaus teisės“. |
| S2: slaptažodžių spėjimas | Atsijunkite ir šešis kartus įveskite neteisingą slaptažodį. | „Per daug nesėkmingų bandymų“. Vėl prisijungti galėsite po 5 min. |

Darbo 15 lentelėje N7 įvertintas „Iš dalies“ dėl dviejų priežasčių. Skilties „Veiksmai“ aprašymai rodomi tik angliškai, o žurnalus renkančio serverio pavadinimas „Šis serveris“ – tik lietuviškai. Demonstracijoje įrenginio „Šis serveris“ nėra.

Kaip patikrinti kitus darbo teiginius, parašyta [vertinimo vadove](../docs/vertinimas.md#darbo-teiginių-patikra).

## Kiti prievadai ir slaptažodis

Teksto redaktoriumi (pvz., „Notepad“) atverkite kataloge `gynimas` esantį failą `compose.yaml`.

| Tikslas | Ką pakeisti faile | Ką daryti po to |
| --- | --- | --- |
| Kiti prievadai | `18080` (skydelis) ir `13000` („Grafana“) | Pakartokite [paleidimo komandą](../README.md#paleidimas). Jei skydelio prievadą pakeitėte į `18081`, naršyklėje atverkite `http://127.0.0.1:18081`. |
| Kitas slaptažodis | `DASHBOARD_ADMIN_PASSWORD` ir `GF_SECURITY_ADMIN_PASSWORD` reikšmes (jos turi sutapti, naudokite tik raides ir skaitmenis). Eilutės `name: bakalauras-demo` nekeiskite. | **Demonstracijos duomenys bus ištrinti.** Įvykdykite `docker compose down -v` ir pakartokite [paleidimo komandą](../README.md#paleidimas). |

## Sustabdymas ir pašalinimas

| Tikslas | Ką daryti |
| --- | --- |
| Sustabdyti sistemą, bet palikti duomenis | `docker compose down` |
| Vėl paleisti sistemą | Pakartokite [paleidimo](../README.md#paleidimas) 3–5 žingsnius. Jei naudojate „Rancher Desktop“, paleiskite ją vietoj „Docker Desktop“. |
| Ištrinti duomenis ir atsiųstus konteinerių atvaizdus | `docker compose --profile testai down -v --rmi all` |
| Uždaryti „Docker Desktop“ | Dešiniuoju pelės klavišu spustelėkite banginio piktogramą prie laikrodžio (Windows – paspaudę „^“) ir pasirinkite „Quit Docker Desktop“. |
| Pašalinti „Docker Desktop“ | Windows: pašalinkite kaip ir kitas programas. macOS: įvykdykite `/Applications/Docker.app/Contents/MacOS/uninstall` ir perkelkite „Docker“ į šiukšlinę. |
| Pašalinti „Rancher Desktop“ | Jos lange atverkite „Troubleshooting“, spustelėkite „Factory Reset“, tada pašalinkite kaip ir kitas programas. |
| Pašalinti WSL, jei jos niekam kitam nereikia | `wsl --uninstall` |

## Klaidos

Dažniausios klaidos paaiškintos [pagrindiniame vadove](../README.md#jei-paleisti-nepavyko). Kitų ieškokite čia pagal pranešimo dalį. Jei klaidą rodo „Docker Desktop“ langas, pirmiausia vykdykite jo nurodymus.

| Pranešimas | Ką daryti |
| --- | --- |
| `Virtualization support not detected`, `Virtualization is disabled in firmware` | Įjunkite virtualizaciją UEFI (BIOS) nustatymuose pagal [„Microsoft“ instrukciją](https://support.microsoft.com/lt-lt/windows/experience/enable-virtualization-on-windows). |
| `WSL not installed`, `Virtual Machine Platform` | Atlikite skyriaus [„Windows“](#windows) 1–3 žingsnius. |
| `WSL needs updating` | Administratoriaus terminale įvykdykite `wsl --update` ir iš naujo paleiskite „Docker Desktop“. |
| `Docker VMM cannot use the hypervisor` | Spustelėkite „Use a different VMM“. |
| `Docker wants to access`, `user declined directory sharing` | „Docker Desktop“ gali užduoti šešis klausimus dėl prieigos prie išskleisto archyvo. Pasirinkite „Yes“ dėl `syslog-ng.conf`, `loki.yml`, `collector.alloy`, `patikra.py`, `provisioning` ir `dashboards`. Jei atsakėte „No“, pakartokite [paleidimo komandą](../README.md#paleidimas). |
| `port is already allocated`, `ports are not available`, `address already in use` | Pasirinkite [kitus prievadus](#kiti-prievadai-ir-slaptažodis). |
| `toomanyrequests` | Pasiekta „Docker Hub“ atsisiuntimų riba. Naudokite kitą tinklą arba pakartokite komandą po 6 valandų. |
| `timeout`, `no such host`, `No matching distribution found` | Sutriko interneto ryšys. Pakartokite komandą. Jei nepadeda, išjunkite VPN arba naudokite kitą tinklą. |
| `no space left on device` | Atlaisvinkite bent 10 GB ir pakartokite komandą. |
| Linux kompiuteryje neatsiranda naujų įrašų ir įspėjimų | Jei diskas užpildytas bent 90 %, „Loki“ nepriima įrašų. Atlaisvinkite vietos, įvykdykite `docker compose down` ir pakartokite [paleidimo komandą](../README.md#paleidimas). Kad demonstracija vėl imituotų ataką, skydelis turi būti paleistas iš naujo. |
| `is unhealthy`, `service "dashboard" is not running` | Pakartokite [paleidimo komandą](../README.md#paleidimas). Jei klaida kartojasi, priežastį parodys `docker compose logs --tail 50`. |
| Prie konteinerių parašyta „Healthy“, bet puslapis neatsiveria | Adresas turi prasidėti `http://`, o ne `https://`. Jei įjungtas VPN, jį išjunkite. |
| Puslapis rodomas netvarkingai | Naudokite naujausią „Chrome“, „Edge“, „Firefox“ arba „Safari“ versiją. |
| `permission denied` (Linux) | Prieš komandą rašykite `sudo`. |
| `unknown shorthand flag: 'd' in -d` (Linux) | Įdiekite [visus nurodytus paketus](#linux). |
| Antivirusinė programa įspėja apie archyvo failą | Archyve yra testams skirtų atakų komandų pavyzdžių, bet kenkėjiškų programų nėra, todėl galite tęsti. |
