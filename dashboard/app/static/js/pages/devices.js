// Įrenginių puslapis: žemėlapis, lentelė, prijungimo instrukcijos langas;
// #devices/<raktas> — vieno įrenginio puslapis (pages/device-detail.js).

import { el, emptyRow, iconSpan, initDialog, openDialog, setText } from "../dom.js";
import { state } from "../state.js";
import { t } from "../i18n.js";
import { numFmt, relTime } from "../format.js";
import { filteredDevices, navigate, updateSearchUI, visibleDevices } from "../shell.js";
import { token } from "../charts.js";
import { recentAlertsForDevice } from "../alert-window.js";
import { openDeviceDetail, renderDeviceDetail } from "./device-detail.js";
import { deviceKey, OS_META, sourceLabel } from "./device-meta.js";

export function render() {
  const detail = !!state.deviceKey;
  el("devices-list")?.classList.toggle("hidden", detail);
  el("device-detail")?.classList.toggle("hidden", !detail);
  if (detail) {
    renderDeviceDetail();
    return;
  }

  const devices = state.devices;
  const online  = devices.filter(d => d.online).length;

  // Neaktyvūs (be logų per 5 min) paslėpti. Jungiklis rodomas, kai tokių yra arba kai jis įjungtas.
  const offline = devices.length - online;
  el("devices-offline-toggle")?.classList.toggle("hidden", offline === 0 && !state.showOfflineDevices);
  setText("devices-offline-count", `(${offline})`);
  const offlineBox = el("devices-show-offline");
  if (offlineBox) offlineBox.checked = state.showOfflineDevices;

  renderDeviceMap();
  renderDeviceTable();
}

function deviceNodeColor(d, recentAlerts) {
  if (recentAlerts > 0) return token("--crit");
  if (d.online)        return token("--ok");
  return token("--text-dim");
}

// Žemėlapio brėžinio matmenys ir įrenginio mazgo spindulys.
const MAP = { width: 640, height: 340, cx: 320, cy: 170 };
const NODE_RADIUS = 22;

// SVG kuriamas saugiais DOM metodais; tekstas dedamas per textContent
function svgEl(tag, attrs = {}) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  return e;
}

// Fono spalvos kontūras, kad linijos neitų per pavadinimus.
function mapLabel(text, attrs) {
  const label = svgEl("text", {
    "text-anchor": "middle", "font-size": "11",
    stroke: token("--bg"), "stroke-width": "4", "paint-order": "stroke", ...attrs,
  });
  label.textContent = text;
  return label;
}

function mapLine(d, p) {
  const line = svgEl("line", {
    x1: MAP.cx, y1: MAP.cy, x2: p.x.toFixed(1), y2: p.y.toFixed(1),
    stroke: token(d.online ? "--text-dim" : "--line"), "stroke-width": "1.5",
  });
  if (!d.online) line.setAttribute("stroke-dasharray", "4 4");
  return line;
}

function mapCollector() {
  const { cx, cy } = MAP;
  const g = svgEl("g");
  g.appendChild(svgEl("circle", { cx, cy, r: "30", fill: token(state.collector?.online ? "--accent" : "--text-dim") }));
  [-8, -1, 6].forEach(dy => {
    g.appendChild(svgEl("rect", { x: cx - 10, y: cy + dy, width: "20", height: "4", rx: "1", fill: "#fff", opacity: "0.9" }));
  });
  return g;
}

function mapNode(d, p) {
  const recent = recentAlertsForDevice(state.windowAlerts, d).length;
  const g = svgEl("g", { class: "map-node", style: "cursor:pointer" });
  const tip = svgEl("title");
  tip.textContent = t("map_node_title")(d.name, t(d.online ? "dev_status_online" : "dev_status_offline"),
                                         numFmt(d.logs_5m || 0), recent);
  const circle = svgEl("circle", {
    cx: p.x.toFixed(1), cy: p.y.toFixed(1), r: NODE_RADIUS, fill: deviceNodeColor(d, recent),
  });
  const count = svgEl("text", {
    x: p.x.toFixed(1), y: (p.y + 1).toFixed(1), "text-anchor": "middle",
    "dominant-baseline": "middle", fill: token("--bg"), "font-size": "11", "font-weight": "700",
  });
  count.textContent = recent > 0 ? String(recent) : "";   // skaičius mazge — tik įspėjimai
  const name = mapLabel(d.name.length > 16 ? d.name.slice(0, 15) + "…" : d.name, {
    x: p.x.toFixed(1), y: (p.y + NODE_RADIUS + 14).toFixed(1), fill: token("--text"), "font-weight": "500",
  });
  g.append(tip, circle, count, name);
  g.addEventListener("click", () => openDevice(d));
  return g;
}

// Kodėl žemėlapis ir lentelė tušti. Pats kolektorius sąraše yra visada, todėl svarbu, ar yra kitų įrenginių.
function noDevicesText() {
  return t(state.devices.some(d => d.source !== "self") ? "dev_none_online" : "map_empty");
}

