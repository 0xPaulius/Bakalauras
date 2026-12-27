# Centralizuota žurnalų analizės ir anomalijų aptikimo sistema mažoms įmonėms

Pauliaus Turausko bakalauro baigiamojo darbo programa. Vilniaus universiteto Kauno fakultetas, 2026 m.

Sistema surenka serverių, darbo kompiuterių ir tinklo įrenginių žurnalus į vieną kolektorių, ieško juose atakų požymių ir rodo įspėjimus valdymo skydelyje. Prie įspėjimo pateikiamos jį sukėlusios žurnalo eilutės, susijusios MITRE ATT&CK technikos ir rekomendacija, ką daryti.

## Nuo ko pradėti

Pirmiausia išskleiskite visą archyvą. Windows kompiuteryje dešiniuoju pelės klavišu spustelėkite archyvą, pasirinkite „Extract All...“ (liet. „Išskleisti visus...“) ir nurodykite trumpą kelią, pvz., `C:\bakalauras`. Kol archyvas neišskleistas, nuorodos į kitus vadovus neveikia.

| Tikslas | Kur aprašyta | Trukmė ir sąlygos |
| --- | --- | --- |
| Įdiegti „Docker“, jei kompiuteryje jos dar nėra | [Demonstracijos vadovas](gynimas/README.md#ko-reikia) | 10–20 min. |
| Paleisti sistemą savo kompiuteryje | [Demonstracija](#demonstracija) | 10–30 min. |
| Peržiūrėti sistemos puslapius ir išbandyti atakų aptikimą | [Demonstracijos vadovas](gynimas/README.md#peržiūra) | 20–30 min. |
| Paleisti automatinius testus | [Testai](#testai) | 1–5 min. |
| Peržiūrėti programos kodą | [Kodo išdėstymas](#kodo-išdėstymas) | – |
| Pakartoti vertinimą su viešais duomenų rinkiniais | [Vertinimas](docs/vertinimas.md) | nuo 10 min. |
| Įdiegti sistemą tinkle ir prijungti kompiuterius | [Diegimas ir priežiūra](docs/diegimas.md) | reikia Linux kompiuterio |
| Pakartoti laboratorijos bandymus | [Laboratorijos aprašas](lab/README.md) | kelios dienos, reikia trijų virtualiųjų mašinų |

Programai įvertinti pakanka pirmųjų penkių eilučių. Kitos skirtos tiems, kas nori sistemą įdiegti arba pakartoti tyrimą.

Visi vadovai pateikti ir HTML formatu (pvz., `README.html`), todėl juos patogu skaityti naršyklėje. Windows tokio failo pavadinimą rodo be galūnės, su naršyklės piktograma.

## Demonstracija

Demonstracija veikia viename Windows, macOS arba Linux kompiuteryje. Ji imituoja keturis įrenginius, sugeneruoja atakos žurnalus ir parodo, kaip sistema tą ataką aptinka. Prie kitų kompiuterių demonstracija nesijungia.

Reikia „Docker Desktop“ (Windows, macOS) arba „Docker Engine“ su „Docker Compose“ (Linux), interneto ryšio ir apie 6 GB vietos diske. Jei „Docker Desktop“ dar neįdiegta, macOS kompiuteryje iš viso reikia apie 10 GB, o Windows – apie 14 GB. Jei „Docker“ kompiuteryje dar nėra, pradėkite nuo [diegimo žingsnių](gynimas/README.md#docker-diegimas).

1. Išskleiskite visą archyvą ir jo kataloge `gynimas` atverkite terminalą („PowerShell“ arba „Terminal“). Visos toliau pateiktos komandos vykdomos šiame kataloge.

2. Paleiskite sistemą šia komanda. Pirmą kartą atsiunčiama apie 1,1 GB, todėl paleidimas gali užtrukti nuo kelių minučių iki pusvalandžio. Pabaigoje prie visų šešių konteinerių turi būti parašyta „Healthy“.

   ```sh
   docker compose up -d --build --wait
   ```

3. Naršyklėje atverkite valdymo skydelį http://127.0.0.1:18080 ir prisijunkite. Naudotojo vardas `admin`, slaptažodis `Bakalauras-demo`. Tais pačiais duomenimis prisijungsite ir prie „Grafana“ adresu http://127.0.0.1:13000/d/log-analysis-overview.

4. Patikrinkite, ar veikia visos sistemos dalys. Paskutinė eilutė turi būti „Patikra sėkminga.“

   ```sh
   docker compose exec dashboard python patikra.py
   ```

5. Baigę peržiūrą, sustabdykite demonstraciją ir ištrinkite jos duomenis.

   ```sh
   docker compose down -v
   ```

Ką verta peržiūrėti kiekviename puslapyje, kaip sistemą išbandyti su savo įrašais ir ką daryti, jei paleisti nepavyksta, aprašyta [demonstracijos vadove](gynimas/README.md).

## Testai

Visus 546 automatinius testus (328 detektoriaus ir 218 skydelio) paleidžia viena komanda, vykdoma tame pačiame kataloge `gynimas`. Ji naudoja laikiną konteinerį, todėl „Python“ ir „Node.js“ kompiuteryje nereikia.

```sh
docker compose run --rm testai
```

Daugiausia laiko užima priklausomybių atsisiuntimas, o patys testai trunka iki pusės minutės. Rezultatuose turi būti `328 passed` ir `218 passed`. Kaip testus vykdyti be „Docker“, nurodyta [vertinimo apraše](docs/vertinimas.md#testai-be-docker).

## Demonstracija ir visa sistema

Demonstracija naudoja tą patį detektoriaus ir skydelio kodą bei tuos pačius konfigūracijos failus kaip ir visa sistema, tačiau skirta tik peržiūrai.

| | Demonstracija | Visa sistema |
| --- | --- | --- |
| Paskirtis | Peržiūra viename kompiuteryje | Įmonės tinklo stebėjimas |
| Operacinė sistema | Windows, macOS arba Linux | Linux |
| Paslaugų aprašas | `gynimas/compose.yaml` | `docker-compose.yml` |
| Žurnalai | Imituojami įrenginiai ir sugeneruota ataka | Prijungti kompiuteriai, serveriai ir tinklo įrenginiai |
| Pasiekiamumas | Tik tame pačiame kompiuteryje | Visame tinkle, gamybiniu režimu per HTTPS |
| Nenaudojama | TLS, telemetrijos priėmimo mazgas, kompiuterių prijungimas | – |

Darbo 4 priedo dalyje „Demonstracinis diegimas“ aprašytas visos sistemos paleidimas Linux kompiuteryje, o ne ši demonstracija.

## Kaip veikia sistema

Syslog pranešimus priima „syslog-ng“, o Windows kompiuterių įvykius – telemetrijos priėmimo mazgas („Grafana Alloy“), kuris tikrina klientų sertifikatus. Visi įrašai saugomi „Loki“ saugykloje. Detektorius juos tikrina kas 5 s (gamybiniu režimu kas 60 s) ir naujus įspėjimus įrašo į istoriją, kurią rodo skydelis.

| Aptikimo sluoksnis | Ką aptinka |
| --- | --- |
| Taisyklės | 21 įspėjimų tipas pagal syslog (3), Windows (14) ir Linux auditd (4) įrašus. Visi tipai susieti su ATT&CK technikomis. |
| Statistinis | Žurnalų kiekio šuolis (z balas didesnis nei 3) ir klaidų dalis, viršijanti 30 %. |
| Mašininio mokymosi (ML) | Nuokrypiai nuo įprastos veiklos, nustatomi izoliacijos miško metodu (angl. *Isolation Forest*). Nuolatinės stebėsenos metu sluoksnis išjungtas dėl klaidingų įspėjimų ir vertinamas atskirai. |

## Kodo išdėstymas

| Vieta | Paskirtis | Aprašyta darbe |
| --- | --- | --- |
| `anomaly-detector/` | Anomalijų detektorius: aptikimo variklis, syslog taisyklės, statistinis ir ML sluoksniai (`detector.py`), Windows ir Linux taisyklės (`windows_rules.py`, `linux_rules.py`), sąsaja su ATT&CK (`attack_catalog.py`) | 2.4 ir 3.2 poskyriai, 8 ir 9 lentelės |
| `anomaly-detector/evaluation/` | Vertinimo įrankis: rinkinių įkėlimas, žurnalų atkartojimas ir rodiklių skaičiavimas | 3.2, 4.1 ir 4.3 poskyriai |
| `dashboard/app/` | Valdymo skydelis: REST API ir SSE maršrutai (`routers/`), serverio paslaugos (`services/`), naudotojo sąsaja (`static/`) | 3.2 ir 3.3 poskyriai, 28 lentelė |
| `config/` | „syslog-ng“, „Alloy“, „Loki“ ir „Grafana“ konfigūracija | 3.1 poskyris, 3 priedas |
| `docker-compose.yml`, `docker-compose.prod.yml` | Visos sistemos paslaugos ir gamybinio režimo nustatymai | 3.1 poskyris, 29 lentelė |
| `setup-collector.sh`, `tools/gen-certs.sh`, `onboarding/` | Kolektoriaus diegimas, sertifikatai, Windows ir Linux kompiuterių prijungimas | 3.3 poskyris, 4 priedas |
| `lab/`, `tools/measure_resources.sh` | Laboratorijos bandymų scenarijai ir išteklių matavimas | 4.1, 4.3 ir 4.4 poskyriai |
| `anomaly-detector/tests/`, `dashboard/tests/` | Automatiniai testai | 4.1 ir 4.2 poskyriai |
| `gynimas/` | Demonstracijos paslaugos (`compose.yaml`), jos vadovas, automatinė patikra ir testų paleidimas | – |
| `docs/` | Diegimo, priežiūros ir vertinimo aprašai | 4 priedas |
| `demo.sh`, `setup-host-syslog-ng.sh` | Veikiančios visos sistemos pristatymo komandos ir kolektoriaus kompiuterio žurnalų siuntimas | – |

Detektoriaus kodą patogu pradėti skaityti nuo metodo `Engine.run_cycle` faile [detector.py](anomaly-detector/detector.py), nes jis įvykdo vieną aptikimo ciklą (darbo 11 pav.). Skydelio serverio dalies pradžia yra [dashboard/app/main.py](dashboard/app/main.py), o naudotojo sąsajos – [dashboard/app/static/js/main.js](dashboard/app/static/js/main.js).

## Kas sukurta baigiamajame darbe

Iš autoriaus 2026 m. kursinio darbo perimtas syslog pranešimų surinkimas per UDP ir TCP, „Loki“ ir „Grafana“ naudojimas, trijų sluoksnių detektorius su trimis syslog taisyklėmis ir dvikalbis skydelis su įrenginių žemėlapiu, tiesioginiais atnaujinimais ir HTTP pranešimais. Baigiamajame darbe programa „Promtail“, kurios gamintojas nebepalaiko, pakeista „Grafana Alloy“. Be to, pridėta:

- syslog priėmimas per TLS, telemetrijos priėmimo mazgas, diegimo paketai Windows ir Linux kompiuteriams;
- 18 taisyklių Windows ir Linux įvykiams;
- visų taisyklių įspėjimų tipų sąsaja su ATT&CK technikomis;
- skydelio paskyros ir rolės, ATT&CK aprėpties ir įrenginio puslapiai;
- gamybinis režimas, įdiegiamas viena komanda;
- vertinimo įrankis ir laboratorijos bandymų scenarijai.

Abi versijos palygintos darbo 3 priedo 26 lentelėje.

## Naudojamos programos

| Programa | Versija | Paskirtis |
| --- | --- | --- |
| syslog-ng | 4.13.1 | Syslog pranešimų priėmimas |
| Grafana Alloy | 1.23.0 | Žurnalų perdavimas į „Loki“, telemetrijos priėmimo mazgas ir Windows agentas |
| Grafana Loki | 3.7.11 | Žurnalų saugykla |
| Grafana | 13.4.1 | Žurnalų grafikai |
| Python | 3.15 | Detektorius („scikit-learn“) ir skydelio serverio dalis („FastAPI“) |
| Docker Compose | 2.24 ar naujesnė | Paslaugų paleidimas |

Darbo 12 lentelėje nurodyta „Grafana“ 13.4.0. Čia naudojama 2026-12-22 išleista 13.4.1 versija, kurioje gamintojas ištaisė saugumo spragas.

„Grafana“ ir „Loki“ platinamos pagal AGPLv3, „Alloy“ – pagal „Apache 2.0“, „syslog-ng“ – pagal LGPL ir GPL licencijas. Windows kompiuteriuose diegiama „Sysmon“ yra nemokama uždarojo kodo programa.

Skydelio kataloge `dashboard/app/static/` yra ir trečiųjų šalių failų: „Chart.js“ 4.6.3 ir „Tailwind CSS“ 4.3.5 (MIT licencija), šriftai „Inter“ (SIL OFL 1.1) ir „Material Symbols“ (Apache 2.0). Jie laikomi kartu su programa, kad skydelis veiktų be interneto ryšio. Licencijų tekstai pateikti faile [LICENSES.txt](dashboard/app/static/LICENSES.txt).

## Kas neįtraukta

Kartu su kodu nepateikiami tyrimo duomenų rinkiniai, bandymų rezultatai ir autoriaus darbo užrašai. Viešus rinkinius atsiunčia vertinimo įrankis ([aprašas](docs/vertinimas.md)). Visos sistemos slaptažodžiai ir sertifikatai sukuriami ją diegiant, todėl kode jų nėra. Kode įrašytas tik demonstracijos slaptažodis, nes ji pasiekiama tik tame pačiame kompiuteryje.
