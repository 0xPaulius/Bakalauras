"""Sąsajos logika, kurios statiniai testai nepatikrina. Paleidžiama per Node; be jo testai praleidžiami."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "app" / "static"
NODE = shutil.which("node")

SCRIPT = r"""
import assert from "node:assert/strict";
globalThis.localStorage = { getItem: () => null, setItem: () => {} };
const w = await import("./js/alert-window.js");
const { I18N, alertTitle, detailLabel, serverText, serviceLabel, t } = await import("./js/i18n.js");
const { state } = await import("./js/state.js");

const now = Date.parse("2026-11-03T10:30:00Z");
const at = min => new Date(now + min * 60000).toISOString();
const rule = (sev, min, extra = {}) => ({ detection_method: "rule", severity: sev, timestamp: at(min), ...extra });

// Valandos langas (su nedideliu laikrodžių skirtumu į priekį)
assert.equal(w.isRecent(rule("high", -59), now), true);
assert.equal(w.isRecent(rule("high", -61), now), false);
assert.equal(w.isRecent(rule("high", 0.5), now), true);
assert.equal(w.isRecent(rule("high", 5), now), false);
assert.equal(w.isRecent({ timestamp: "nonsense" }, now), false);
assert.equal(w.isRecent(null, now), false);

// Intervale (pradžia, pabaiga] ribinis įspėjimas turi būti įskaitytas tik kartą.
const points = [{time: at(-2)}, {time: at(0)}];
const events = [-4, -2, -1, 0, 1].map(m => rule("high", m));
assert.deepEqual(w.alertsPerInterval(points, 120, events), [1, 2]);

// Grėsmės: taisyklių įspėjimai nuo vidutinio lygio per valandą; statistiniai šuoliai ir „low“ — ne
const alerts = [rule("medium", -5), rule("critical", -10), rule("low", -1), rule("high", -90),
                { ...rule("critical", -2), detection_method: "statistical" }, rule("toString", -1)];
assert.deepEqual(w.recentThreats(alerts, now).map(a => a.severity), ["medium", "critical"]);
assert.deepEqual(w.recentThreats(undefined, now), []);
assert.equal(w.worstSeverity(alerts.slice(0, 3)), "critical");
assert.equal(w.worstSeverity([rule("medium", 0), rule("high", 0)]), "high");
assert.equal(w.worstSeverity([]), "");
assert.equal(w.worstSeverity([{ severity: "toString" }]), "");

// Įrenginio atitikimas — kaip device_monitor._matches
const vm = { hostname: "DESKTOP-2PBNCEJ", ip: "192.168.122.67" };
assert.equal(w.alertMatchesDevice({ source_host: "web-1, DESKTOP-2PBNCEJ" }, vm), true);
assert.equal(w.alertMatchesDevice({ source_host: "DESKTOP-2PBNCEJ2" }, vm), false);
assert.equal(w.alertMatchesDevice({ source_ip: "192.168.122.67" }, vm), true);
assert.equal(w.alertMatchesDevice({ source_host: "", source_ip: "" }, { hostname: "", ip: "" }), false);
const forVm = w.recentAlertsForDevice([rule("medium", -3, { source_host: "DESKTOP-2PBNCEJ" }),
                                       rule("high", -70, { source_host: "DESKTOP-2PBNCEJ" }),
                                       rule("high", -3, { source_host: "router-01" })], vm, now);
assert.equal(forVm.length, 1);

// LT: įspėjimų tekstai iš backend (žodyne jų nėra), EN — iš žodyno
state.lang = "lt";
assert.equal(alertTitle("win_suspicious_powershell", "Windows: įtartinas PowerShell scenarijus"),
             "Windows: įtartinas PowerShell scenarijus");
