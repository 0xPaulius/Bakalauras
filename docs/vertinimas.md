# Vertinimas ir testai be „Docker“

Šiame apraše nurodyta, kaip pakartoti darbo 4.3 poskyryje pateiktus matavimus su viešais duomenų rinkiniais ir kaip automatinius testus vykdyti be „Docker“. Demonstracijai peržiūrėti šių veiksmų nereikia.

- [Ką galima pakartoti](#ką-galima-pakartoti)
- [Pasirengimas](#pasirengimas)
- [OTRF rinkinys](#otrf-rinkinys)
- [AIT-LDS rinkinys](#ait-lds-rinkinys)
- [Rezultatai](#rezultatai)
- [Išvalymas](#išvalymas)
- [Testai be Docker](#testai-be-docker)

## Ką galima pakartoti

Vertinimo įrankis žurnalus įkelia į atskirą „Loki“ egzempliorių ir juos analizuoja tuo pačiu detektoriaus kodu, tarsi įvykiai vyktų tuo metu. RQ1–RQ4 kode atitinka darbo tyrimo klausimus TK1–TK4.

Pagal šį aprašą gaunami darbe nurodyti OTRF ir AIT-LDS rinkinių rezultatai. Klaidingų įspėjimų, ATT&CK technikų aptikimo ir išteklių matavimai (darbo 16–18 lentelės) atlikti laboratorijoje. Jos žurnalai į archyvą neįtraukti, todėl šiuos matavimus galima pakartoti tik iš naujo atlikus [laboratorijos bandymus](../lab/README.md).

## Pasirengimas

Reikia „Docker“ ([diegimo žingsniai](../gynimas/README.md#docker-diegimas)) ir interneto ryšio. Komandos vykdomos pagrindiniame projekto kataloge, o ne kataloge `gynimas`. Jos tinka ir Linux ar macOS terminalui, ir „PowerShell“. Įklijuokite ir vykdykite jas po vieną, nes kitas kartu įklijuotas komandas gali perimti pirmosios paleistas konteineris.

Pirmiausia sukurkite `.env` failą, jei jo dar nėra, ir du katalogus, kad jie priklausytų jums, o ne „Docker“. Slaptažodžių `.env` faile vertinimui keisti nereikia.

```sh
cp .env.example .env
mkdir datasets
mkdir eval-results
```

Linux sistemoje patikrinkite savo naudotojo numerį komanda `id -u`. Jei jis ne 1000, `.env` faile nustatykite `EVAL_UID` ir `EVAL_GID`, kad įrankis galėtų rašyti į šiuos katalogus.

## OTRF rinkinys

Atsiunčiami 107 Windows atakų žurnalų rinkiniai (apie 55 MB). Visa seka trunka 5–20 min., o pirmą kartą dar kelias minutes kuriamas įrankio atvaizdas. Komandai `ingest` reikia apie 3,5 GB laisvos atminties. Jei jos trūksta, komanda nutrūksta be klaidos pranešimo, todėl pirmiausia kataloge `gynimas` [sustabdykite demonstraciją](../gynimas/README.md#sustabdymas-ir-pašalinimas) ir uždarykite kitas programas.

Komandos `ingest` ir `run` dirba po kelias minutes (`run` kartais ilgiau nei 10 min.) ir tuo metu nieko nerodo, todėl jų nenutraukite. Nutrūkusią `run` tiesiog pakartokite. Jei nutrūko `ingest`, prieš kartodami įvykdykite [išvalymo komandą](#išvalymas), nes jau įkeltų žurnalų „Loki“ antrą kartą nepriima.

```sh
docker compose --profile eval run --rm --no-deps evaluator fetch otrf
docker compose --profile eval run --rm evaluator ingest otrf --scenario-dir /datasets/otrf --dataset otrf-windows
docker compose --profile eval run --rm evaluator run --dataset otrf-windows --run-id rules
docker compose --profile eval run --rm evaluator score --dataset otrf-windows --run-id rules
docker compose --profile eval run --rm evaluator report --dataset otrf-windows --run-id rules
```

## AIT-LDS rinkinys

Atsiunčiama vieno scenarijaus žurnalų dalis (apie 45 MB). „Zenodo“ saugykla kartais atsako lėtai, todėl atsisiuntimas gali trukti ir ilgiau nei valandą. Nutrūkusią komandą `fetch` galima pakartoti, nes jau atsiųsti failai praleidžiami. Komanda `run` su parinktimi `--ml` trunka nuo 5 iki 30 min. ir tuo metu nieko nerodo, todėl jos nenutraukite.

```sh
docker compose --profile eval run --rm --no-deps evaluator fetch ait --scenario russellmitchell
docker compose --profile eval run --rm evaluator ingest ait --scenario-dir /datasets/ait/russellmitchell --dataset ait-russellmitchell
docker compose --profile eval run --rm evaluator run --dataset ait-russellmitchell --run-id ml --ml
docker compose --profile eval run --rm evaluator score --dataset ait-russellmitchell --run-id ml
docker compose --profile eval run --rm evaluator report --dataset ait-russellmitchell --run-id ml
```

Be parinkties `--ml` ML sluoksnis nevertinamas, todėl jo eilutėje rodomi nuliai. Vieną kartą mokomas modelis paleidžiamas šia komanda:

```sh
docker compose --profile eval run --rm -e ML_TRAINING_MODE=frozen -e ML_MAX_TRAINING_SAMPLES=2000 evaluator run --dataset ait-russellmitchell --run-id ml-frozen --ml
```

Po jos taip pat vykdykite `score` ir `report` su `--run-id ml-frozen`. Darbe šis modelis mokytas su 2 000 ir su 500 pavyzdžių. Antruoju atveju komandoje `run` nurodykite `ML_MAX_TRAINING_SAMPLES=500`, o visose trijose komandose – `--run-id ml-frozen-500`.

## Rezultatai

Rezultatai įrašomi į katalogą `eval-results/<rinkinys>/runs/<run-id>/`. Komanda `score` ekrane parodo kiekvieno sluoksnio tikslumą, atkūrimą, F1 ir FPR pagal detektoriaus ciklus (kas 60 s). Darbe pateikti 5 min. langų rodikliai yra faile `metrics.json`, lauke `layers_windowed`, todėl ekrane matomi skaičiai nuo jų skiriasi. Jei Windows paklaus, su kuria programa atverti šį failą, pasirinkite „Notepad“ (liet. „Užrašinė“).

| Rinkinys (`run-id`) | Sluoksnis | Pažymėti atakų langai | Pažymėti langai be atakų |
| --- | --- | --- | --- |
| OTRF (`rules`) | Taisyklės | 90 iš 225 | 0 iš 499 |
| AIT-LDS (`ml`) | Statistinis | 2 iš 4 | 44 iš 1 148 |
| AIT-LDS (`ml`) | Nuolat atnaujinamas ML modelis | 4 iš 4 | 341 iš 1 148 |
| AIT-LDS (`ml-frozen`) | Vieną kartą mokomas ML modelis, 2 000 pavyzdžių | 2 iš 4 | 263 iš 1 148 |
| AIT-LDS (`ml-frozen-500`) | Vieną kartą mokomas ML modelis, 500 pavyzdžių | 2 iš 4 | 586 iš 1 148 |

Lauke `layers_windowed` atakų langai yra `tp` (pažymėti) ir `fn` (nepažymėti), o langai be atakų – `fp` (pažymėti) ir `tn` (nepažymėti). OTRF rinkinio langai be atakų yra tušti, todėl pagal juos klaidingų įspėjimų dažnio vertinti negalima.

Komanda `report` sukuria LaTeX lenteles (`report/tables.tex`) ir laiko juostos grafiką (`report/timeline.pdf`).

## Išvalymas

Ši komanda ištrina vertinimo konteinerius, duomenis ir įrankio atvaizdą. Nevykdykite jos, jei tame pačiame kompiuteryje įdiegta ir visa sistema, nes būtų ištrinti ir jos duomenys. Tokiu atveju pakanka `docker compose stop loki-eval`, o jei nutrūko `ingest`, ją ir tolesnes komandas vykdykite su kitu rinkinio pavadinimu, pvz., `--dataset otrf-windows-2`.

```sh
docker compose --profile eval down -v --rmi local
```

Katalogus `datasets` ir `eval-results` ištrinkite patys. Į „Git“ jie neįtraukiami.

## Testai be Docker

Linux kompiuteryje testus galima vykdyti ir be „Docker“. Reikia programos [uv](https://docs.astral.sh/uv/), kuri „Python“ 3.15 prireikus atsisiunčia pati. Naršyklės kodo logikos testams reikia ir „Node.js“. Jei jo nėra, šie testai praleidžiami.

```bash
(cd anomaly-detector && uv venv --python 3.15 && uv pip install -r requirements-eval.txt)
(cd dashboard && uv venv --python 3.15 && uv pip install -r requirements.txt pytest)
(cd anomaly-detector && .venv/bin/python -m pytest tests/ -q)
(cd dashboard && .venv/bin/python -m pytest tests/ -q)
```

Kodo stilius tikrinamas komanda `uvx ruff check anomaly-detector dashboard gynimas lab tools`.
