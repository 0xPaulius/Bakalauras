# /// script
# requires-python = ">=3.12"
# dependencies = ["markdown-it-py[linkify]==4.4.0", "mdit-py-plugins==0.8.0"]
# ///
"""Parengia recenzentams skirtą ZIP archyvą su visu programos kodu.

Į archyvą patenka darbinės kopijos failai, kuriuos mato „Git“ (versijuojami ir nauji). Vietinius
nustatymus, sertifikatus, duomenų rinkinius ir rezultatus atmeta .gitignore. Prie kiekvieno vadovo (.md)
pridedama jo HTML kopija, nes ji dukart spustelėjus atsiveria naršyklėje. Dar pridedamas .env, kad
„docker compose“ ir pagrindiniame archyvo kataloge paleistų demonstraciją, o ne visą sistemą.

    uv run tools/package_defense.py [archyvas.zip]
"""
import re
import sys
from pathlib import Path
from subprocess import check_output
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from markdown_it import MarkdownIt
from mdit_py_plugins.anchors import anchors_plugin

ROOT = Path(__file__).resolve().parents[1]
NAME = "programos_kodas_Paulius_Turauskas"
NOTES = ("CLAUDE.md", "docs/superpowers/", "tools/package_defense.py")  # autoriaus darbo užrašai ir šis įrankis
# Papildoma apsauga: .env ir jo kopijos (.env.bak, .env.local), raktai, sertifikatai ir tomų kopijos.
SECRETS = re.compile(r"(^|/)\.env(?!\.example$)|\.(env|key|pem|crt|tgz)$")

DEMO_ENV = """# Su šiuo nustatymu „docker compose“ ir šiame kataloge paleidžia demonstraciją (gynimas/compose.yaml).
# Slaptažodžių čia nėra. Visai sistemai failą pakeiskite .env.example kopija (žr. docs/diegimas.md).
COMPOSE_FILE=gynimas/compose.yaml
"""

PAGE = """<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
body {{ max-width: 56rem; margin: 2rem auto; padding: 0 1rem; color: #1f2328; background: #fff;
  font: 16px/1.55 "Segoe UI", system-ui, sans-serif; overflow-wrap: break-word; }}
h1, h2, h3 {{ line-height: 1.25; margin: 2rem 0 .75rem; }}
h2 {{ padding-bottom: .3rem; border-bottom: 1px solid #d1d9e0; }}
a {{ color: #0550ae; }}
code, pre {{ font-family: Consolas, Menlo, "DejaVu Sans Mono", monospace; font-size: .9em; }}
code {{ background: #eff1f3; padding: .1em .3em; }}
pre {{ background: #f6f8fa; border: 1px solid #d1d9e0; padding: .75rem 1rem; white-space: pre-wrap; line-height: 1.35; }}
pre code {{ background: none; padding: 0; font-size: 1em; }}
table {{ display: block; overflow-x: auto; border-collapse: collapse; margin: 1rem 0; }}
th, td {{ border: 1px solid #d1d9e0; padding: .4rem .7rem; text-align: left; vertical-align: top; }}
th {{ background: #f6f8fa; }}
td code {{ white-space: nowrap; }}
li {{ margin: .3rem 0; }}
img {{ box-sizing: border-box; max-width: 100%; border: 1px solid #d1d9e0; }}
</style>
</head>
<body>
{body}</body>
</html>
"""


def git_files(*options: str) -> set[str]:
    output = check_output(["git", "ls-files", "-z", *options], cwd=ROOT).decode()
    return {name for name in output.split("\0") if name}


def anchor(heading: str) -> str:
    """Antraštės inkaras, sudaromas taip pat kaip „GitHub“, kad veiktų .md failų nuorodos."""
    return re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")


def to_html(name: str) -> str:
    """Vadovo HTML kopija; nuorodos į kitus vadovus nukreipiamos į jų HTML kopijas."""
    parser = MarkdownIt("gfm-like").use(anchors_plugin, max_level=4, slug_func=anchor)
    parser.linkify.set({"fuzzy_link": False, "fuzzy_email": False})  # „detector.py“ nėra svetainė
    text = (ROOT / name).read_text(encoding="utf-8")
    body = re.sub(r'(<a href="(?!\w+:)[^"#]*)\.md(?=["#])', r"\1.html", parser.render(text))
    body = body.replace('<a href="http', '<a target="_blank" href="http')  # kad vadovas liktų atvertas
    title = text.partition("\n")[0].lstrip("# ")
    return PAGE.format(lang="en" if name.endswith(".en.md") else "lt", title=title, body=body)


def main() -> None:
    archive = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / f"{NAME}.zip"
    new = git_files("--others", "--exclude-standard")
    names = sorted(n for n in git_files() - git_files("--deleted") | new if not n.startswith(NOTES))
    for name in names:
        path = ROOT / name
        if SECRETS.search(name) or path.is_symlink() or not path.is_file():
            raise ValueError(f"Failo į archyvą dėti negalima: {name}")
    tmp = archive.with_suffix(".zip.tmp")
    with ZipFile(tmp, "w", compression=ZIP_DEFLATED) as output:
        for name in names:
            output.write(ROOT / name, f"{NAME}/{name}")
            if name.endswith(".md"):
                page = ZipInfo.from_file(ROOT / name, f"{NAME}/{name.removesuffix('.md')}.html")
                output.writestr(page, to_html(name), compress_type=ZIP_DEFLATED)
        output.writestr(f"{NAME}/.env", DEMO_ENV, compress_type=ZIP_DEFLATED)
    tmp.replace(archive)
    print(f"{archive}\nFailų: {len(names)} (be HTML kopijų). Dar neversijuojami:", *(sorted(new.intersection(names)) or ["nėra"]), sep="\n  ")


if __name__ == "__main__":
    main()