assert.equal(t("health_ok"), "Sistema veikia");
assert.equal(t("info_hostname_label"), "Įrenginio vardas");
assert.equal(detailLabel("attempts"), "Bandymai");
assert.equal(detailLabel("users"), "Naudotojai");
assert.deepEqual(Object.keys(I18N.lt.detail_labels).sort(), Object.keys(I18N.en.detail_labels).sort());
const { formatDetailValue } = await import("./js/format.js");
assert.equal(formatDetailValue({log_count: 7}), "Įrašų skaičius: 7");
assert.equal(formatDetailValue({z_score: 4.27}), "z balas: 4,27");
assert.equal(t("cards_scope")(20), "iš 20 naujausių");
assert.equal(t("cards_scope")(1), "iš 1 naujausio");
assert.equal(t("cards_scope")(21), "iš 21 naujausio");
assert.equal(t("cards_scope")(11), "iš 11 naujausių");
assert.equal(t("hr_ago")(3), "prieš 3 val.");
assert.equal(t("day_ago")(2), "prieš 2 d.");
// Serverio tekstai (sistemos būklė, API klaidos): lietuviškoje sąsajoje nekeičiami, angliškoje verčiami,
// o nežinomi rodomi nepakeisti
const loki = { name: "loki", label: "Žurnalų saugykla (Loki)" };
assert.equal(serverText("Veikia normaliai"), "Veikia normaliai");
assert.equal(serviceLabel(loki), "Žurnalų saugykla (Loki)");
state.lang = "en";
assert.equal(serverText("Veikia normaliai"), "Running normally");
assert.equal(t("info_hostname_label"), "Hostname");
// Taip rodoma ir tada, kai neveikia vienas komponentas, todėl ne „Down“
assert.equal(t("health_critical"), "System fault");
assert.equal(detailLabel("attempts"), "Attempts");
assert.equal(detailLabel("users"), "Users");
assert.equal(serverText("Neteisingas IPv4 adresas"), "Invalid IPv4 address");
assert.equal(serverText("Netikėtas atsakymas (503)"), "Unexpected response (503)");
assert.equal(serverText("Telemetrijos negaunama — paskutinė gauta prieš 40 min"), "No telemetry — last received 40 min ago");
assert.equal(serverText("Telemetrijos negaunama — paskutinė gauta prieš 3 val."), "No telemetry — last received 3 h ago");
assert.equal(serverText("Telemetrijos negaunama — paskutinė gauta prieš 2 d."), "No telemetry — last received 2 d ago");
assert.equal(serverText("Neatsako — paskutinis gyvybės ženklas prieš 7 min"), "Not responding — last heartbeat 7 min ago");
assert.equal(serverText("Nepavyko išsiųsti bandomojo pranešimo (HTTP 404)"), "Could not send the test notification (HTTP 404)");
for (const raw of ["HTTP 500", "", "constructor", "toString", "__proto__"]) assert.equal(serverText(raw), raw);
assert.equal(serviceLabel(loki), "Log storage (Loki)");
assert.equal(serviceLabel({ name: "constructor", label: "Nauja paslauga" }), "Nauja paslauga");
assert.equal(alertTitle("win_suspicious_powershell", "LT backend"), "Windows: Suspicious PowerShell Script");
assert.match(t("map_node_title")("PC", "Online", "16", 2), /Alerts in the last hour: 2/);
for (const lang of ["lt", "en"]) {
  for (const k of ["health_title", "health_ok", "health_warning", "health_critical", "health_unknown",
                   "threats_hint", "cards_scope", "map_node_title"]) {
    assert.ok(I18N[lang][k] !== undefined, `${lang}.${k}`);
  }
}
// Įrenginių tvarka nesikeičia nuo gyvo logų skaičiaus: šis PC, tada realūs, tada demonstraciniai (pagal vardą)
globalThis.document = { documentElement: { dataset: {} }, querySelectorAll: () => [], getElementById: () => null };
globalThis.window = globalThis;
const { visibleDevices } = await import("./js/shell.js");
const devs = [
  { name: "Web serveris", source: "registered", online: true, hostname: "web-server-01", logs_5m: 900 },
  { name: "Šis serveris", source: "self", online: true, hostname: "pc", logs_5m: 10 },
  { name: "MacBook", source: "registered", online: false, hostname: "mac", logs_5m: 0 },
  { name: "DESKTOP-2PBNCEJ", source: "discovered", online: true, hostname: "DESKTOP-2PBNCEJ", logs_5m: 40 },
  { name: "Maršrutizatorius", source: "registered", online: true, hostname: "router-01", logs_5m: 5 },
];
state.showOfflineDevices = false;
assert.deepEqual(visibleDevices(devs).map(d => d.name), ["Šis serveris", "DESKTOP-2PBNCEJ", "Maršrutizatorius", "Web serveris"]);
state.showOfflineDevices = true;
assert.equal(visibleDevices(devs).at(-1).name, "Web serveris");
assert.equal(visibleDevices(devs).length, 5);

