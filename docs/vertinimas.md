# Vertinimo vadovas

Šis vadovas skirtas tam, kas nori pakartoti darbo matavimus. Programai peržiūrėti jo nereikia.

## Darbo teiginių patikra

| Teiginys darbe | Kaip patikrinti |
| --- | --- |
| Visi 546 automatiniai testai sėkmingi (N8) | Kataloge `gynimas` įvykdykite `docker compose run --rm testai`. |
| 21 įspėjimų tipas susietas su ATT&CK technikomis (9 lentelė) | Žr. [attack_catalog.py](../anomaly-detector/attack_catalog.py). |
| Taisyklių slenksčiai (8 lentelė) | Žr. [common.py](../anomaly-detector/common.py), [detector.py](../anomaly-detector/detector.py), [windows_rules.py](../anomaly-detector/windows_rules.py) ir [linux_rules.py](../anomaly-detector/linux_rules.py). |
| Rezultatai su OTRF ir AIT-LDS rinkiniais (4.3 poskyris) | Atlikite toliau aprašytus veiksmus. |
| Klaidingi įspėjimai, technikų aptikimas ir ištekliai (16–18 lentelės) | Pakartokite [laboratorijos bandymus](../lab/README.md), nes archyve jų žurnalų nėra. |

## Pasirengimas

Reikia [„Docker“](../gynimas/README.md#docker-diegimas), interneto ryšio ir 3,5 GB laisvos atminties.

1. **[Sustabdykite demonstraciją](../gynimas/README.md#sustabdymas-ir-pašalinimas)** ir uždarykite kitas programas. Jei šiame kompiuteryje vertinote laboratorijos bandymus, įvykdykite `docker rm -f loki-eval` (jų duomenys išliks).
2. **Atverkite terminalą pagrindiniame projekto kataloge**, o ne kataloge `gynimas`.
3. **Sukurkite katalogus duomenims ir rezultatams.**

   ```sh
   mkdir datasets
   mkdir eval-results
   ```

4. **Linux kompiuteryje įvykdykite `id -u`.** Jei rodomas skaičius nėra 1000, į failą `.env` įrašykite eilutes `EVAL_UID=<skaičius>` ir `EVAL_GID=<skaičius>`.

Nutrūkusią komandą pakartokite. Jei nutrūko `ingest`, prieš tai [išvalykite duomenis](#išvalymas). Jei `ingest` baigėsi be jokio pranešimo, pritrūko atminties.

## OTRF rinkinys

Visa seka trunka 10–25 min. Antroji ir trečioji komandos ilgai nieko nerodo, todėl jų nenutraukite.

1. Atsisiųskite rinkinį.

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm --no-deps evaluator fetch otrf
   ```

2. Įkelkite jį į vertinimui skirtą „Loki“.

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm evaluator ingest otrf --scenario-dir /datasets/otrf --dataset otrf-windows
   ```

3. Paleiskite detektorių.

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm evaluator run --dataset otrf-windows --run-id rules
   ```

4. Apskaičiuokite rodiklius.

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm evaluator score --dataset otrf-windows --run-id rules
   ```

## AIT-LDS rinkinys

Pirmoji komanda gali trukti ilgiau nei valandą. Trečioji ir penktoji trunka iki 30 min. ir tuo metu nieko nerodo, todėl jų nenutraukite.

1. Atsisiųskite rinkinį.

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm --no-deps evaluator fetch ait --scenario russellmitchell
   ```

2. Įkelkite jį į vertinimui skirtą „Loki“.

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm evaluator ingest ait --scenario-dir /datasets/ait/russellmitchell --dataset ait-russellmitchell
   ```

3. Paleiskite detektorių su nuolat atnaujinamu ML modeliu.

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm evaluator run --dataset ait-russellmitchell --run-id ml --ml
   ```

4. Apskaičiuokite rodiklius.

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm evaluator score --dataset ait-russellmitchell --run-id ml
   ```

5. Paleiskite detektorių su vieną kartą mokomu ML modeliu.

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm -e ML_TRAINING_MODE=frozen -e ML_MAX_TRAINING_SAMPLES=2000 evaluator run --dataset ait-russellmitchell --run-id ml-frozen --ml
   ```

6. Apskaičiuokite rodiklius.

   ```sh
   docker compose -p vertinimas -f docker-compose.yml --profile eval run --rm evaluator score --dataset ait-russellmitchell --run-id ml-frozen
   ```

7. Pakartokite 5 ir 6 žingsnius su `ML_MAX_TRAINING_SAMPLES=500` ir `--run-id ml-frozen-500`.

## Rezultatai

Su darbu lyginkite failo `eval-results/<rinkinys>/runs/<run-id>/metrics.json` lauką `layers_windowed`. Ekrane rodomi ciklų, o ne 5 min. langų rodikliai, todėl su darbu jie nesutampa.

| `run-id` ir sluoksnis | Pažymėti atakų langai (`tp`) | Pažymėti langai be atakų (`fp`) |
| --- | --- | --- |
| `rules`, taisyklių | 90 iš 225 | 0 iš 499 |
| `ml`, statistinis | 2 iš 4 | 44 iš 1 148 |
| `ml`, ML | 4 iš 4 | 341 iš 1 148 |
| `ml-frozen`, ML | 2 iš 4 | 263 iš 1 148 |
| `ml-frozen-500`, ML | 2 iš 4 | 586 iš 1 148 |

OTRF rinkinio langai be atakų yra tušti, todėl reikšmė „0 iš 499“ klaidingų įspėjimų dažnio neparodo.

Komandoje vietoj `score` įrašę `report`, gausite LaTeX lenteles ir laiko juostos grafiką.

## Išvalymas

Ši komanda ištrina į „Loki“ įkeltus rinkinius ir vertinimo įrankį. Katalogus `datasets` ir `eval-results` ištrinkite patys, kai baigsite visus matavimus.

```sh
docker compose -p vertinimas -f docker-compose.yml --profile eval down -v --rmi local
```

## Testai be Docker

Linux kompiuteryje įdiekite [„uv“](https://docs.astral.sh/uv/) ir „Node.js“, tada pagrindiniame projekto kataloge įvykdykite:

```bash
(cd anomaly-detector && uv venv --python 3.15 && uv pip install -r requirements-eval.txt && .venv/bin/python -m pytest tests/ -q)
(cd dashboard && uv venv --python 3.15 && uv pip install -r requirements.txt pytest && .venv/bin/python -m pytest tests/ -q)
```

Turi būti rodoma `328 passed` ir `218 passed`.
