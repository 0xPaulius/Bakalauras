# Vertinimo vadovas

Vadovas skirtas bakalauro darbo matavimams su viešais įvykių žurnalų rinkiniais OTRF ir AIT-LDS pakartoti. Sistemai naudoti jų nereikia. Matavimai su OTRF trunka 5–25 min., o su AIT-LDS – nuo 20 min. iki kelių valandų.

Darbo 16–18 lentelėse pateikti laboratorijos bandymų rezultatai. Šiems bandymams pakartoti reikia virtualiųjų mašinų ir daugiau nei paros. Jie aprašyti [laboratorijos vadove](../lab/README.md).

## Kaip vyksta matavimas

Detektorius yra programos dalis, kuri žurnaluose ieško atakų požymių. Matavimui naudojami žurnalai su atakomis, kurių laikas žinomas. Vertinimo įrankis šiuos žurnalus pateikia detektoriui ir suskaičiuoja, kiek atakų detektorius aptiko ir kiek kartų įspėjo be reikalo.

Detektorių sudaro trys sluoksniai:

- `rule` įspėja pagal taisykles, pvz., po penkių nesėkmingų prisijungimų iš vieno adreso;
- `statistical` įspėja, kai įrašų arba klaidų neįprastai daug;
- `ml` yra mašininio mokymosi (ML) modelis, kuris įspėja, kai žurnalai skiriasi nuo įprastų.

## Pasirengimas

Reikia „Docker“, programos kopijos, interneto ryšio, 3,5 GB laisvos atminties (RAM) ir 5 GB laisvos vietos diske.