// Paieška randa ir rodomą pavojaus lygio pavadinimą; grafikui imami visi įkelti įspėjimai, lentelei — naujausi
const { filteredAlerts } = await import("./js/shell.js");
state.windowAlerts = ["critical", "medium", "critical"].map(s => rule(s, -1, { alert_type: "ssh_bruteforce" }));
state.alerts = state.windowAlerts.slice(0, 2);
state.lang = "lt";
state.search = "kritinis";
assert.equal(filteredAlerts().length, 1);
assert.equal(filteredAlerts(state.windowAlerts).length, 2);
state.search = "";
state.lang = "en";

// Kompiuterio prijungimo instrukcija pagal įrenginio tipą: serveriui tinka Linux, maršrutizatoriui jos nėra
const { OS_META } = await import("./js/pages/device-meta.js");
assert.deepEqual(Object.entries(OS_META).map(([os, meta]) => [os, meta.tutorial]),
                 [["macos", "macos"], ["windows", "windows"], ["linux", "linux"],
                  ["router", undefined], ["server", "linux"], ["unknown", undefined]]);

const { renderMetrics } = await import("./js/pages/overview.js");
const fields = {};
document.getElementById = id => fields[id] ??= {};
state.current = {total: 32, logs_per_minute: 6.4, by_severity: {err: 3, crit: 1, warning: 2}};
state.history = [{count: 800}];
renderMetrics();
assert.equal(fields["metric-rate-value"].textContent, "6.4");
assert.equal(fields["metric-errors-value"].textContent, "4");
assert.equal(fields["metric-errors-pct"].textContent, "12.5 %");
state.current = null;
renderMetrics();
assert.equal(fields["metric-rate-value"].textContent, "—");
assert.equal(fields["metric-errors-pct"].textContent, "");
console.log("OK");
"""


THROTTLE_SCRIPT = r"""
import assert from "node:assert/strict";
const { trailingThrottle } = await import("./js/throttle.js");

// Netikras laikrodis: laikmačiai paleidžiami tik runDue() metu.
let now = 0;
const timers = new Map();
let nextId = 1;
const clock = {
  now: () => now,
  setTimer: (fn, ms) => { timers.set(nextId, { fn, at: now + ms }); return nextId++; },
  clearTimer: id => { timers.delete(id); },
};
const runDue = () => { for (const [id, tm] of [...timers]) if (tm.at <= now) { timers.delete(id); tm.fn(); } };

const calls = [];
const refresh = trailingThrottle(() => calls.push(now), 10000, clock);

