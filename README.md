# Centralizuota žurnalų analizės ir anomalijų aptikimo sistema mažoms įmonėms

Pauliaus Turausko bakalauro baigiamojo darbo programa. Vilniaus universiteto Kauno fakultetas, 2026 m.

Sistema renka kompiuterių, serverių ir tinklo įrenginių žurnalus. Detektorius yra programos dalis, kuri žurnaluose ieško atakų požymių. Aptikusi tokių požymių, sistema rodo įspėjimus valdymo skydelyje.

Demonstracija veikia viename Windows, macOS arba Linux kompiuteryje. Ji imituoja keturis įrenginius ir vieną ataką, o prie kitų kompiuterių nesijungia. Detektoriaus ir skydelio kodas joje toks pat kaip visoje sistemoje.

Demonstracijai reikia atskiros programos „Docker“. Jei pradėsite nuo jos diegimo, iš viso numatykite iki 80 min. Diegimas trunka apie 10–20 min., pirmas paleidimas – iki pusvalandžio, o peržiūra – 20–30 min.

Jei laiko mažai, peržiūrėkite [demonstracijos vadovo paveikslus](gynimas/README.md#ką-peržiūrėti). Daugiau paveikslų rasite atskirai pateikto bakalauro darbo 5 priede.

## Paleidimas

Pirmiausia atsisiųskite [programos archyvą](https://github.com/0xPaulius/bakalauras/archive/refs/heads/recenzentui.zip). Šio „GitHub“ puslapio neuždarykite, nes vadovus patogiausia skaityti jame.

1. **Išskleiskite visą archyvą.**
   - Windows: dešiniuoju pelės klavišu spustelėkite archyvą, pasirinkite „Extract All...“ (liet. „Išskleisti visus...“) ir nurodykite katalogą `C:\bakalauras`.
   - macOS ir Linux: išskleistą katalogą perkelkite į savo namų katalogą.

2. **Jei „Docker“ dar neturite, [įdiekite ją](gynimas/README.md#docker-diegimas).** „Docker“ paleidžia šešias demonstracijos dalis. Kiekviena veikia atskiroje aplinkoje, vadinamoje konteineriu.

3. **Windows ir macOS kompiuteriuose paleiskite „Docker Desktop“.** Palaukite, kol lango apačioje pasirodys užrašas „Engine running“. Iki tol `docker` komandos neveikia.

   Linux kompiuteryje programų meniu suraskite terminalą. Atverkite jį ir įvykdykite `sudo systemctl start docker`.

4. **Atverkite terminalą kataloge `gynimas`.** Šį katalogą rasite išskleistame kataloge `Bakalauras-recenzentui`.
   - Windows: atverkite katalogą `gynimas`, dešiniuoju pelės klavišu spustelėkite tuščią vietą ir pasirinkite „Open in Terminal“ (liet. „Atidaryti naudojant terminalą“). Jei tokio punkto nėra, lango adreso juostoje įrašykite `powershell` ir paspauskite „Enter“.
   - macOS: „Finder“ lange atverkite katalogą `gynimas`. Kelio juostoje lango apačioje (ji įjungiama meniu „View“, „Show Path Bar“) dešiniuoju pelės klavišu spustelėkite „gynimas“ ir pasirinkite „Open in Terminal“.
   - Linux kompiuteryje tame pačiame terminale įvykdykite `cd ~/Bakalauras-recenzentui/gynimas`.

   Terminalo eilutėje turite matyti katalogo pavadinimą `gynimas`.

5. **Paleiskite demonstraciją.** Linux kompiuteryje prieš šią ir visas kitas `docker` komandas rašykite `sudo`. Įklijuokite komandą į terminalą ir paspauskite „Enter“.

   ```sh
   docker compose up -d --build --wait
   ```

   **Palaukite, kol prie visų šešių konteinerių bus parašyta „Healthy“.** Pirmą kartą atsiunčiama apie 1,1 GB duomenų. Demonstracijai reikia 6 GB vietos diske. Prie [„Docker“ diegimo vadove](gynimas/README.md#docker-diegimas) nurodyto kiekio šios vietos pridėti nereikia.

6. **Naršyklėje atverkite http://127.0.0.1:18080 ir prisijunkite vardu `admin` ir slaptažodžiu `Bakalauras-demo`.** Pirmieji įrašai puslapyje „Apžvalga“ pasirodo per minutę.

Toliau peržiūrėkite skydelio puslapius pagal [demonstracijos vadovą](gynimas/README.md#ką-peržiūrėti).

### Jei paleisti nepavyko

| Pranešimas | Ką daryti |
| --- | --- |
| `failed to connect to the docker API`, `The system cannot find the file specified`, `Cannot connect to the Docker daemon` | „Docker“ dar neveikia. Katalogo nekeiskite, atlikite 3 žingsnį ir komandą pakartokite. |
| `'docker' is not recognized`, `command not found` | Atverkite naują terminalo langą. Jei nepadeda, atlikite 2 žingsnį. |
| `no configuration file provided`, `no such service: testai` | Terminalas atvertas kitame kataloge. Pakartokite 4 žingsnį. |
| Paleisti penki konteineriai, ne šeši, o puslapis neatsiveria | Komanda įvykdyta pagrindiniame kataloge, ne kataloge `gynimas`. Tame pačiame lange įvykdykite `docker compose down -v` ir pakartokite 4 ir 5 žingsnius. |

Kiti pranešimai paaiškinti [klaidų lentelėje](gynimas/README.md#klaidos).

## Patikra, testai ir sustabdymas

Jei norite tik pamatyti, kaip programa veikia, testų paleisti nereikia. Pasirinktą komandą vykdykite tame pačiame terminalo lange.

| Tikslas | Komanda | Ką turite matyti |
| --- | --- | --- |
| Patikrinti, ar viskas veikia | `docker compose exec dashboard python patikra.py` | Paskutinė eilutė – „Patikra sėkminga.“ Jei jos nėra, po minutės pakartokite. |
| Paleisti visus 546 testus | `docker compose run --rm testai` | Po kelių minučių – `328 passed` ir `218 passed`. |
| Sustabdyti demonstraciją ir pašalinti jos konteinerius, žurnalus, įspėjimus bei paskyras | `docker compose down -v` | Prie konteinerių – „Removed“. |

Pašalinus demonstraciją, lieka išskleisto archyvo failai, „Docker“ programa ir atsiųsti konteinerių atvaizdai. Atvaizdas yra šablonas, pagal kurį „Docker“ sukuria konteinerį. Jei norite išsaugoti duomenis arba pašalinti ir atvaizdus, pasirinkite [kitą sustabdymo komandą](gynimas/README.md#sustabdymas-ir-pašalinimas).

## Kiti vadovai

- [Demonstracija](gynimas/README.md): kaip įdiegti „Docker“, ką peržiūrėti, [kaip patikrinti, ar sistema atitinka reikalavimus](gynimas/README.md#reikalavimų-patikra), ir [kaip ją vėl paleisti arba pašalinti](gynimas/README.md#sustabdymas-ir-pašalinimas).
- [Vertinimas](docs/vertinimas.md): kaip patikrinti darbo teiginius ir pakartoti matavimus su viešais duomenų rinkiniais.
- [Diegimas](docs/diegimas.md): kaip visą sistemą įdiegti įmonėje (darbo 4 priedas).
- [Laboratorija](lab/README.md): kaip pakartoti bandymus virtualiosiose mašinose.

## Kodo išdėstymas

| Vieta | Paskirtis | Aprašyta darbe |
| --- | --- | --- |
| `anomaly-detector/` | Detektorius: aptikimo sluoksniai (`detector.py`), taisyklės (`windows_rules.py`, `linux_rules.py`), susiejimas su ATT&CK (`attack_catalog.py`) | 2.4 ir 3.2 poskyriai, 8 ir 9 lentelės |
| `anomaly-detector/evaluation/` | Vertinimo įrankis | 3.2, 4.1 ir 4.3 poskyriai |
| `dashboard/app/` | Valdymo skydelis: API (`routers/`), paslaugos (`services/`), naudotojo sąsaja (`static/`) | 3.2 ir 3.3 poskyriai, 28 lentelė |
| `config/`, `docker-compose.yml` | Visos sistemos paslaugos ir jų konfigūracija | 3.1 poskyris, 29 lentelė, 3 priedas |
| `setup-collector.sh`, `tools/`, `onboarding/` | Diegimas, sertifikatai, kompiuterių prijungimas | 3.3 poskyris, 4 priedas |
| `lab/`, `tools/measure_resources.sh` | Laboratorijos bandymai ir išteklių matavimas | 4.1, 4.3 ir 4.4 poskyriai |
| `anomaly-detector/tests/`, `dashboard/tests/` | Automatiniai testai | 4.1 ir 4.2 poskyriai |

Kodą patogu pradėti skaityti nuo failo [detector.py](anomaly-detector/detector.py) metodo `Engine.run_cycle`, kuris įvykdo vieną aptikimo ciklą (darbo 11 pav.).

## Pastabos

- Šioje šakoje pateikta darbe aprašyta programos versija su demonstracija. Nuolat naudoti skirta versija be demonstracijos yra šakoje [main](https://github.com/0xPaulius/bakalauras/tree/main).
- Kuo sistema skiriasi nuo kursiniame darbe sukurtos sistemos, parodyta darbo 26 lentelėje.
- Darbe aprašytos septynios nuolat veikiančios paslaugos, o demonstracijoje jų šešios. Joje nėra paslaugos `alloy-gateway`, nes jos reikia tik kitiems Windows kompiuteriams prijungti.
- Darbo 12 lentelėje nurodyta „Grafana“ 13.4.0, o čia naudojama 13.4.1, kurioje ištaisytos saugumo spragos.
- Kode įrašytas slaptažodis skirtas tik demonstracijai ir bandymams. Diegiant sistemą įmonėje, slaptažodžius sugeneruoja `setup-collector.sh`.
- Skydelio bibliotekų ir šriftų licencijos pateiktos faile [LICENSES.txt](dashboard/app/static/LICENSES.txt).
- Tyrimo duomenys ir bandymų rezultatai į archyvą neįtraukti.
