# Demonstracijos vadovas

Šiame vadove aprašyta, kaip savo kompiuteryje paleisti sistemą, ką joje verta peržiūrėti ir ką daryti, jei kas nors nepavyksta. Jei „Docker“ jau turite, pradėkite nuo skyriaus [Paleidimas](#paleidimas).

- [Ko reikia](#ko-reikia)
- [Docker diegimas](#docker-diegimas)
- [Paleidimas](#paleidimas)
- [Peržiūra](#peržiūra)
- [Bandymas su savo įrašais](#bandymas-su-savo-įrašais)
- [Reikalavimų patikra](#reikalavimų-patikra)
- [Automatinė patikra](#automatinė-patikra)
- [Testai](#testai)
- [Darbo teiginių patikra](#darbo-teiginių-patikra)
- [Sustabdymas ir pašalinimas](#sustabdymas-ir-pašalinimas)
- [Jei kas nors nepavyksta](#jei-kas-nors-nepavyksta)

## Ko reikia

| Sritis | Reikalavimas |
| --- | --- |
| Operacinė sistema | 64 bitų Windows 11 (23H2 ar naujesnė versija) arba Windows 10 (22H2), taip pat ir „Home“ leidimas; macOS 15 ar naujesnė; Linux |
| Atmintis | Windows kompiuteryje – bent 8 GB, macOS ir Linux – bent 4 GB. Pati demonstracija naudoja apie 0,6 GB. |
| Vieta diske | Apie 6 GB demonstracijai. Jei „Docker Desktop“ dar neįdiegta, macOS kompiuteryje iš viso reikia apie 10 GB, o Windows – apie 14 GB. |
| Internetas | Pirmą kartą paleidžiant atsiunčiama apie 1,1 GB. „Docker Desktop“ diegimo failas užima dar apie 0,6 GB. |
| Naršyklė | Naujausia „Chrome“, „Edge“, „Firefox“ arba „Safari“ versija |

Demonstracija veikia tik „Docker“ konteineriuose. Kompiuterio nustatymų ir jūsų failų ji nekeičia, prie kitų kompiuterių nesijungia, o jos puslapiai pasiekiami tik tame pačiame kompiuteryje. Žurnalus ir ataką sistema sugeneruoja pati.

Demonstracija išbandyta virtualiosiose mašinose su x86-64 procesoriumi: Windows 11 (26H2) su „Docker Desktop“ 4.103 ir „Rancher Desktop“ 1.25, Windows 10 (22H2) su „Docker Desktop“ 4.103, Ubuntu 24.04 ir 26.04, Debian 13 ir Fedora 45. Taip pat patikrinti ARM procesoriams skirti konteinerių atvaizdai. macOS kompiuteryje demonstracija nebandyta, todėl jam skirti žingsniai parengti pagal „Docker“ ir „Apple“ dokumentaciją.

## Docker diegimas

Pirmiausia patikrinkite, ar „Docker“ jau įdiegta. Atverkite terminalą (Windows – „PowerShell“, macOS ir Linux – „Terminal“) ir įvykdykite:

```sh
docker version
```

Jei rodomos dvi dalys („Client“ ir „Server“), „Docker“ veikia ir šį skyrių galite praleisti. Jei „Docker Desktop“ įdiegta, bet dalies „Server“ nėra, programą pirmiausia reikia paleisti. Kitų klaidų paaiškinimų ieškokite skyriuje [Jei kas nors nepavyksta](#jei-kas-nors-nepavyksta).

Asmeniniais ir mokymosi tikslais „Docker Desktop“ galima naudotis nemokamai. Valstybės finansuojamoms įstaigoms [naudojimo sąlygose](https://docs.docker.com/subscription-billing/desktop-license/) numatyta mokama prenumerata, todėl prieš diegdami programą universiteto kompiuteryje pasitarkite su IT skyriumi. Kaip apsieiti be „Docker Desktop“, aprašyta skyriuje [Jei „Docker“ įdiegti negalite](#jei-docker-įdiegti-negalite).

### Windows

1. Patikrinkite, ar įjungta virtualizacija. Paspauskite Ctrl+Shift+Esc ir atverkite skiltį „Performance“ (liet. „Efektyvumas“). Jei skilčių pavadinimų nematote, Windows 11 lange spustelėkite tris brūkšnelius kairėje viršuje, o Windows 10 lange – „More details“ (liet. „Daugiau išsamios informacijos“). Tada pasirinkite „CPU“. Prie „Virtualization“ (liet. „Virtualizacija“) turi būti parašyta „Enabled“ (liet. „Įjungta“). Jei šio užrašo nematote, padidinkite langą. Jei virtualizacija išjungta, ją reikia įjungti kompiuterio UEFI (BIOS) nustatymuose pagal [„Microsoft“ instrukciją](https://support.microsoft.com/lt-lt/windows/experience/enable-virtualization-on-windows).

2. Įdiekite WSL 2 – Windows dalį, kurioje veikia Linux konteineriai. Dešiniuoju pelės klavišu spustelėkite „Start“ ir pasirinkite „Terminal (Admin)“ (liet. „Terminalas (administratorius)“) arba „Windows PowerShell (Admin)“. Kai Windows paklaus, ar leisti programai atlikti pakeitimus, spustelėkite „Yes“ (liet. „Taip“). Jei terminalo langas atsiveria už naršyklės, spustelėkite jo piktogramą užduočių juostoje. Tada įvykdykite komandą:

   ```powershell
   wsl --install --no-distribution
   ```

   Jei Windows to paties paklausia dar kartą, vėl spustelėkite „Yes“. Komandai baigus darbą, paleiskite kompiuterį iš naujo. Jei WSL jau įdiegta, pakanka ją atnaujinti komanda `wsl --update`.

3. Iš [„Docker“ puslapio](https://docs.docker.com/desktop/setup/install/windows-install/) atsisiųskite „Docker Desktop for Windows - x86_64“ ir paleiskite `Docker Desktop Installer.exe`. Kompiuteriui su ARM procesoriumi (pvz., „Snapdragon“) skirtas atskiras failas, pažymėtas „Arm“. Palikite pažymėtą „Per-user installation“, o po ja pasirinkite „WSL 2“ (kai kuriuose kompiuteriuose iš anksto pažymėta „Docker VMM“). Spustelėkite „OK“, o įdiegę – „Close“ arba „Close and restart“. Programa įdiegiama tik jūsų paskyrai, todėl šiam žingsniui administratoriaus teisių nereikia.

4. „Start“ meniu įrašykite „docker“, paleiskite „Docker Desktop“ ir sutikite su naudojimo sąlygomis („Accept“). Jei rodoma apklausa arba siūloma prisijungti, spustelėkite „Skip“, nes paskyra nebūtina. Jei tuo metu atsiveria ir langas „Welcome to Windows Subsystem for Linux“, jį uždarykite.

### macOS

1. „Apple“ meniu pasirinkite „About This Mac“ ir pasižiūrėkite, koks kompiuterio procesorius („Apple“ ar „Intel“) ir kokia macOS versija.

2. Iš [„Docker“ puslapio](https://docs.docker.com/desktop/setup/install/mac-install/) atsisiųskite savo procesoriui skirtą `Docker.dmg` („Apple silicon“ arba „Intel chip“). Atverkite šį failą ir nutempkite „Docker“ į aplanką „Applications“.

3. Iš aplanko „Applications“ paleiskite „Docker“. Patvirtinkite, kad norite atverti iš interneto atsisiųstą programą, ir sutikite su naudojimo sąlygomis („Accept“). Jei rodoma apklausa arba siūloma prisijungti, spustelėkite „Skip“, nes paskyra nebūtina.

4. Atverkite naują terminalo langą, nes ankstesniame komanda `docker` dar gali būti nerandama.

### Linux

Reikia „Docker Engine“ ir „Docker Compose“. „Docker Desktop“ Linux sistemoje nebūtina. Vietoj „Docker“ nenaudokite „Podman“, nes jos `compose` komanda gali neturėti reikiamų parinkčių.

| Sistema | Diegimas |
| --- | --- |
| Ubuntu 24.04, 26.04 | `sudo apt update && sudo apt install docker.io docker-compose-v2 docker-buildx` |
| Debian 13 | `sudo apt update && sudo apt install docker.io docker-cli docker-compose` |
| Fedora ir kitos | Pagal [„Docker“ instrukciją](https://docs.docker.com/engine/install/) |

Įdiegę paleiskite „Docker“ tarnybą:

```sh
sudo systemctl enable --now docker
```

Toliau vadove prieš kiekvieną `docker` komandą rašykite `sudo`. Kad to nereikėtų, įtraukite savo paskyrą į grupę `docker`:

```sh
sudo usermod -aG docker "$USER"
```

Po to atsijunkite nuo savo Linux paskyros ir prisijunkite iš naujo.

### Patikra

Naujame terminalo lange pakartokite komandą `docker version`. Turi būti rodomos abi dalys, „Client“ ir „Server“. Ką tik paleistai „Docker Desktop“ tam gali prireikti kelių minučių, o komanda tuo metu gali nieko nerodyti.

## Paleidimas

1. **Išskleiskite visą archyvą**, jei to dar nepadarėte. Iš neišskleisto archyvo sistemos paleisti nepavyks.

   - Windows: dešiniuoju pelės klavišu spustelėkite archyvą, pasirinkite „Extract All...“ (liet. „Išskleisti visus...“) ir nurodykite trumpą kelią, pvz., `C:\bakalauras`. „OneDrive“ ar tinklo aplankas netinka.
   - macOS: „Safari“ archyvą išskleidžia pati. Išskleistą katalogą iš „Downloads“ perkelkite į savo namų katalogą, kad macOS neribotų prieigos prie jo.
   - Linux: išskleiskite į savo namų katalogą.

2. **Atverkite terminalą kataloge `gynimas`.** Jis yra išskleistame kataloge `programos_kodas_Paulius_Turauskas`. Jei jame matote dar vieną tokio paties pavadinimo katalogą, atverkite ir jį.

   - Windows: atverkite katalogą `gynimas`, dešiniuoju pelės klavišu spustelėkite tuščią vietą ir pasirinkite „Open in Terminal“ (liet. „Atidaryti naudojant terminalą“). Jei tokio punkto nėra, lango adreso juostoje įrašykite `powershell` ir paspauskite „Enter“.
   - macOS: „Finder“ lange atverkite katalogą `gynimas`. Lango apačioje esančioje kelio juostoje dešiniuoju pelės klavišu spustelėkite „gynimas“ ir pasirinkite „Open in Terminal“. Jei juostos nematyti, ją įjungsite meniu „View“, „Show Path Bar“.
   - Linux: failų tvarkytuvėje pasirinkite „Open in Terminal“ arba pereikite į katalogą komanda `cd`.

   Įvykdykite komandą `ls`. Sąraše turi būti failas `compose.yaml`. Jei jo nėra, terminalas atvertas kitame kataloge.

3. **Paleiskite sistemą.**

   ```sh
   docker compose up -d --build --wait
   ```

   Pirmą kartą „Docker“ atsiunčia apie 1,1 GB ir sukuria detektoriaus bei skydelio atvaizdus. Trukmė priklauso nuo interneto ryšio: nuo kelių minučių iki pusvalandžio. Kol komanda veikia, terminalo neuždarykite. Vėliau sistema paleidžiama maždaug per minutę.

   Kai komanda baigia darbą, prie visų šešių konteinerių parašyta „Healthy“ (eilučių tvarka gali skirtis, o Windows 10 terminale vietoj varnelės rodomas tuščias stačiakampis):

   ```text
   ✔ Container bakalauras-demo-loki-1              Healthy
   ✔ Container bakalauras-demo-syslog-ng-1         Healthy
   ✔ Container bakalauras-demo-alloy-1             Healthy
   ✔ Container bakalauras-demo-anomaly-detector-1  Healthy
   ✔ Container bakalauras-demo-grafana-1           Healthy
   ✔ Container bakalauras-demo-dashboard-1         Healthy
   ```

4. **Prisijunkite.** Terminalą dabar galima uždaryti, nes sistema veikia toliau. Naršyklėje atverkite valdymo skydelį.

   | Sąsaja | Adresas | Naudotojas | Slaptažodis |
   | --- | --- | --- | --- |
   | Valdymo skydelis | http://127.0.0.1:18080 | `admin` | `Bakalauras-demo` |
   | Grafana | http://127.0.0.1:13000/d/log-analysis-overview | `admin` | `Bakalauras-demo` |

Iš naujo įjungus kompiuterį, demonstracija pati nepasileidžia. Paleiskite „Docker Desktop“ ir kataloge `gynimas` pakartokite paleidimo komandą. Sukaupti duomenys išlieka.

Visos toliau pateiktos komandos taip pat vykdomos kataloge `gynimas`. Kataloge virš jo tos pačios komandos skirtos visai sistemai, o ne demonstracijai.

## Peržiūra

Sistema imituoja keturis įrenginius ir generuoja jų žurnalus, o paleista iš karto sugeneruoja vienos atakos įrašus. Demonstracijoje veikia taisyklės ir statistinis sluoksnis. Žurnalų kiekio šuoliams aptikti reikia bent valandos istorijos, o mašininio mokymosi (ML) sluoksnis išjungtas, kaip ir nuolatinės stebėsenos metu.

Skliausteliuose nurodytuose darbo 5 priedo paveiksluose pavaizduoti tie patys puslapiai, tik su prijungtų kompiuterių duomenimis. Paveikslų tema šviesi, o skydelis iš pradžių rodomas tamsus. Temą pakeisite mygtuku viršutinėje juostoje.

### Apžvalga

Palaukite iki minutės, kol pasirodys pirmieji įrašai (29 pav.). Užrašas „Gyvai“ viršutinėje juostoje rodo ryšį su serveriu. Užvedę pelės žymeklį ant greta esančio sistemos būklės užrašo, matysite atskirų dalių būklę. Kol pirmųjų įrašų dar nėra, gali būti rodoma „Yra trikdžių“. Būklė tikrinama kas 30 s, todėl netrukus turi pasirodyti „Sistema veikia“.

![Apžvalgos puslapis: rodikliai, žurnalų srauto grafikas ir naujausi įspėjimai](img/apzvalga.png)

Viršuje rodomas visų įrenginių įrašų ir klaidų skaičius per paskutines penkias minutes. Grėsmių rodiklis apima paskutinės valandos vidutinio ir aukštesnio lygio taisyklių įspėjimus.

Grafike „Žurnalų srautas“ iš pradžių rodoma paskutinė valanda. Ką tik paleidus demonstraciją, duomenys matomi tik grafiko dešinėje. Pasirinkę vieną įrenginį, stebėkite, kaip pasikeičia grafikas ir jo suvestinė. Viršutiniai rodikliai ir įspėjimų lentelės lieka bendri. Prieš tęsdami vėl pasirinkite „Visi įrenginiai“.

### Įrenginiai

Žemėlapyje raskite „MacBook“, „Windows 11 PC“, „Maršrutizatorius“ ir „Web serveris“ (31 pav.). Raudonas mazgas reiškia, kad per paskutinę valandą dėl šio įrenginio sukurta įspėjimų. Spustelėkite „Web serveris“ ir peržiūrėkite jo veiksmus bei skirtuką „Visi logai“ (33 pav.). Procesoriaus ir atminties rodiklių čia nėra, nes imituojami įrenginiai jų nesiunčia.

![Įrenginių puslapis: žemėlapis su keturiais įrenginiais](img/irenginiai.png)

Žemėlapį galite papildyti penktu įrenginiu. Įrenginių puslapio viršuje spustelėkite „Pridėti demonstracinį įrenginį“, įveskite pavadinimą (pvz., „Linux PC“) ir IP adresą `192.168.1.70`, pasirinkite „Linux“ ir spustelėkite „Pridėti“. Netrukus žemėlapyje atsiranda naujas įrenginys, o jo puslapio skirtuke „Visi logai“ – imituojami „systemd“, „NetworkManager“ ir kitų programų įrašai. Prie įvesto IP adreso sistema nesijungia.

### Anomalijos

Grafike raudonas taškas rodo, kad tuo metu gautas bent vienas įspėjimas (30 pav.). Paleidus demonstraciją, lentelėje „Įspėjimų istorija“ turi būti trys įspėjimai:

- „Bandymas įsilaužti per SSH“ (aukštas pavojaus lygis);
- „Nežinomi naudotojai bando jungtis“ (aukštas);
- „Padidėjęs blokuojamų jungčių kiekis“ (vidutinis).

Kiekvieną kartą paleista demonstracija sugeneruoja naują ataką, todėl vėliau įspėjimų daugėja. Jei nuo ankstesnės atakos nepraėjo 5 min., įspėjimai apie ją įrašomi dar kartą, nes iš naujo paleistas detektorius neprisimena, apie ką jau įspėjo.

Atverkite įspėjimą „Bandymas įsilaužti per SSH“ (27 pav.). Lange matysite paaiškinimą, rekomendaciją, ATT&CK techniką T1110.001, bandymų skaičių ir žurnalo eilutes, dėl kurių įspėjimas sukurtas. Palyginkite šaltinio IP adresą lange ir eilutėse. Skydelyje laikas rodomas pagal naršyklės laiko juostą, o eilučių laiko žyma `+00:00` reiškia UTC.

![Įspėjimo langas: paaiškinimas, rekomendacija, techninė informacija ir žurnalo eilutės](img/ispejimas.png)

### ATT&CK aprėptis

Virš matricos nurodyta, kiek technikų padengta taisyklėmis ir kiek jų aptikta (34 pav.). Demonstracijos ataka aptinkama kaip T1110.001 (slaptažodžių spėjimas) ir T1046 (tinklo paslaugų tyrinėjimas). Kitos taisyklės skirtos Windows ir Linux kompiuterių įvykiams, kurių demonstracijoje nėra.

![ATT&CK aprėpties puslapis: technikų matrica](img/attack.png)

### Pranešimai

Čia nurodomas pokalbių kanalo adresas ir žemiausias pavojaus lygis, nuo kurio siunčiami pranešimai (35 pav.). Peržiūrai šio puslapio pildyti nereikia. Jei turite „Slack“ ar „Discord“ kanalo adresą pranešimams siųsti (angl. *webhook*), mygtuku „Siųsti testą“ galite išsiųsti bandomąjį pranešimą. „Discord“ adreso pabaigoje pridėkite `/slack`.

### Grafana

Atverkite http://127.0.0.1:13000/d/log-analysis-overview. Tuos pačius įrašus čia galima nagrinėti išsamiau: pagal svarbos lygį, įrenginį ir programą. Iš pradžių rodoma paskutinė valanda („Last 1 hour“), todėl srautą galite palyginti su valdymo skydelio apžvalga. „Grafana“ grafike kiekvienas taškas apima vieną minutę, o apžvalgos grafiko stulpelis – dvi.

![„Grafana“ skydelis: žurnalų srautas, lygiai, įrenginiai ir programos](img/grafana.png)

## Bandymas su savo įrašais

Sistemai galite nusiųsti ir savo žurnalo įrašų. Ši komanda (viena eilutė) išsiunčia šešis įrašus apie nesėkmingus SSH prisijungimus, tarsi juos būtų atsiuntęs serveris `mano-serveris`.

```sh
docker compose exec dashboard python -c "import socket; s=socket.socket(type=socket.SOCK_DGRAM); [s.sendto(f'<86>Jan 10 10:00:00 mano-serveris sshd[77]: Failed password for root from 198.51.100.77 port {50000+i} ssh2'.encode(), ('syslog-ng', 514)) for i in range(6)]"
```

Maždaug po 10 s puslapyje „Anomalijos“ atsiranda vidutinio lygio įspėjimas „Bandymas įsilaužti per SSH“ su šaltinio adresu 198.51.100.77, o įrenginių žemėlapyje – `mano-serveris`. Aukštas lygis suteikiamas nuo 15 bandymų. Įrašui priskiriamas gavimo, o ne siuntimo laikas, todėl komandoje nurodyta data reikšmės neturi.

Taisyklė įspėja, kai per 5 min. iš vieno adreso užfiksuojami bent 5 nesėkmingi bandymai prisijungti. Tuo įsitikinsite pakeitę komandoje IP adresą ir vietoj `range(6)` įrašę `range(4)`. Įspėjimo tada nebus. Kad įspėjimų nebūtų per daug, dėl to paties adreso ir įrenginio pakartotinai įspėjama ne dažniau kaip kas 5 min.

## Reikalavimų patikra

Šiais veiksmais galite patys patikrinti dalį darbe suformuluotų reikalavimų (5–7 lentelės). Atlikite juos iš eilės.

| Reikalavimas | Ką daryti | Ką turite pamatyti |
| --- | --- | --- |
| F5 ir F10: atakos aptikimas ir tiesioginiai atnaujinimai | Skydelyje atverkite puslapį „Anomalijos“ ir, jo neuždarę, terminale įvykdykite `docker compose restart dashboard`. Kiekvieną kartą paleistas skydelis sugeneruoja naują ataką. | Puslapio neįkėlus iš naujo, maždaug per pusę minutės atsiranda nauji įspėjimai su kitu šaltinio adresu. |
| F9 ir N7: dvi kalbos | Spustelėkite „EN“ ir atverkite bet kurį įspėjimą. Peržiūrėję jį, uždarykite langą ir spustelėkite „LT“, nes kitose lentelės eilutėse nurodyti lietuviški užrašai. | Paaiškinimas, rekomendacija ir laukų pavadinimai rodomi angliškai. Žurnalo eilutės neverčiamos. |
| F12: komponentų būklė | Įvykdykite `docker compose stop alloy`. Pamatę pokytį, vėl paleiskite komponentą komanda `docker compose start alloy`. | Per minutę viršuje pasirodo „Sistemos sutrikimas“. Užvedę pelės žymeklį ant šio užrašo, prie „Žurnalų persiuntimas (Alloy)“ matysite „Nepasiekiamas“. Vėl paleidus, per minutę grįžta „Sistema veikia“. |
| S1: duomenys tik prisijungus | Naršyklėje atverkite http://127.0.0.1:18080/api/alerts/recent. | Vietoj duomenų grąžinama klaida „Reikalingas sesijos žetonas“ (HTTP 401). Ji rodoma ir prisijungus, nes taip atverdama adresą naršyklė žetono nesiunčia. |
| F11 ir S3: rolės | Sukurkite stebėtojo paskyrą po lentele pateikta komanda. Atsijunkite, prisijunkite vardu `stebetojas` (slaptažodis – `Perziura2026`) ir pabandykite pridėti įrenginį. | „Reikalingos administratoriaus teisės“. Tas pats rodoma ir puslapyje „Pranešimai“. |
| S2: slaptažodžių spėjimas (atlikite paskutinį) | Atsijunkite ir šešis kartus pabandykite prisijungti neteisingu slaptažodžiu. | „Per daug nesėkmingų bandymų“ ir likęs laukimo laikas. Prisijungti vėl galėsite po 5 min. |

Stebėtojo paskyros sukūrimas:

```sh
docker compose exec dashboard python -m app.manage_users add stebetojas --role viewer --password Perziura2026
```

## Automatinė patikra

Ši komanda prisijungia prie skydelio ir patikrina, ar veikia visos dalys, gaunami žurnalai, aptikta sugeneruota ataka ir įkeltas „Grafana“ skydelis. Ką tik paleidus sistemą, patikra gali trukti iki pusantros minutės.

```sh
docker compose exec dashboard python patikra.py
```

Rezultatas turi būti panašus į pateiktą (skaičiai gali skirtis), o paskutinė eilutė – „Patikra sėkminga.“

```text
Prisijungta. Laukiama demonstracinių įvykių…
Įrenginių – 4. Įrašų per 5 min. – 150.
Naujausių įspėjimų – 3. Aptiktų ATT&CK technikų – 2.
Grafana – Žurnalų analizė - Apžvalga
Patikra sėkminga.
```

## Testai

Visi 546 automatiniai testai vykdomi laikiname konteineryje. Demonstracija tuo metu gali veikti.

```sh
docker compose run --rm testai
```

Pirmiausia atsiunčiama iki 200 MB programų, todėl kelias minutes ekrane gali nieko nesikeisti. Patys testai trunka iki pusės minutės. Rezultatuose turi būti `328 passed` (detektorius) ir `218 passed` (skydelis). Žodžiai `1 warning` klaidos nereiškia.

## Darbo teiginių patikra

| Teiginys darbe | Kaip patikrinti |
| --- | --- |
| Visi 546 automatiniai testai sėkmingi (N8 reikalavimas) | Skyrius [Testai](#testai) |
| 21 taisyklių įspėjimų tipas susietas su ATT&CK technikomis (9 lentelė) | Failas [attack_catalog.py](../anomaly-detector/attack_catalog.py) ir puslapis „ATT&CK aprėptis“ |
| Taisyklių slenksčiai (8 lentelė) | Failai [common.py](../anomaly-detector/common.py), [detector.py](../anomaly-detector/detector.py), [windows_rules.py](../anomaly-detector/windows_rules.py) ir [linux_rules.py](../anomaly-detector/linux_rules.py), testai kataloge `anomaly-detector/tests/` ir [bandymas su savo įrašais](#bandymas-su-savo-įrašais) |
| Rezultatai su viešais OTRF ir AIT-LDS rinkiniais | [Vertinimo aprašas](../docs/vertinimas.md). OTRF dalis trunka 10–25 min. |
| Klaidingi įspėjimai, ATT&CK technikų aptikimas ir atmintis (16–18 lentelės) | Iš šio archyvo pakartoti negalima, nes laboratorijos žurnalai į jį neįtraukti. Bandymų eiga pateikta [laboratorijos apraše](../lab/README.md). |

## Sustabdymas ir pašalinimas

| Tikslas | Komanda |
| --- | --- |
| Sustabdyti sistemą ir palikti jos duomenis | `docker compose down` |
| Paleisti vėl | `docker compose up -d --build --wait` |
| Sustabdyti ir ištrinti įspėjimus, žurnalus bei paskyras | `docker compose down -v` |
| Ištrinti ir visus atsiųstus atvaizdus | `docker compose --profile testai down -v --rmi all` |

Tarpinius failus, susikaupusius kuriant atvaizdus, ištrina komanda `docker builder prune`. Ji apima ir kitų jūsų projektų failus, todėl prieš trindama paprašo patvirtinti. Kad patvirtintumėte, įrašykite `y` ir paspauskite „Enter“. Windows kompiuteryje laisvos vietos diske gali nepadaugėti, kol nepašalinta pati „Docker Desktop“.

Baigę darbą, uždarykite ir „Docker Desktop“, nes ji naudoja atmintį: dešiniuoju pelės klavišu spustelėkite jos piktogramą (banginį) ir pasirinkite „Quit Docker Desktop“. Windows kompiuteryje ją rasite paspaudę rodyklę „^“ prie laikrodžio, o macOS – viršutinėje meniu juostoje.

Jei „Docker Desktop“ įdiegėte tik šiai peržiūrai, ją galite pašalinti. Kartu ištrinami visi jos konteineriai, atvaizdai ir duomenys.

- Windows 11: atverkite „Settings“, „Apps“, „Installed apps“ (liet. „Parametrai“, „Programėlės“, „Įdiegtos programos“) ir pašalinkite „Docker Desktop“.
- Windows 10: atverkite „Settings“, „Apps“, „Apps & features“ (liet. „Parametrai“, „Programėlės“, „Programėlės ir funkcijos“) ir pašalinkite „Docker Desktop“.
- macOS: įvykdykite komandą `/Applications/Docker.app/Contents/MacOS/uninstall` ir programą „Docker“ perkelkite iš aplanko „Applications“ į šiukšlinę.

Windows kompiuteryje po to dar lieka atsisiųstas diegimo failas (apie 0,6 GB) ir WSL (apie 1,5 GB). Jei WSL niekam kitam nereikia, įvykdykite komandą `wsl --uninstall`. Kai Windows paklaus, ar leisti programai atlikti pakeitimus, spustelėkite „Yes“. Jei klausimo nematote, spustelėkite mirksinčią skydo piktogramą užduočių juostoje. Pašalinus WSL, jokio pranešimo nerodoma.

## Jei kas nors nepavyksta

Raskite savo klaidos pranešimo dalį lentelėje. Jei po pranešimu „Docker“ dar siūlo savo pagalbą („What's next“), klaidos priežastis parašyta virš šio siūlymo.

| Pranešimas | Priežastis | Ką daryti |
| --- | --- | --- |
| `The term 'docker' is not recognized`, `command not found`, `Command 'docker' not found` | „Docker“ neįdiegta arba terminalas atvertas prieš ją įdiegiant | Atverkite naują terminalo langą. Jei nepadeda, [įdiekite „Docker“](#docker-diegimas). |
| `failed to connect to the docker API`, `Cannot connect to the Docker daemon` | „Docker“ neveikia | Paleiskite „Docker Desktop“ ir palaukite, kol komanda `docker version` parodys dalį „Server“. Linux: `sudo systemctl start docker`. Jei vietoj „Docker Desktop“ naudojate „Rancher Desktop“, paleiskite ją, o jei ji jau veikia, jos lange spustelėkite „Preferences“, „Container Engine“, pasirinkite „dockerd (moby)“ ir spustelėkite „Apply“. |
| `permission denied while trying to connect` (Linux) | Paskyrai neleidžiama naudoti „Docker“ | Prieš komandą rašykite `sudo`. |
| `Virtualization is disabled in firmware`, `Virtualization support not detected` (Windows) | Išjungta virtualizacija | Įjunkite ją UEFI (BIOS) nustatymuose, žr. [Windows diegimo 1 žingsnį](#windows). |
| `Windows hypervisor is not running` (Windows) | Neveikia Windows hipervizorius, nors virtualizacija gali būti įjungta | Vykdykite „Docker Desktop“ lange pateiktus nurodymus ir paleiskite iš naujo kompiuterį. |
| `Nested virtualization is not available` (Windows) | Windows veikia virtualiojoje mašinoje, kurioje neleidžiama virtualizacija | Įjunkite ją virtualiosios mašinos nustatymuose (angl. *nested virtualization*) arba naudokite fizinį kompiuterį. |
| `Virtual Machine Platform`, `WSL not installed` (Windows) | Neįdiegta WSL arba po jos diegimo kompiuteris nepaleistas iš naujo | Atlikite [Windows diegimo 2 žingsnį](#windows), paleiskite kompiuterį iš naujo ir tęskite nuo 3 žingsnio. |
| `WSL needs updating` (Windows) | Sena WSL versija | Administratoriaus terminale įvykdykite `wsl --update` ir iš naujo paleiskite „Docker Desktop“. |
| `Docker VMM cannot use the hypervisor` (Windows) | Išjungta virtualizacija arba įdiegus WSL kompiuteris nepaleistas iš naujo | Pranešimo lange spustelėkite „Use a different VMM“. „Docker Desktop“ tada ima naudoti „WSL 2“. Jei pasirodo kitas pranešimas, jo taip pat ieškokite šioje lentelėje. |
| `Docker wants to access`, `user declined directory sharing` (Windows) | „Docker Desktop“ naudoja ne „WSL 2“, o kitą variklį, kuriam leidimo reikia kiekvienam demonstracijos failui | Į visus šešis klausimus atsakykite „Yes“. Jei atsakėte „No“, pakartokite paleidimo komandą. |
| `timed out dialing Hyper-V socket` (Windows, „Rancher Desktop“) | Įjungta „Kubernetes“, kurios demonstracijai nereikia | „Rancher Desktop“ lange spustelėkite „Preferences“, „Kubernetes“, nuimkite žymą nuo „Enable Kubernetes“ ir spustelėkite „Apply“. Tada uždarykite programą („Quit Rancher Desktop“), vėl ją paleiskite ir pakartokite paleidimo komandą. |
| `WSL is unresponsive` (Windows) | WSL neatsako | Pranešimo lange spustelėkite „Restart“. Jei nepadeda, paleiskite iš naujo kompiuterį. |
| `Docker Desktop is unable to start` arba komanda `docker` nieko neparodo (Windows) | „Docker Desktop“ neveikia, nors ir paleista | Priežastis parašyta „Docker Desktop“ lange. Ten rodomo pranešimo ieškokite šioje lentelėje. |
| `no configuration file provided: not found` | Terminalas atvertas ne kataloge `gynimas` | Pereikite į katalogą `gynimas`, žr. [paleidimo 2 žingsnį](#paleidimas). |
| `required variable ... is missing a value` | Terminalas atvertas kataloge virš `gynimas` | Įvykdykite `cd gynimas` ir pakartokite komandą. |
| `port is already allocated`, `ports are not available`, `address already in use` | Prievadą 18080 arba 13000 jau naudoja kita programa arba jį rezervavo Windows | Pasirinkite [kitus prievadus](#kiti-prievadai). |
| `toomanyrequests` | Pasiekta „Docker Hub“ atsisiuntimų riba, taikoma visam tinklui (pvz., universiteto) | Palaukite (ne ilgiau kaip 6 valandas), naudokite kitą tinklą arba prisijunkite nemokama „Docker“ paskyra (`docker login`). |
| `TLS handshake timeout`, `i/o timeout`, `Read timed out`, `Unable to connect`, `no such host`, `server misbehaving`, `No matching distribution found` | Nutrūko interneto ryšys arba jį riboja VPN ar ugniasienė | Pakartokite tą pačią komandą. Jau atsiųsti atvaizdai antrą kartą nesiunčiami. Jei klaida kartojasi, laikinai išjunkite VPN arba naudokite kitą tinklą. |
| `no space left on device` | Trūksta vietos diske | Atlaisvinkite bent 10 GB ir pakartokite komandą. |
| `container ... is unhealthy`, `dependency failed to start` | Dalis sistemos nespėjo pasileisti | Pakartokite paleidimo komandą. Jei klaida kartojasi, priežastį rasite komandos `docker compose logs --tail 50` rezultate. |
| `Permission denied` konteinerio žurnale (Fedora) | Paketas „moby-engine“ dėl SELinux neleidžia skaityti failų iš namų katalogo | Įdiekite „Docker“ pagal [jos kūrėjų instrukciją](https://docs.docker.com/engine/install/fedora/). |
| `unknown shorthand flag: 'd' in -d`, `unknown command: docker compose` | Neįdiegtas „Docker Compose“ | Įdiekite paketą, nurodytą skyriuje [Linux](#linux). |
| `service "dashboard" is not running` | Demonstracija nepaleista | Įvykdykite paleidimo komandą. |
| Prie konteinerių parašyta „Healthy“, bet puslapis naršyklėje neatsidaro | Netikslus adresas arba ryšį su konteineriais nutraukia VPN programa | Patikrinkite, ar adresas prasideda `http://`, o ne `https://`. Jei įjungtas VPN, laikinai jį išjunkite. |
| „Nepavyko patikrinti šių elementų“ | Kai kurios dalys dar neveikia | Po minutės patikrą pakartokite. |
| „Per daug nesėkmingų bandymų“ | Per 5 min. įvesti penki neteisingi slaptažodžiai | Palaukite, kol praeis nurodytas laikas (iki 5 min.). |
| Antivirusinė programa įspėja apie archyvo failą | Testuose ir laboratorijos scenarijuose yra atakų komandų pavyzdžių, kuriuos turi atpažinti taisyklės | Archyve kenkėjiškų programų nėra, „Microsoft Defender“ jame taip pat nieko nerado. Galite tęsti, nes demonstracijai šių failų nereikia. Be jų bus įvykdyti ne visi testai. |

### Kiti prievadai

Kataloge `gynimas` sukurkite failą `.env`, kuriame nurodyti laisvi prievadai, ir pakartokite paleidimo komandą. „PowerShell“ (Windows):

```powershell
Set-Content .env "DEMO_UI_PORT=18081`nDEMO_GRAFANA_PORT=13001"
```

macOS ir Linux:

```sh
printf 'DEMO_UI_PORT=18081\nDEMO_GRAFANA_PORT=13001\n' > .env
```

Skydelis tada pasiekiamas adresu http://127.0.0.1:18081, o „Grafana“ – http://127.0.0.1:13001/d/log-analysis-overview. Kad vėl būtų naudojami įprasti prievadai, failą `.env` ištrinkite komanda `rm .env` ir pakartokite paleidimo komandą.

### Jei „Docker“ įdiegti negalite

Windows 11 ir macOS kompiuteriuose vietoj „Docker Desktop“ galima naudoti nemokamą atvirojo kodo programą [„Rancher Desktop“](https://rancherdesktop.io/). Windows 11 sistemoje su ja išbandyta visa demonstracija. Programai ir demonstracijai ten prireikė apie 18 GB vietos diske. macOS sistemoje šis būdas nebandytas.

1. Windows kompiuteryje patikrinkite virtualizaciją ir įdiekite WSL ([Windows diegimo 1 ir 2 žingsniai](#windows)).

2. Iš „Rancher Desktop“ puslapio atsisiųskite savo sistemai skirtą failą ir jį atverkite.

   - Windows: tinka „Download for Windows (x64)“ (apie 0,7 GB). Sutikite su licencija ir palikite siūlomus nustatymus. Kai Windows paklaus, ar leisti programai atlikti pakeitimus, spustelėkite „Yes“ (liet. „Taip“). Diegimo pabaigoje pažymėkite „Run Rancher Desktop“ ir spustelėkite „Finish“. Jei programos lango nematote, spustelėkite jos piktogramą užduočių juostoje.
   - macOS: programą nutempkite į aplanką „Applications“ ir ją paleiskite.

3. Pirmame „Rancher Desktop“ lange nuimkite žymą nuo „Enable Kubernetes“, nes demonstracijai „Kubernetes“ nereikalinga, o ją įjungus paleidimas gali nutrūkti. Palikite pasirinktą „dockerd (moby)“ ir spustelėkite „OK“. Jei tuo metu atsiveria ir langas „Welcome to Windows Subsystem for Linux“, jį uždarykite.

4. Palaukite kelias minutes, kol lango apačioje nebeliks eigos juostos. Tada naujame terminalo lange įvykdykite `docker version`. Turi būti rodomos dalys „Client“ ir „Server“.

Toliau tęskite nuo skyriaus [Paleidimas](#paleidimas). Visos šio vadovo komandos tinka be pakeitimų. Iš naujo įjungę kompiuterį, „Start“ meniu įrašykite „rancher“ ir paleiskite „Rancher Desktop“ (įrašai su pingvinu yra ne ši programa, o WSL sistemos). Baigę darbą, dešiniuoju pelės klavišu spustelėkite jos piktogramą prie laikrodžio ir pasirinkite „Quit Rancher Desktop“.

Jei „Rancher Desktop“ įdiegėte tik šiai peržiūrai, jos lange atverkite „Troubleshooting“, spustelėkite „Factory Reset“ ir tą patį patvirtinkite kitame lange. Taip ištrinami konteineriai ir atvaizdai (apie 7 GB), kurie kitaip liktų diske. Tada Windows kompiuteryje programą pašalinkite taip pat kaip „Docker Desktop“ (žr. [Sustabdymas ir pašalinimas](#sustabdymas-ir-pašalinimas)), o macOS kompiuteryje perkelkite ją iš aplanko „Applications“ į šiukšlinę.

Jei diegti programų negalite, sistemos puslapius peržiūrėkite šio vadovo paveiksluose ir darbo 5 priede (27–35 pav.), o aptikimo taisykles ir testus – programos kode. Nuo ko pradėti skaityti kodą, nurodyta [README faile](../README.md#kodo-išdėstymas).