refresh.request();                          // pirmas įvykis — iš karto
assert.deepEqual(calls, [0]);
now = 3000; refresh.request(); refresh.request();
assert.deepEqual(calls, [0]);               // lango viduje — neatmetamas, o atidedamas (vieną kartą)
now = 9999; runDue(); assert.deepEqual(calls, [0]);
now = 10000; runDue(); assert.deepEqual(calls, [0, 10000]);
now = 25000; refresh.request();             // po lango — vėl iš karto
assert.deepEqual(calls, [0, 10000, 25000]);
now = 26000; refresh.request();             // atidėtas iki 35 s...
now = 27000; refresh.run();                 // ...bet run() (puslapio atidarymas) jį pakeičia
assert.deepEqual(calls, [0, 10000, 25000, 27000]);
now = 40000; runDue(); assert.deepEqual(calls, [0, 10000, 25000, 27000]);
now = 41000; refresh.request(); assert.deepEqual(calls.at(-1), 41000);
assert.equal(timers.size, 0);

// Numatytas laikrodis (Date.now / setTimeout) — tikras atidėjimas.
const real = [];
const fast = trailingThrottle(() => real.push(Date.now()), 50);
fast.request(); fast.request();
await new Promise(r => setTimeout(r, 120));
assert.equal(real.length, 2);
assert.ok(real[1] - real[0] >= 45, `${real[1] - real[0]} ms`);
console.log("OK");
"""


# Tikras main.js su netikru laikrodžiu, puslapiu, fetch ir SSE: kada po įvykio prašoma naujų duomenų.
LIVE_SCRIPT = r"""
import assert from "node:assert/strict";
const any = new Proxy(function () {}, {
  get: (_, name) => name === "then" || name === "firstChild" ? undefined
    : name === Symbol.toPrimitive ? () => "" : name === Symbol.iterator ? function* () {} : any,
  set: () => true, apply: () => any, construct: () => any,
});
const store = { getItem: key => key === "auth_token" ? "ZETONAS" : null, setItem() {}, removeItem() {} };
globalThis.sessionStorage = store;
globalThis.localStorage = store;
globalThis.location = { hash: "#anomalies", hostname: "localhost" };
let hashChanged;
globalThis.window = { location, scrollTo() {}, addEventListener: (name, fn) => { if (name === "hashchange") hashChanged = fn; } };
const found = { textContent: "", classList: any };
globalThis.document = { getElementById: id => id === "search-count" ? found : any, querySelector: () => null,
                        querySelectorAll: () => [], createElement: () => any, createElementNS: () => any, addEventListener() {},
                        documentElement: any, body: any, visibilityState: "visible" };
globalThis.getComputedStyle = () => any;
globalThis.Chart = any;

const start = Date.parse("2026-11-03T10:30:00Z");
let seconds = 0;
const timers = new Map();
Date.now = () => start + seconds * 1000;
globalThis.setTimeout = (fn, ms = 0) => { timers.set(timers.size + 1, { fn, at: Date.now() + ms, done: false }); return timers.size; };
globalThis.clearTimeout = id => { if (timers.has(id)) timers.get(id).done = true; };
globalThis.setInterval = () => 0;
const settle = async () => { for (let i = 0; i < 5; i++) await new Promise(resolve => setImmediate(resolve)); };
async function until(second) {
  seconds = second;
  for (const timer of [...timers.values()]) if (!timer.done && timer.at <= Date.now()) { timer.done = true; timer.fn(); }
  await settle();
}

const asked = [];
const answers = { "/api/health/status": { demo_mode: false, overall: "ok", services: [] }, "/api/stream/ticket": { ticket: "raktas" },
                  "/api/devices/self/details": { status: null, history: [], activity: [], alerts: [] } };
globalThis.fetch = async url => {
  asked.push([url.split("?")[0], seconds]);
  return { status: 200, ok: true, json: async () => answers[url] ?? { points: [], lines: [], alerts: [], devices: [], step_seconds: 900 } };
};
const times = url => asked.filter(([path]) => path === url).map(([, second]) => second);
let source;
globalThis.EventSource = class {
  constructor() { this.on = {}; source = this; }
  addEventListener(name, fn) { this.on[name] = data => fn({ data: JSON.stringify(data) }); }
};

