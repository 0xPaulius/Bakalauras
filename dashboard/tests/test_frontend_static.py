"""Statinės sąsajos patikros: HTML be įterptųjų scenarijų, modulių importai, vertimai ir tekstai."""
from __future__ import annotations

import ast
import re
from html.parser import HTMLParser
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "app" / "static"
HTML_FILES = [STATIC / "index.html", STATIC / "login.html"]
VENDORED = {"tailwind.min.js", "chart.min.js"}

INLINE_HANDLER = re.compile(r"\son[a-z]+\s*=", re.IGNORECASE)
SCRIPT_TAG = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.IGNORECASE | re.DOTALL)
FONT_START = {("ttf", "truetype"): b"\0\1\0\0", ("woff2", "woff2"): b"wOF2"}   # pirmieji failo baitai
IMPORT_FROM = re.compile(r"""^\s*import\s[^'"]*['"](\.{1,2}/[^'"]+)['"]""", re.MULTILINE)


def _own_modules() -> list[Path]:
    return [p for p in (STATIC / "js").rglob("*.js") if p.name not in VENDORED]


def test_html_has_no_inline_handlers():
    for page in HTML_FILES:
        assert not INLINE_HANDLER.search(page.read_text(encoding="utf-8")), page.name


def test_html_has_no_inline_scripts():
    for page in HTML_FILES:
        for attrs, body in SCRIPT_TAG.findall(page.read_text(encoding="utf-8")):
            assert "src=" in attrs and not body.strip(), f"{page.name}: inline <script>"


def test_module_imports_and_fonts_resolve():
    for module in _own_modules():
        for target in IMPORT_FROM.findall(module.read_text(encoding="utf-8")):
            assert (module.parent / target).resolve().is_file(), f"{module.name} -> {target}"
    # Šriftų failai yra, jų licencijos nurodytos, o turinys atitinka plėtinį ir format(...).
    font_css = (STATIC / "fonts" / "fonts.css").read_text(encoding="utf-8")
    licences = (STATIC / "LICENSES.txt").read_text(encoding="utf-8")
    fonts = re.findall(r"url\(/static/(fonts/\w+\.(\w+))\) format\('(\w+)'\)", font_css)
    present = {f"fonts/{p.name}" for p in (STATIC / "fonts").iterdir() if p.suffix in {".ttf", ".woff2"}}
    assert {name for name, *_ in fonts} == present
    for name, extension, declared in fonts:
        assert name in licences and FONT_START[(extension, declared)] == (STATIC / name).read_bytes()[:4], name


I18N_JS = STATIC / "js" / "i18n.js"
DATA_I18N = re.compile(r'data-i18n(?:-title|-placeholder)?="([^"]+)"')
T_CALL = re.compile(r"""\bt\(\s*["']([A-Za-z0-9_]+)["']""")
VOID_TAGS = {"meta", "link", "input", "br", "img", "hr", "source", "wbr"}


def _dictionaries() -> tuple[str, str]:
    """LT ir EN žodynų tekstas iš i18n.js."""
    lt, en = I18N_JS.read_text(encoding="utf-8").split("\n  en: {", 1)
    return lt, en


def _has_key(dictionary: str, key: str) -> bool:
    return re.search(rf"^\s+{re.escape(key)}:", dictionary, re.MULTILINE) is not None


def test_static_labels_exist_in_both_languages():
    lt, en = _dictionaries()
    for page in HTML_FILES:
        for key in set(DATA_I18N.findall(page.read_text(encoding="utf-8"))):
            assert _has_key(lt, key) and _has_key(en, key), f"{page.name}: {key}"


def test_script_texts_exist_in_both_languages():
    # Jei rakto vienos kalbos žodyne nėra, t() parodo kitos kalbos tekstą arba patį raktą.
    # Raktai su „_“ gale — priešdėliai (t("nav_" + puslapis)).
    lt, en = _dictionaries()
    for module in _own_modules():
        for key in set(T_CALL.findall(module.read_text(encoding="utf-8"))):
            if not key.endswith("_"):
                assert _has_key(lt, key) and _has_key(en, key), f"{module.name}: {key}"