- **Ubuntu.** Atlikite [diegimo vadovo](diegimas.md#pasirengimas) 1 ir 2 pasirengimo žingsnius.
- **Kitos sistemos.** Įdiekite ir paleiskite [„Docker“](https://docs.docker.com/get-started/get-docker/). Linux kompiuteryje dar įvykdykite `sudo usermod -aG docker "$USER"`, atsijunkite ir vėl prisijunkite. Tada atsisiųskite ir išskleiskite [programos archyvą](https://github.com/0xPaulius/bakalauras/archive/refs/heads/main.zip).

Komandas vykdykite po vieną pagrindiniame projekto kataloge, kuriame yra failas `docker-compose.yml`. Palaukite, kol terminale vėl pasirodys eilutė su katalogo pavadinimu. **Komandos nenutraukite, net jei ji ilgai nieko nerodo.** Pasirengimo ir išvalymo komandos turi baigtis be klaidų. Matavimo komandos dar turi parodyti nurodytus užrašus.

Sukurkite katalogus rinkiniams ir rezultatams.

```sh
mkdir datasets
mkdir eval-results
```

## OTRF rinkinys

Naudojami 107 Windows žurnalai, įrašyti vykdant atakas. Jais tikrinama, kiek atakų aptinka taisyklės.

1. **Atsisiųskite rinkinį.** Pabaigoje rodoma eilutė „Licencija: …“.

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm --no-deps evaluator fetch otrf
   ```

2. **Įkelkite rinkinį į žurnalų saugyklą „Loki“.** Komanda `ingest` pabaigoje parodo `731937 įvykių`.

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm evaluator ingest otrf --scenario-dir /datasets/otrf --dataset otrf-windows
   ```

3. **Paleiskite detektorių.** Pabaigoje rodoma eilutė „Ciklai įrašyti: …“.

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm evaluator run --dataset otrf-windows --run-id rules
   ```

4. **Apskaičiuokite rezultatus.** Ekrane parodoma po eilutę kiekvienam sluoksniui ir visiems kartu (`combined`).

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm evaluator score --dataset otrf-windows --run-id rules
   ```

5. **Palyginkite [rezultatus](#rezultatai).**

## AIT-LDS rinkinys

Naudojami 4 parų žurnalai iš 10 įrenginių. Jais tikrinama, ar ML modelis geriau aptinka atakas ir rečiau įspėja be reikalo nei statistinis sluoksnis. Lyginami trys modelio variantai, todėl detektorius paleidžiamas tris kartus.

3–5 žingsniuose vykdykite po dvi komandas. Pirmoji paleidžia detektorių, kuris paprastai dirba iki 30 min. Palaukite, kol pasirodys eilutė „Ciklai įrašyti: …“, net jei detektorius užtruktų ilgiau. Antroji komanda (`score`) parodo kiekvieno sluoksnio rezultatus ir bendrą eilutę (`combined`).

1. **Atsisiųskite rinkinį.** Tai kartais trunka ilgiau nei valandą. Pabaigoje rodoma eilutė „Licencija: …“.

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm --no-deps evaluator fetch ait --scenario russellmitchell
   ```

2. **Įkelkite rinkinį.** Pabaigoje rodoma `112203 įvykių`.

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm evaluator ingest ait --scenario-dir /datasets/ait/russellmitchell --dataset ait-russellmitchell
   ```

3. **Išbandykite nuolat atnaujinamą modelį.**

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm evaluator run --dataset ait-russellmitchell --run-id ml --ml
   ```

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm evaluator score --dataset ait-russellmitchell --run-id ml
   ```

4. **Išbandykite modelį, kuris tik vieną kartą mokomas iš 2 000 pavyzdžių.**

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm -e ML_TRAINING_MODE=frozen -e ML_MAX_TRAINING_SAMPLES=2000 evaluator run --dataset ait-russellmitchell --run-id ml-frozen --ml
   ```

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm evaluator score --dataset ait-russellmitchell --run-id ml-frozen
   ```

5. **Išbandykite modelį, vieną kartą mokomą iš 500 pavyzdžių.**

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm -e ML_TRAINING_MODE=frozen -e ML_MAX_TRAINING_SAMPLES=500 evaluator run --dataset ait-russellmitchell --run-id ml-frozen-500 --ml
   ```

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm evaluator score --dataset ait-russellmitchell --run-id ml-frozen-500
   ```

## Rezultatai

Su lentele lyginkite skaičius, kuriuos ekrane parodė komanda `score`. Sluoksnio eilutė baigiasi trimis skaičiais, pvz., `TP/FP/FN=90/0/135`. Skaičiuojami 5 min. laikotarpiai (langai):

- `TP` (pirmasis skaičius) rodo, keliuose languose su ataka sluoksnis įspėjo (kuo daugiau, tuo geriau);
- `FP` (antrasis skaičius) rodo, keliuose languose be atakos sluoksnis įspėjo be reikalo (kuo mažiau, tuo geriau).

Šie skaičiai turi sutapti tiksliai. Jei lentelėje parašyta „90 iš 225“, ekrane turi būti 90. Trečiojo skaičiaus lyginti nereikia.

| Komandos `score` parinktis | Sluoksnis | `TP`: įspėta languose su ataka | `FP`: įspėta languose be atakos |
| --- | --- | --- | --- |
| `--run-id rules` | `rule` | 90 iš 225 | 0 iš 499 |
| `--run-id ml` | `statistical` | 2 iš 4 | 44 iš 1 148 |
| `--run-id ml` | `ml` | 4 iš 4 | 341 iš 1 148 |
| `--run-id ml-frozen` | `ml` | 2 iš 4 | 263 iš 1 148 (22,9 %) |
| `--run-id ml-frozen-500` | `ml` | 2 iš 4 | 586 iš 1 148 (51,0 %) |

Jei komandos `score` eilutėje beveik vien nuliai, o lentelėje tokios eilutės nėra, tas sluoksnis neskirtas rinkinio atakoms aptikti.

Lentelėje pateikti bakalauro darbo rezultatai (darbo 52 puslapis). Paskutinių dviejų eilučių `FP` reikšmės darbe nurodytos tik procentais.

OTRF rinkinyje visi langai be atakos yra tušti. Todėl reikšmė „0 iš 499“ neparodo, kaip dažnai taisyklės įspėja be reikalo. Šį dažnį rasite darbo 16 lentelėje.

## Jei kas nors nepavyko

| Kas nutiko | Ką daryti |
| --- | --- |
| Pranešime minimas failas `docker-compose.yml` | Terminalas atvertas kitame kataloge. Pereikite į pagrindinį projekto katalogą. |
| `permission denied` (Linux) | Įvykdykite `sudo usermod -aG docker "$USER"`, atsijunkite ir vėl prisijunkite. |
| `PermissionError` (Linux) | Įvykdykite `echo "EVAL_UID=$(id -u)" >> .env` ir `echo "EVAL_GID=$(id -g)" >> .env`. Jei nepavyko `ingest`, [išvalykite duomenis](#išvalymas). Pakartokite nepavykusią komandą. |
| `OSError: [Errno 22]` (Windows) | Antivirusinė programa užblokavo rinkinio failą, nes jame įrašytos atakų komandos. Atnaujinkite antivirusinę programą ir pakartokite nepavykusią komandą. |
| `504 Server Error` | Rinkinio svetainė neatsako. Komandą pakartokite vėliau. |
| Komanda `ingest` nutrūko arba parodė per mažai įvykių | Uždarykite kitas programas ir patikrinkite, ar pakanka [atminties ir vietos diske](#pasirengimas). Linux kompiuteryje diskas turi būti užpildytas mažiau nei 90 %. Jei rodoma `FileNotFoundError` arba įvykių per mažai, pakartokite atsisiuntimą. [Išvalykite duomenis](#išvalymas) ir pakartokite `ingest`. |
| Nepavyko kuri nors kita komanda | Pakartokite nepavykusią komandą. Nutrūkęs atsisiuntimas bus tęsiamas. |
| Rezultatai nesutampa su lentele | [Išvalykite duomenis](#išvalymas) ir pakartokite matavimą nuo `ingest`. Jei vėl nesutampa, patikrinkite, ar atsisiuntimas baigėsi eilute „Licencija: …“. Su „Mac“ kompiuteriu matavimai neišbandyti. |

## Išvalymas

Prieš kartodami `ingest`, šia komanda ištrinkite į „Loki“ įkeltus įrašus. Katalogų dar netrinkite.

```sh
docker compose -p vertinimas -f docker-compose.yml --profile eval down -v --rmi local
```

Baigę visus matavimus, įvykdykite šią komandą ir ištrinkite katalogus `datasets` bei `eval-results`. Įdiegtos sistemos duomenys išlieka.