await import("./js/main.js");
await settle();
await until(1);
source.on.traffic({ total: 1 });                         // pirmas įvykis — iš karto
await settle();
assert.equal(times("/api/traffic/history").at(-1), 1);
assert.equal(times("/api/traffic/logs").at(-1), 1);
await until(8);
source.on.traffic({ total: 2 });                         // toliau tinkle tylu, kito įvykio nebus
for (let second = 9; second <= 18; second++) await until(second);
assert.equal(times("/api/traffic/history").at(-1), 11);  // atidėta iki lango pabaigos, neprarasta
assert.equal(times("/api/traffic/logs").at(-1), 11);

location.hash = "#devices/self";
await until(20);
hashChanged();
await settle();
await until(25);
source.on.devices({ devices: [], collector: null });
for (let second = 26; second <= 35; second++) await until(second);
assert.deepEqual(times("/api/devices/self/details"), [20, 30]);
await until(41);
source.on.devices({ devices: [], collector: null });     // po lango — vėl iš karto
await until(42);
source.on.devices({ devices: [], collector: null });
location.hash = "#dashboard";                            // išėjus iš puslapio atidėta užklausa nesiunčiama
hashChanged();
await until(60);
assert.deepEqual(times("/api/devices/self/details"), [20, 30, 41]);

// Po atakos tinkle tylu, srauto įvykio nėra: kad grafike atsirastų raudonas taškas, istorijos prašoma ir gavus įspėjimą.
await until(80);
source.on.alerts({ alerts: [] });
await settle();
assert.equal(times("/api/traffic/history").at(-1), 80);

// Skaičius prie paieškos lauko visada yra atidaryto puslapio rezultatų skaičius.
const { state } = await import("./js/state.js");
state.devices = [{ name: "Web serveris", source: "registered", online: true, hostname: "web-server-01" }];
state.search = "web";
for (const [page, shown] of [["anomalies", "0 rezultatų"], ["devices", "1 rezultatas"]]) {
  location.hash = "#" + page;
  hashChanged();
  assert.equal(found.textContent, shown);
}
console.log("OK");
"""


# Tikri puslapių moduliai su paprastais elementais, kurie įsimena tekstą: kas rodoma lentelėse ir languose.
PAGES_SCRIPT = r"""
import assert from "node:assert/strict";
class Elem {
  constructor() {
    Object.assign(this, { own: "", kids: [], on: {}, style: {}, dataset: {}, value: "" });
    this.classList = { add() {}, remove() {}, toggle() {} };
  }
  get textContent() { return [this.own, ...this.kids.map(kid => kid.textContent)].filter(Boolean).join(" "); }
  set textContent(text) { this.own = String(text); this.kids = []; }
  get parentElement() { return new Elem(); }
  append(...kids) { this.kids.push(...kids.map(kid => kid instanceof Elem ? kid : Object.assign(new Elem(), { own: kid }))); }
  appendChild(kid) { this.kids.push(kid); return kid; }
  replaceChildren(...kids) { this.kids = kids; }
  querySelectorAll() { return []; }
  closest() { return new Elem(); }
  setAttribute() {}
  addEventListener(name, fn) { this.on[name] = fn; }
  titled(title) { return this.title === title ? this : this.kids.map(kid => kid.titled(title)).find(Boolean); }
}
const shown = {};
globalThis.localStorage = { getItem: () => null, setItem: () => {} };
globalThis.window = { location: { hostname: "localhost" } };
globalThis.getComputedStyle = () => ({ getPropertyValue: () => "#000000" });
globalThis.document = { getElementById: id => shown[id] ??= new Elem(), querySelectorAll: () => [], documentElement: new Elem(),
                        createElement: () => new Elem(), createElementNS: () => new Elem() };
const { state } = await import("./js/state.js");
const { t } = await import("./js/i18n.js");
const devicesPage = await import("./js/pages/devices.js");
const { renderDeviceDetail } = await import("./js/pages/device-detail.js");
const anomaliesPage = await import("./js/pages/anomalies.js");

