// Įrenginių puslapis: žemėlapis, lentelė, įrenginių langai;
// #devices/<raktas> — vieno įrenginio puslapis (pages/device-detail.js).

import { closeDialog, el, emptyRow, iconSpan, initDialog, openDialog, setText } from "../dom.js";
import { state } from "../state.js";
import { apiSend } from "../api.js";
import { serverText, t } from "../i18n.js";
import { numFmt, relTime } from "../format.js";
import { filteredDevices, navigate, updateSearchUI, visibleDevices } from "../shell.js";
import { token } from "../charts.js";
import { recentAlertsForDevice } from "../alert-window.js";
import { openDeviceDetail, renderDeviceDetail } from "./device-detail.js";
import { deviceKey, OS_META, sourceLabel } from "./device-meta.js";

let ctx = {};   // main.js funkcijos, gaunamos per init()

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

// Kodėl žemėlapis ir lentelė tušti. Demonstracijoje kolektoriaus 514 prievadas nepasiekiamas.
function noDevicesText() {
  if (state.devices.length) return t("dev_none_online");
  return t(state.health.demo_mode ? "demo_empty" : "map_empty");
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

function iconButton(icon, title, onClick, className = "") {
  const btn = document.createElement("button");
  btn.className = `btn btn-icon btn-ghost ${className}`.trim();
  btn.title = title;
  btn.appendChild(iconSpan(icon));
  btn.addEventListener("click", onClick);
  return btn;
}

function actionsCell(d) {
  const td = cell("text-right whitespace-nowrap", iconButton("info", t("dev_info"), () => openDevice(d)));
  td.addEventListener("click", e => e.stopPropagation());
  if (d.source === "registered" && state.health.demo_mode === false && OS_META[d.os]?.tutorial) {
    td.appendChild(iconButton("help", t("dev_tutorial"), () => showDeviceTutorial(d)));
  }
  if (d.source === "registered") {
    td.appendChild(iconButton("delete", t("dev_delete"), () => deleteDevice(d.id, d.name), "text-crit"));
  }
  return td;
}

function deviceRow(d) {
  const small = "text-[11px] text-dim";
  // Savo serverio realaus hostname nerodome (privatumas).
  const hostname = d.source === "self" ? "" : d.hostname;
  const tr = document.createElement("tr");
  tr.className = "is-click";
  tr.addEventListener("click", () => openDevice(d));
  tr.append(
    cell("", textEl("div", "font-medium text-strong", d.name), textEl("div", small, sourceLabel(d))),
    osCell(d),
    cell("mono", textEl("div", "", d.ip || "—"), textEl("div", small, hostname)),
    cell(d.online ? "text-ok" : "text-muted", t(d.online ? "dev_status_online" : "dev_status_offline")),
    cell("mono", numFmt(d.logs_5m || 0)),
    cell("text-muted", d.last_seen ? relTime(d.last_seen) : t("dev_never")),
    actionsCell(d),
  );
  return tr;
}

function renderDeviceTable() {
  const tbody = el("devices-tbody");
  if (!tbody) return;
  tbody.textContent = "";

  const devs = visibleDevices(filteredDevices());
  if (!devs.length) {
    emptyRow(tbody, 7, state.search && state.devices.length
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

function openAddDeviceModal() {
  if (!el("device-modal")) return;
  el("device-modal-form").classList.remove("hidden");
  el("device-modal-tutorial").classList.add("hidden");
  el("dev-name").value = "";
  el("dev-ip").value = "";
  el("dev-os").value = "macos";
  const err = el("dev-form-error");
  if (err) err.classList.add("hidden");
  openDialog("device-modal");
}

async function submitAddDevice() {
  const name = el("dev-name").value.trim();
  const ip   = el("dev-ip").value.trim();
  const os   = el("dev-os").value;
  const err  = el("dev-form-error");
  const saveBtn = el("dev-save-btn");

  const showErr = msg => {
    if (err) { err.textContent = msg; err.classList.remove("hidden"); }
  };

  if (!name)              return showErr(t("dev_err_name"));
  if (!/^(\d{1,3}\.){3}\d{1,3}$/.test(ip)) return showErr(t("dev_err_ip"));

  if (saveBtn) { saveBtn.disabled = true; saveBtn.textContent = t("dev_saving"); }
  try {
    const device = await apiSend("/api/devices", "POST", { name, ip, os });
    await ctx.loadDevices();
    navigate("devices");
    if (state.health.demo_mode === false) showDeviceTutorial(device, true);
    else closeDialog("device-modal");
  } catch (e) {
    showErr(serverText(e.message) || t("dev_err_ip"));
  } finally {
    if (saveBtn) { saveBtn.disabled = false; saveBtn.textContent = t("dev_save"); }
  }
}

function renderTutorial(os) {
  const key = OS_META[os].tutorial;
  const collector = window.location.hostname || "<serverio-ip>";
  const fill = s => s.replace(/\{collector\}/g, collector);

  const ol = el("device-tut-steps");
  ol.textContent = "";
  t(`tut_${key}_steps`).forEach(s => {
    const li = document.createElement("li");
    li.className = "leading-relaxed";
    li.textContent = fill(s);
    ol.appendChild(li);
  });

  setText("device-tut-code-label", t(key === "macos" ? "dev_tut_code_label" : "dev_tut_cmd_label"));
  setText("device-tut-code", fill(t(`tut_${key}_code`)));
}

function openTutorialPanel(icon, title, intro, pickOs) {
  el("device-modal-form").classList.add("hidden");
  el("device-modal-tutorial").classList.remove("hidden");
  el("device-tut-os-wrap").classList.toggle("hidden", !pickOs);
  setText("device-tut-icon", icon);
  setText("device-tut-title-text", title);
  setText("device-tut-intro", intro);
  openDialog("device-modal");
}

// added — įrenginys ką tik pridėtas (kitaip instrukcija atverta iš lentelės).
function showDeviceTutorial(device, added = false) {
  if (!el("device-modal")) return;
  openTutorialPanel(added ? "check_circle" : "computer", t(added ? "dev_tut_heading" : "dev_connect_btn"),
                    t("dev_tut_intro")(device.name), false);
  renderTutorial(device.os);
}

// Tikram kompiuteriui įrašo nekuriame: prisijungęs jis pats atsiras žemėlapyje kaip aptiktas.
function openConnectComputer() {
  if (!el("device-modal")) return;
  openTutorialPanel("computer", t("dev_connect_btn"), t("dev_connect_intro"), true);
  el("device-tut-os").value = "windows";
  renderTutorial("windows");
}

async function deleteDevice(id, name) {
  if (!confirm(t("dev_delete_confirm")(name))) return;
  try {
    await apiSend(`/api/devices/${id}`, "DELETE");
    await ctx.loadDevices();
    render();
  } catch (e) {
    alert(serverText(e.message));
  }
}

export function init(context) {
  ctx = context;
  el("devices-connect-btn")?.addEventListener("click", openConnectComputer);
  el("devices-add-btn")?.addEventListener("click", openAddDeviceModal);
  el("devices-show-offline")?.addEventListener("change", e => {
    state.showOfflineDevices = e.target.checked;
    updateSearchUI();
    render();
  });
  el("dev-save-btn")?.addEventListener("click", submitAddDevice);
  el("device-tut-os")?.addEventListener("change", e => renderTutorial(e.target.value));
  initDialog("device-modal");
}