class _ElementTexts(HTMLParser):
    """Elementų tiesioginis tekstas su jų atributais: [(žyma, atributai, tekstas)]."""

    def __init__(self) -> None:
        super().__init__()
        self._open: list[tuple[str, dict[str, str | None]]] = []
        self.texts: list[tuple[str, dict[str, str | None], str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in VOID_TAGS:
            self._open.append((tag, dict(attrs)))

    def handle_endtag(self, tag: str) -> None:
        while self._open and self._open.pop()[0] != tag:
            pass

    def handle_data(self, data: str) -> None:
        if data.strip() and self._open:
            tag, attrs = self._open[-1]
            self.texts.append((tag, attrs, data.strip()))


def test_login_page_is_translated():
    # Kiekvienas matomas tekstas (ir <title>) turi data-i18n raktą, o login.js tekstus ima iš bendro žodyno.
    page = (STATIC / "login.html").read_text(encoding="utf-8")
    parser = _ElementTexts()
    parser.feed(page)
    untranslated = [text for tag, attrs, text in parser.texts
                    if tag not in ("script", "style") and "data-i18n" not in attrs
                    and "material-symbols-outlined" not in (attrs.get("class") or "")]
    assert not untranslated, untranslated
    assert any(tag == "title" and "data-i18n" in attrs for tag, attrs, _ in parser.texts)
    assert 'id="lang-btn"' in page
    login_js = (STATIC / "js" / "login.js").read_text(encoding="utf-8")
    assert re.search(r"""^import \{[^}]*\bapplyLabels\b[^}]*\} from "\./i18n\.js";""", login_js, re.MULTILINE)
    code = _without_comments(STATIC / "js" / "login.js")
    assert "addEventListener" in code
    assert not re.search(r"[ąčęėįšųūžĄČĘĖĮŠŲŪŽ]", code), "login.js: lietuviškas tekstas ne žodyne"
    assert not re.search(r"""textContent\s*=\s*["'`]""", code), "login.js: tekstas ne per t()"


APP = STATIC.parent
# Serverio tekstai, kuriuos UI rodo per serverText()/serviceLabel(): sistemos būklės užuomina ir
# administravimo API klaidos. auth.py nėra (prisijungimo puslapis turi savus tekstus pagal būseną),
# 401 detail nerodomas niekur (klientas grąžina į prisijungimą).
HEALTH_SOURCE = APP / "services" / "health_checker.py"
ERROR_SOURCES = [APP / "dependencies.py", APP / "routers" / "notifications.py", APP / "routers" / "devices.py"]


def _call_name(call: ast.Call) -> str:
    return getattr(call.func, "id", None) or getattr(call.func, "attr", "")


def _server_ui_texts() -> tuple[set[str], set[str], set[str]]:
    """(pastovūs tekstai, f-eilučių pradžios iki pirmo {}, tikrinamų paslaugų vardai)."""
    plain: set[str] = set()
    prefixes: set[str] = set()
    names: set[str] = set()

    def collect(node: ast.AST | None) -> None:
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value:
            plain.add(node.value)
        elif isinstance(node, ast.JoinedStr) and isinstance(node.values[0], ast.Constant):
            prefixes.add(node.values[0].value)
        elif isinstance(node, ast.IfExp):
            collect(node.body)
            collect(node.orelse)

    for path in [HEALTH_SOURCE, *ERROR_SOURCES]:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call):
                kw = {k.arg: k.value for k in node.keywords}
                if _call_name(node) == "HTTPException" and getattr(kw.get("status_code"), "value", 0) != 401:
                    collect(kw.get("detail"))
                elif _call_name(node) == "ValueError" and node.args:
                    collect(node.args[0])
                elif _call_name(node) == "ServiceHealth":
                    collect(kw.get("message"))
                    names.add(kw["name"].value)
            elif path != HEALTH_SOURCE:
                continue
            elif isinstance(node, ast.Return) and isinstance(node.value, ast.Tuple) and len(node.value.elts) == 2:
                collect(node.value.elts[1])   # patikros grąžina (būsena, tekstas)
            elif isinstance(node, ast.Assign) and any(getattr(t, "id", "").endswith("_msg") for t in node.targets):
                collect(node.value)           # syslog_msg = "..."
    return plain, prefixes, names


def _en_block(name: str) -> str:
    """EN žodyno plokščias poskyris `name: { ... }` (be įdėtų objektų)."""
    _, en = _dictionaries()
    match = re.search(rf"^\s+{re.escape(name)}: \{{(.*?)^\s+\}},", en, re.MULTILINE | re.DOTALL)
    assert match, name
    return match.group(1)


def test_server_texts_shown_in_ui_have_english():
    # Serverio tekstai lietuviški: naujas tekstas be vertimo i18n.js liktų lietuviškas ir EN rodinyje.
    plain, prefixes, names = _server_ui_texts()
    assert len(plain) >= 10 and len(prefixes) >= 3 and len(names) >= 5, (plain, prefixes, names)
    texts, labels = _en_block("server_texts"), _en_block("service_labels")
    patterns = I18N_JS.read_text(encoding="utf-8").split("const SERVER_PATTERNS", 1)[1].split("];", 1)[0]
    missing = ([text for text in sorted(plain) if f'"{text}":' not in texts]
               + [prefix for prefix in sorted(prefixes) if f"/^{prefix}" not in patterns.replace("\\", "")]
               + [name for name in sorted(names) if not re.search(rf'^\s+"?{re.escape(name)}"?:', labels, re.MULTILINE)])
    assert not missing, missing


def test_lithuanian_labels_and_unmodified_log_entries():
    lt, _ = _dictionaries()
    for path in (STATIC / "index.html", STATIC / "js" / "i18n.js"):
        assert not re.search(r"(?i)žal\w*\s+(log|įraš)", path.read_text(encoding="utf-8")), path.name
    assert '"Hostname"' not in lt
    assert 'rawPre.textContent = lines.join(' in (STATIC / "js/alert-dialog.js").read_text()


# Vaizdo ir teksto šablonai, kurių sąsajoje neturi būti. Komentarai netikrinami.
UI_SOURCES = [*HTML_FILES, STATIC / "css" / "theme.css", *_own_modules()]
UI_TEXT_SOURCES = [I18N_JS, APP / "services" / "alert_reader.py"]
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-ZĄČĘĖĮŠŲŪŽ])")
# Santrumpos su tašku sakinio nebaigia (pvz., „e.g. Run“).
ABBREVIATION = re.compile(r"(?i)\b(pvz|pan|kt|val|min|vid|maks|paskut|e\.g|i\.e)\.")