// Kol įrenginių nėra, žemėlapis ir lentelė pataria tą patį: demonstracijoje kolektoriaus 514 prievado nėra.
state.page = "devices";
for (const [demo, advice] of [[true, t("demo_empty")], [false, t("map_empty")]]) {
  state.health = { demo_mode: demo };
  devicesPage.render();
  assert.equal(shown["device-map-empty"].textContent, advice);
  assert.equal(shown["devices-tbody"].textContent, advice);
}

// Instrukcija, atverta iš lentelės, nesako, kad įrenginys ką tik pridėtas.
state.devices = [{ id: "1", name: "Biuro PC", hostname: "biuro-pc", source: "registered", os: "windows", online: true, logs_5m: 3,
                   last_seen: null }];
devicesPage.render();
shown["devices-tbody"].titled("Instrukcija").on.click();
assert.equal(shown["device-tut-title-text"].textContent, "Prijungti kompiuterį");
assert.match(shown["device-tut-intro"].textContent, /Biuro PC/);

// Žemėlapis apima valandą: senesnių įrašų laikas nežinomas, bet jų galėjo būti. Iš viso įspėjimų gali būti
// daugiau, nei jų yra atsakyme.
assert.match(shown["devices-tbody"].textContent, /Per 1 val\. negauta/);
state.devices = [];
state.devicesLoaded = true;
state.deviceKey = state.deviceDetailKey = "senas-pc";
state.deviceDetail = { status: null, history: [], activity: [], alert_count: 34,
                       alerts: [{ alert_type: "ssh_bruteforce", severity: "critical", timestamp: "2026-11-03T10:30:00Z" }] };
renderDeviceDetail();
assert.match(shown["dd-info"].textContent, /Paskutinis logas Per 1 val\. negauta/);
assert.match(shown["dd-info"].textContent, /Įspėjimai \(iš viso\) 34$/);

// Ieškant rodoma, iš kiek įspėjimų ieškota, o ne kiek rasta.
state.page = "anomalies";
state.alerts = state.windowAlerts = ["critical", "medium"].map(severity =>
  ({ alert_type: "ssh_bruteforce", severity, timestamp: "2026-11-03T10:30:00Z" }));
state.search = "kritinis";
anomaliesPage.render();
assert.equal(shown["search-count"].textContent, "1 rezultatas");
assert.equal(shown["alert-types-scope"].textContent, "iš 2 naujausių");
console.log("OK");
"""


STREAM_SCRIPT = r"""
import assert from "node:assert/strict";
const store = new Map([["auth_token", "SESIJOS-ZETONAS"]]);
globalThis.sessionStorage = { getItem: k => store.get(k) ?? null, setItem: (k, v) => store.set(k, v),
                              removeItem: k => store.delete(k) };
globalThis.localStorage = { getItem: () => null, setItem: () => {} };
const located = [];
globalThis.window = { location: { replace: url => located.push(url) } };

// Netikri laikmačiai: pakartotinis jungimasis paleidžiamas tik runTimer() metu.
const timers = [];
globalThis.setTimeout = (fn, ms) => { timers.push({ fn, ms }); return timers.length; };
globalThis.clearTimeout = () => {};
const settle = () => new Promise(resolve => setImmediate(resolve));
const runTimer = async () => { const tm = timers.shift(); tm.fn(); await settle(); return tm.ms; };

const requests = [];
let answers = [];
globalThis.fetch = async (url, options) => {
  requests.push({ url, method: options.method, auth: options.headers.Authorization });
  const answer = answers.shift();
  if (answer instanceof Error) throw answer;
  return { status: 200, ok: true, json: async () => answer };
};
const sources = [];
globalThis.EventSource = class {
  constructor(url) { this.url = url; this.closed = false; this.listeners = {}; sources.push(this); }
  addEventListener(name, fn) { this.listeners[name] = fn; }
  close() { this.closed = true; }
};

const { logout, openStream } = await import("./js/api.js");
const { state } = await import("./js/state.js");

