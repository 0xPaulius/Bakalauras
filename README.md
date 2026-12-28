# Centralizuota žurnalų analizės ir anomalijų aptikimo sistema mažoms įmonėms

Pauliaus Turausko bakalauro baigiamojo darbo programa. Vilniaus universiteto Kauno fakultetas, 2026 m.

Sistema renka kompiuterių, serverių ir tinklo įrenginių žurnalus, ieško juose atakų požymių ir rodo įspėjimus valdymo skydelyje. Demonstracija veikia viename Windows, macOS arba Linux kompiuteryje. Ji imituoja keturis įrenginius ir vieną ataką, o prie kitų kompiuterių nesijungia. Detektoriaus ir skydelio kodas joje toks pat kaip visoje sistemoje.

## Paleidimas

1. **Išskleiskite visą archyvą.**
   - Windows: dešiniuoju pelės klavišu spustelėkite archyvą, pasirinkite „Extract All...“ (liet. „Išskleisti visus...“) ir nurodykite katalogą `C:\bakalauras`.
   - macOS ir Linux: išskleistą katalogą perkelkite į savo namų katalogą.

   Tada šį vadovą (failą `README.html` su naršyklės piktograma) atverkite iš išskleisto katalogo, nes kitaip neveiks nuorodos.

2. **[Įdiekite „Docker“](gynimas/README.md#docker-diegimas), jei jos dar neturite.** Ši programa paleidžia demonstracijos dalis atskiruose konteineriuose.

3. **Paleiskite „Docker Desktop“ ir palaukite, kol jos lango apačioje pasirodys užrašas „Engine running“.** Iki tol `docker` komandos neveikia. Linux kompiuteryje vietoj to įvykdykite `sudo systemctl start docker` ir prieš kiekvieną `docker` komandą rašykite `sudo`.

4. **Atverkite terminalą kataloge `gynimas`.** Šį katalogą rasite išskleistame kataloge `programos_kodas_Paulius_Turauskas`.
   - Windows: atverkite katalogą `gynimas`, dešiniuoju pelės klavišu spustelėkite tuščią vietą ir pasirinkite „Open in Terminal“ (liet. „Atidaryti naudojant terminalą“). Jei tokio punkto nėra, lango adreso juostoje įrašykite `powershell` ir paspauskite „Enter“.
   - macOS: „Finder“ lange atverkite katalogą `gynimas`. Kelio juostoje lango apačioje (ji įjungiama meniu „View“, „Show Path Bar“) dešiniuoju pelės klavišu spustelėkite „gynimas“ ir pasirinkite „Open in Terminal“.

   Terminalo eilutėje turite matyti katalogo pavadinimą `gynimas`.

5. **Įklijuokite į terminalą šią paleidimo komandą ir paspauskite „Enter“.**

   ```sh
   docker compose up -d --build --wait
   ```

   **Palaukite, kol prie visų šešių konteinerių bus parašyta „Healthy“.** Pirmą kartą atsiunčiama apie 1,1 GB (diske reikia 6 GB vietos), todėl paleidimas trunka nuo kelių minučių iki pusvalandžio.

6. **Naršyklėje atverkite http://127.0.0.1:18080 ir prisijunkite vardu `admin` ir slaptažodžiu `Bakalauras-demo`.** Pirmieji įrašai puslapyje „Apžvalga“ pasirodo per minutę.

Toliau peržiūrėkite skydelio puslapius pagal [demonstracijos vadovą](gynimas/README.md#ką-peržiūrėti).

### Jei paleisti nepavyko

| Pranešimas | Ką daryti |
| --- | --- |
| `failed to connect to the docker API`, `The system cannot find the file specified`, `Cannot connect to the Docker daemon` | „Docker“ dar neveikia. Katalogo nekeiskite, atlikite 3 žingsnį ir komandą pakartokite. |
| `'docker' is not recognized`, `command not found` | Atverkite naują terminalo langą. Jei nepadeda, atlikite 2 žingsnį. |
| `no configuration file provided` | Terminalas atvertas kitame kataloge. Pakartokite 4 žingsnį. |

Kiti pranešimai paaiškinti [klaidų lentelėje](gynimas/README.md#klaidos).

## Patikra, testai ir sustabdymas

Komandas vykdykite tame pačiame terminalo lange.

| Tikslas | Komanda | Ką turite matyti |
| --- | --- | --- |
| Patikrinti, ar viskas veikia | `docker compose exec dashboard python patikra.py` | Paskutinė eilutė – „Patikra sėkminga.“ Jei jos nėra, po minutės pakartokite. |
| Paleisti visus 546 testus | `docker compose run --rm testai` | Po kelių minučių – `328 passed` ir `218 passed`. |
| Sustabdyti ir ištrinti duomenis | `docker compose down -v` | Prie konteinerių – „Removed“. |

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

- Kuo sistema skiriasi nuo kursiniame darbe sukurtos sistemos, parodyta darbo 26 lentelėje.
- Darbo 12 lentelėje nurodyta „Grafana“ 13.4.0, o čia naudojama 13.4.1, kurioje ištaisytos saugumo spragos.
- Kode įrašytas slaptažodis skirtas tik demonstracijai ir bandymams. Diegiant sistemą įmonėje, slaptažodžius sugeneruoja `setup-collector.sh`.
- Skydelio bibliotekų ir šriftų licencijos pateiktos faile [LICENSES.txt](dashboard/app/static/LICENSES.txt).
- Tyrimo duomenys ir bandymų rezultatai į archyvą neįtraukti.