def _without_comments(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".html":
        return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    return re.sub(r"(?<![:\"'])//.*$", "", text, flags=re.MULTILINE)


def test_ui_has_no_template_decoration():
    for path in UI_SOURCES:
        code = _without_comments(path)
        assert "·" not in code and " • " not in code, f"{path.name}: taškas tarp žodžių"
        assert not re.search(r"border-left|borderLeft|\bborder-l-", code), f"{path.name}: kairė kraštinė"
        assert not re.search(r"arrow_(forward|back|outward|right_alt)|→|⟶", code), f"{path.name}: rodyklė"
        assert not re.search(r"(?i)instrument serif|auto_awesome|sparkles?|✨|dither|fade-in|scroll-reveal",
                             code), f"{path.name}: dekoratyvinis elementas"
        assert not re.search(r"animate-(pulse|ping|bounce)|@keyframes\s+(pulse|ping|glow)|blur\(|backdrop-filter",
                             code), f"{path.name}: pulsavimas ar švytėjimas"
        assert not re.search(r"(?i)\b(real|really|quiet|quietly)\b|realiai|tikras kompiuteris", code), \
            f"{path.name}: „real/quiet“"


def test_ui_copy_has_no_two_word_sentences():
    for path in UI_TEXT_SOURCES:
        literals = (_python_literals(path) if path.suffix == ".py"
                    else re.findall(r'"((?:[^"\\\n]|\\.)*)"', _without_comments(path)))
        for literal in literals:
            sentences = [s.strip() for s in SENTENCE_END.split(ABBREVIATION.sub(r"\1", literal)) if s.strip()]
            if len(sentences) < 2:
                continue   # vienas užrašas (pvz., „Įvykių nėra“) — ne sakinių seka
            short = [s for s in sentences if s[-1] in ".!?" and len(s.split()) <= 2]
            assert not short, f"{path.name}: {short} in {literal[:80]!r}"


def _python_literals(path: Path) -> list[str]:
    """Programos tekstų eilutės be dokumentacijos eilučių (naudotojui jos nerodomos)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    owners = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    docstrings = {id(node.body[0].value) for node in ast.walk(tree)
                  if isinstance(node, owners) and node.body and isinstance(node.body[0], ast.Expr)
                  and isinstance(node.body[0].value, ast.Constant)}
    return [node.value for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings]


def test_lithuanian_texts_say_naudotojas():
    # Baigiamajame darbe ir sąsajoje vartojamas terminas „naudotojas“, ne „vartotojas“.
    for path in (*HTML_FILES, I18N_JS):
        assert "artotoj" not in _without_comments(path), path.name
    for path in (APP / "services" / "alert_reader.py", APP / "services" / "user_store.py",
                 APP / "routers" / "auth.py", APP / "manage_users.py"):
        assert not [text for text in _python_literals(path) if "artotoj" in text], path.name


def test_lithuanian_technique_names_match_the_thesis():
    # Tie patys pavadinimai kaip baigiamojo darbo TK2 lentelėje (devynios laboratorijoje tirtos technikos).
    lt, _ = _dictionaries()
    names = {
        "T1136.001": "Vietinės paskyros sukūrimas",
        "T1087.001": "Vietinių paskyrų tyrinėjimas",
        "T1033": "Sistemos savininko ar naudotojo tyrinėjimas",
        "T1110.001": "Slaptažodžių spėjimas",
        "T1059.001": "PowerShell",
        "T1070.001": "Windows įvykių žurnalų išvalymas",
        "T1547.001": "Paleisties registro raktai ir aplankas",
        "T1105": "Įrankių parsiuntimas",
        "T1098": "Paskyros keitimas",
    }
    for technique, name in names.items():
        assert f'"{technique}": "{name}",' in lt, technique


def test_detector_detail_keys_have_translations():
    detector = APP.parents[1] / "anomaly-detector"
    fields = set()
    for module in ("detector.py", "windows_rules.py", "linux_rules.py"):
        tree = ast.parse((detector / module).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.keyword) and node.arg == "details":
                for item in ast.walk(node.value):
                    if isinstance(item, ast.Dict):
                        fields.update(k.value for k in item.keys if isinstance(k, ast.Constant))
    assert {"attempts", "users", "features", "error_rate", "acct"} <= fields
    for dictionary in _dictionaries():
        labels = dictionary.split("    detail_labels: {", 1)[1].split("    },", 1)[0]
        assert not {key for key in fields if not _has_key(labels, key)}


def test_system_does_not_generate_logs():
    # Sistema skirta naudoti: rodomi tik gauti žurnalai. Demonstracija su imituojamais įrenginiais yra šakoje „recenzentui“.
    root = APP.parents[1]
    settings = [root / name for name in ("docker-compose.yml", "docker-compose.prod.yml", ".env.example", "setup-collector.sh")]
    for path in [*UI_SOURCES, *APP.rglob("*.py"), *settings]:
        text = path.read_text(encoding="utf-8").replace("Bakalauras-demo", "")   # viešai žinomas bandymų slaptažodis
        assert not re.search(r"(?i)demo|synthetic|sintetin|imituo", text), path.name