const live = [];
const got = [];
answers = [{ ticket: "raktas/1" }];
openStream({ alerts: data => got.push(data) }, value => live.push(value));
await settle();
// Sesijos žetonas siunčiamas tik antraštėje, o SSE adrese yra vienkartinis raktas.
assert.deepEqual(requests, [{ url: "/api/stream/ticket", method: "POST", auth: "Bearer SESIJOS-ZETONAS" }]);
assert.equal(sources.length, 1);
assert.equal(sources[0].url, "/api/stream?ticket=raktas%2F1");
sources[0].onopen();
assert.deepEqual(live, [true]);
sources[0].listeners.alerts({ data: '{"count": 2}' });
sources[0].listeners.alerts({ data: "sugadinta" });
assert.deepEqual(got, [{ count: 2 }]);

// Nutrūkus ryšiui panaudotas adresas nekartojamas: po 3 s prašoma naujo rakto.
answers = [{ ticket: "raktas2" }];
sources[0].onerror();
assert.equal(sources[0].closed, true);
assert.deepEqual(live, [true, false]);
assert.equal(await runTimer(), 3000);
assert.equal(requests.length, 2);
assert.equal(sources[1].url, "/api/stream?ticket=raktas2");

// Nepavykus gauti rakto (serveris nepasiekiamas) bandoma dar kartą.
answers = [new Error("tinklas"), { ticket: "raktas3" }];
sources[1].onerror();
await runTimer();
assert.equal(sources.length, 2);
assert.equal(timers.length, 1);
await runTimer();
assert.equal(sources[2].url, "/api/stream?ticket=raktas3");

// Atsijungus jungtis uždaroma ir naujų raktų nebeprašoma.
logout();
assert.equal(sources[2].closed, true);
assert.equal(state.stream, null);
assert.deepEqual(located, ["/login"]);
sources[2].onerror();
assert.equal(timers.length, 0);
assert.equal(requests.length, 4);
assert.ok(sources.every(source => !source.url.includes("SESIJOS-ZETONAS")));
console.log("OK");
"""


def _run_node(script: str) -> subprocess.CompletedProcess[str]:
    # Senesnė „Node“ versija (pvz., 18 iš „Ubuntu 24.04“) .js failus laiko moduliais tik tada, kai tai
    # nurodyta faile package.json. Sąsajos kataloge jo nereikia, todėl testams daroma laikina kopija.
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(STATIC / "js", Path(tmp) / "js")
        (Path(tmp) / "package.json").write_text('{"type": "module"}', encoding="utf-8")
        return subprocess.run([NODE, "--input-type=module", "-e", script], cwd=tmp,
                              capture_output=True, text=True, timeout=60, check=False)


@pytest.mark.skipif(NODE is None, reason="Node nėra — frontend logikos testas praleidžiamas")
def test_alert_window_and_i18n_fallbacks():
    for script in (SCRIPT, PAGES_SCRIPT):
        proc = _run_node(script)
        assert proc.returncode == 0, proc.stderr or proc.stdout
        assert proc.stdout.strip().endswith("OK")


@pytest.mark.skipif(NODE is None, reason="Node nėra — frontend logikos testas praleidžiamas")
def test_trailing_throttle_keeps_the_last_request():
    # Lango viduje gautas įvykis turi būti atidėtas, ne prarastas: kitaip tyliame tinkle puslapis pasensta.
    for script in (THROTTLE_SCRIPT, LIVE_SCRIPT):
        proc = _run_node(script)
        assert proc.returncode == 0, proc.stderr or proc.stdout
        assert proc.stdout.strip().endswith("OK")


@pytest.mark.skipif(NODE is None, reason="Node nėra — frontend logikos testas praleidžiamas")
def test_stream_uses_one_time_keys_and_reconnects():
    proc = _run_node(STREAM_SCRIPT)
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert proc.stdout.strip().endswith("OK")
