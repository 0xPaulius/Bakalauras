# Centralizuota žurnalų analizės ir anomalijų aptikimo sistema mažoms įmonėms

Sistema į vieną kompiuterį (kolektorių) surenka kompiuterių, serverių ir tinklo įrenginių žurnalus, ieško juose atakų požymių ir rodo įspėjimus valdymo skydelyje.

> Bakalauro darbo recenzentams skirta šaka [`recenzentui`](https://github.com/0xPaulius/bakalauras/tree/recenzentui). Joje yra darbe aprašyta programos versija ir demonstracija su imituojamais įrenginiais, kuriai pakanka vieno kompiuterio.

## Galimybės

- **Žurnalų rinkimas.** Tinklo įrenginiai ir serveriai siunčia syslog pranešimus (UDP, TCP arba TLS), o Windows kompiuteriai – įvykius šifruotu ryšiu su kliento sertifikatu. Žurnalai saugomi 30 dienų.
- **Atakų aptikimas.** Taisyklės atpažįsta slaptažodžių spėjimą, naujas paskyras ir administratoriaus teisių suteikimą, įtartinas komandas, failų atsisiuntimą sistemos programomis, automatinės paleisties pakeitimus ir išvalytą saugumo žurnalą. Taip pat įspėjama, kai žurnalų arba klaidų neįprastai daug.
- **Valdymo skydelis lietuvių ir anglų kalbomis.** Jame rodomi įspėjimai su paaiškinimais ir patarimais, žurnalų srautas, įrenginių žemėlapis ir MITRE ATT&CK technikų aprėptis.
- **Pranešimai.** Sistema gali pranešti apie naujus įspėjimus pasirinktame pokalbių kanale.

## Pradžia

1. [Parenkite kolektorių](docs/diegimas.md#pasirengimas). Tinka Linux kompiuteris arba virtualioji mašina su „Docker“ ir 4 GB atminties.
2. [Įdiekite sistemą](docs/diegimas.md#gamybinis-režimas). Diegimo scenarijus sukuria slaptažodžius, sertifikatus ir kompiuterių diegimo paketus.
3. Prijunkite [kompiuterius](docs/diegimas.md#kompiuterių-prijungimas), [tinklo įrenginius ir serverius](docs/diegimas.md#tinklo-įrenginiai-ir-serveriai).

Paskyros, atsarginė kopija, atnaujinimas ir sertifikatai aprašyti [diegimo vadovo](docs/diegimas.md) skyriuje [„Priežiūra“](docs/diegimas.md#priežiūra).

## Sandara

Visos paslaugos veikia „Docker“ konteineriuose.

| Paslauga | Paskirtis |
| --- | --- |
| `syslog-ng` | Priima syslog pranešimus ir įrašo juos į failus |
| `alloy` | Perduoda failų įrašus į „Loki“ |
| `alloy-gateway` | Priima Windows kompiuterių įvykius ir perduoda juos į „Loki“ |
| `loki` | Saugo žurnalus |
| `anomaly-detector` | Periodiškai tikrina žurnalus ir įrašo įspėjimus |
| `dashboard` | Rodo valdymo skydelį (8080 prievadas) ir siunčia pranešimus |
| `grafana` | Skirta žurnalų paieškai ir grafikams (3000 prievadas) |

## Kodo išdėstymas

| Vieta | Paskirtis |
| --- | --- |
| `anomaly-detector/` | Detektorius: aptikimo sluoksniai (`detector.py`), taisyklės (`windows_rules.py`, `linux_rules.py`), susiejimas su ATT&CK (`attack_catalog.py`) |
| `anomaly-detector/evaluation/` | Vertinimo su duomenų rinkiniais įrankis |
| `dashboard/app/` | Valdymo skydelis: API (`routers/`), paslaugos (`services/`), naudotojo sąsaja (`static/`) |
| `config/`, `docker-compose.yml` | Paslaugos ir jų konfigūracija. Gamybinio režimo nustatymai yra faile `docker-compose.prod.yml` |
| `setup-collector.sh`, `tools/`, `onboarding/` | Diegimas, sertifikatai, kompiuterių prijungimas |
| `lab/` | Laboratorijos bandymai |

Kodą patogu pradėti skaityti nuo failo [detector.py](anomaly-detector/detector.py) metodo `Engine.run_cycle`, kuris įvykdo vieną aptikimo ciklą.

## Testai

Reikia Linux kompiuterio, [„uv“](https://docs.astral.sh/uv/) ir „Node.js“. Be „Node.js“ dalis skydelio testų praleidžiama. Kiekviena komanda parengia „Python 3.15“ aplinką ir paleidžia testus.

```bash
(cd anomaly-detector && uv venv --python 3.15 && uv pip install -r requirements-eval.txt && .venv/bin/python -m pytest tests/ -q)
(cd dashboard && uv venv --python 3.15 && uv pip install -r requirements.txt pytest && .venv/bin/python -m pytest tests/ -q)
```

## Bakalauro darbas

Sistema sukurta Pauliaus Turausko bakalauro baigiamajam darbui (Vilniaus universiteto Kauno fakultetas, 2026 m.). Darbo matavimus galima pakartoti:

- [vertinimo vadovas](docs/vertinimas.md) skirtas matavimams su viešais duomenų rinkiniais;
- [laboratorijos vadovas](lab/README.md) skirtas bandymams virtualiosiose mašinose.

Skydelio bibliotekų ir šriftų licencijos pateiktos faile [LICENSES.txt](dashboard/app/static/LICENSES.txt).