function renderDeviceMap() {
  const host    = el("device-map");
  const emptyEl = el("device-map-empty");
  if (!host) return;

  const devices = visibleDevices();
  const n = devices.length;
  host.classList.toggle("hidden", !n);
  emptyEl?.classList.toggle("hidden", n > 0);
  if (!n) {
    host.replaceChildren();
    if (emptyEl) emptyEl.textContent = noDevicesText();
    return;
  }

  const { width, height, cx, cy } = MAP;
  // Kai įrenginių daug, didėja ir apskritimas, ir brėžinys, kad tilptų visi mazgai ir jų pavadinimai.
  const radius = Math.min(250, 95 + n * 4);
  const top = Math.min(0, cy - radius - NODE_RADIUS - 2);
  const bottom = Math.max(height, cy + radius + NODE_RADIUS + 18);
  const pos = devices.map((_, i) => {
    const angle = (-Math.PI / 2) + (2 * Math.PI * i / n);
    return { x: cx + radius * Math.cos(angle), y: cy + radius * Math.sin(angle) };
  });

  const svg = svgEl("svg", {
    viewBox: `0 ${top} ${width} ${bottom - top}`, width: "100%",
    style: `max-width:${width}px;height:auto`, "font-family": "Inter, sans-serif",
  });
  // Linijos — po mazgais, todėl pridedamos pirmos.
  svg.append(
    ...devices.map((d, i) => mapLine(d, pos[i])),
    mapCollector(),
    mapLabel(t("map_collector"), { x: cx, y: cy + 48, fill: token("--text-strong"), "font-weight": "600" }),
    ...devices.map((d, i) => mapNode(d, pos[i])),
  );
  host.replaceChildren(svg);
}

function textEl(tag, className, text) {
  const e = document.createElement(tag);
  if (className) e.className = className;
  e.textContent = text;
  return e;
}

function cell(className, ...children) {
  const td = document.createElement("td");
  if (className) td.className = className;
  td.append(...children);
  return td;
}

function osCell(d) {
  const meta = OS_META[d.os] || OS_META.unknown;
  const wrap = document.createElement("span");
  wrap.className = "inline-flex items-center gap-1.5 text-muted";
  wrap.append(iconSpan(meta.icon, "text-[16px]"), textEl("span", "", meta.label()));
  return cell("", wrap);
}

function infoCell(d) {
  const btn = document.createElement("button");
  btn.className = "btn btn-icon btn-ghost";
  btn.title = t("dev_info");
  btn.appendChild(iconSpan("info"));
  btn.addEventListener("click", e => { e.stopPropagation(); openDevice(d); });
  return cell("text-right", btn);
}

function deviceRow(d) {
  const tr = document.createElement("tr");
  tr.className = "is-click";
  tr.addEventListener("click", () => openDevice(d));
  tr.append(
    cell("", textEl("div", "font-medium text-strong", d.name), textEl("div", "text-[11px] text-dim", sourceLabel(d))),
    osCell(d),
    cell(d.online ? "text-ok" : "text-muted", t(d.online ? "dev_status_online" : "dev_status_offline")),
    cell("mono", numFmt(d.logs_5m || 0)),
    cell("text-muted", d.last_seen ? relTime(d.last_seen) : t("dev_never")),
    infoCell(d),
  );
  return tr;
}

function renderDeviceTable() {
  const tbody = el("devices-tbody");
  if (!tbody) return;
  tbody.textContent = "";

  const devs = visibleDevices(filteredDevices());
  if (!devs.length) {
    emptyRow(tbody, 6, state.search && state.devices.length
      ? `0 ${state.lang === "lt" ? "rezultatų" : "results"}` : noDevicesText());
    return;
  }
  devs.forEach(d => tbody.appendChild(deviceRow(d)));
}

function openDevice(d) {
  navigate(`devices/${encodeURIComponent(deviceKey(d))}`);
}

export function enterDevicesPage() {
  if (state.deviceKey) openDeviceDetail();
  render();
}

function renderTutorial(os) {
  const collector = window.location.hostname || "<serverio-ip>";
  const fill = s => s.replace(/\{collector\}/g, collector);

  const ol = el("device-tut-steps");
  ol.textContent = "";
  t(`tut_${os}_steps`).forEach(s => {
    const li = document.createElement("li");
    li.className = "leading-relaxed";
    li.textContent = fill(s);
    ol.appendChild(li);
  });

  setText("device-tut-code-label", t(os === "macos" ? "dev_tut_code_label" : "dev_tut_cmd_label"));
  setText("device-tut-code", fill(t(`tut_${os}_code`)));
}

// Įrašo apie kompiuterį nekuriame: prisijungęs jis pats atsiras žemėlapyje kaip aptiktas.
function openConnectComputer() {
  el("device-tut-os").value = "windows";
  renderTutorial("windows");
  openDialog("device-modal");
}

export function init() {
  el("devices-connect-btn")?.addEventListener("click", openConnectComputer);
  el("devices-show-offline")?.addEventListener("change", e => {
    state.showOfflineDevices = e.target.checked;
    updateSearchUI();
    render();
  });
  el("device-tut-os")?.addEventListener("change", e => renderTutorial(e.target.value));
  initDialog("device-modal");
}
