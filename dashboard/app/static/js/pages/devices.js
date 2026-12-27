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

function renderDeviceMap() {
  const host    = el("device-map");
  const emptyEl = el("device-map-empty");
  if (!host) return;

  const clear = (node) => { while (node.firstChild) node.removeChild(node.firstChild); };

  const devices = visibleDevices();
  if (!devices.length) {
    clear(host);
    host.classList.add("hidden");
    if (emptyEl) {
      emptyEl.classList.remove("hidden");
      emptyEl.textContent = state.devices.length ? t("dev_none_online") : t(state.health.demo_mode ? "demo_empty" : "map_empty");
    }
    return;
  }
  host.classList.remove("hidden");
  if (emptyEl) emptyEl.classList.add("hidden");

  const W = 640, H = 340, cx = W / 2, cy = H / 2;
  const n = devices.length;
  const R = Math.min(150, 95 + n * 4);
  const collectorOnline = !!(state.collector && state.collector.online);

  const pos = devices.map((d, i) => {
    const ang = (-Math.PI / 2) + (2 * Math.PI * i / n);
    return { x: cx + R * Math.cos(ang), y: cy + R * Math.sin(ang) };
  });

  // SVG kuriamas saugiais DOM metodais; tekstas dedamas per textContent
  const NS = "http://www.w3.org/2000/svg";
  const svgEl = (tag, attrs) => {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    return e;
  };

  const svg = svgEl("svg", {
    viewBox: `0 0 ${W} ${H}`, width: "100%",
    style: `max-width:${W}px;height:auto`, "font-family": "Inter, sans-serif",
  });

  // Linijos iki kolektoriaus
  pos.forEach((p, i) => {
    const d = devices[i];
    const line = svgEl("line", {
      x1: cx, y1: cy, x2: p.x.toFixed(1), y2: p.y.toFixed(1),
      stroke: token(d.online ? "--text-dim" : "--line"), "stroke-width": "1.5",
    });
    if (!d.online) line.setAttribute("stroke-dasharray", "4 4");
    svg.appendChild(line);
  });

  // Fono spalvos kontūras, kad linijos neitų per pavadinimus.
  const labelStyle = { "text-anchor": "middle", "font-size": "11",
                       stroke: token("--bg"), "stroke-width": "4", "paint-order": "stroke" };

  // Kolektorius (centras)
  const cCol = token(collectorOnline ? "--accent" : "--text-dim");
  const cg = svgEl("g", {});
  cg.appendChild(svgEl("circle", { cx, cy, r: "30", fill: cCol }));
  [-8, -1, 6].forEach(dy => {
    cg.appendChild(svgEl("rect", { x: cx - 10, y: cy + dy, width: "20", height: "4", rx: "1", fill: "#fff", opacity: "0.9" }));
  });
  svg.appendChild(cg);

  const cLabel = svgEl("text", {
    ...labelStyle, x: cx, y: cy + 48, fill: token("--text-strong"), "font-weight": "600",
  });
  cLabel.textContent = t("map_collector");
  svg.appendChild(cLabel);

  // Įrenginių mazgai
  pos.forEach((p, i) => {
    const d = devices[i];
    const r = 22;
    const name = d.name.length > 16 ? d.name.slice(0, 15) + "…" : d.name;
    const recent = recentAlertsForDevice(state.windowAlerts, d).length;
    const g = svgEl("g", { class: "map-node", style: "cursor:pointer" });
    const tip = svgEl("title", {});
    tip.textContent = t("map_node_title")(d.name, t(d.online ? "dev_status_online" : "dev_status_offline"),
                                           numFmt(d.logs_5m || 0), recent);
    g.appendChild(tip);
    g.appendChild(svgEl("circle", {
      cx: p.x.toFixed(1), cy: p.y.toFixed(1), r: String(r),
      fill: deviceNodeColor(d, recent),
    }));
    const countT = svgEl("text", {
      x: p.x.toFixed(1), y: (p.y + 1).toFixed(1), "text-anchor": "middle",
      "dominant-baseline": "middle", fill: token("--bg"), "font-size": "11", "font-weight": "700",
    });
    countT.textContent = recent > 0 ? String(recent) : "";   // skaičius mazge — tik įspėjimai
    g.appendChild(countT);
    const nameT = svgEl("text", {
      ...labelStyle, x: p.x.toFixed(1), y: (p.y + r + 14).toFixed(1), fill: token("--text"), "font-weight": "500",
    });
    nameT.textContent = name;
    g.appendChild(nameT);
    g.addEventListener("click", () => openDevice(d));
    svg.appendChild(g);
  });

  clear(host);
  host.appendChild(svg);
}

function renderDeviceTable() {
  const tbody = el("devices-tbody");
  if (!tbody) return;
  tbody.textContent = "";

  const devs = visibleDevices(filteredDevices());
  if (!devs.length) {
    emptyRow(tbody, 7, !state.devices.length ? t("map_empty")
      : state.search ? `0 ${state.lang === "lt" ? "rezultatų" : "results"}` : t("dev_none_online"));
    return;
  }

  devs.forEach(d => {
    const tr = document.createElement("tr");
    tr.className = "is-click";
    tr.addEventListener("click", () => openDevice(d));

    const tdName = document.createElement("td");
    const nm = document.createElement("div");
    nm.className = "font-medium text-strong";
    nm.textContent = d.name;
    const src = document.createElement("div");
    src.className = "text-[11px] text-dim";
    src.textContent = sourceLabel(d);
    tdName.appendChild(nm);
    tdName.appendChild(src);

    const tdOs = document.createElement("td");
    const osMeta = OS_META[d.os] || OS_META.unknown;
    const osWrap = document.createElement("span");
    osWrap.className = "inline-flex items-center gap-1.5 text-muted";
    const osText = document.createElement("span");
    osText.textContent = osMeta.label();
    osWrap.append(iconSpan(osMeta.icon, "text-[16px]"), osText);
    tdOs.appendChild(osWrap);

    const tdId = document.createElement("td");
    tdId.className = "mono";
    const ipLine = document.createElement("div");
    ipLine.textContent = d.ip || "—";
    const hostLine = document.createElement("div");
    hostLine.className = "text-[11px] text-dim";
    // Savo serverio realaus hostname nerodome (privatumas).
    hostLine.textContent = d.source === "self" ? "" : d.hostname;
    tdId.appendChild(ipLine);
    tdId.appendChild(hostLine);

    const tdStatus = document.createElement("td");
    tdStatus.className = d.online ? "text-ok" : "text-muted";
    tdStatus.textContent = d.online ? t("dev_status_online") : t("dev_status_offline");

    const tdLogs = document.createElement("td");
    tdLogs.className = "mono";
    tdLogs.textContent = numFmt(d.logs_5m || 0);

    const tdSeen = document.createElement("td");
    tdSeen.className = "text-muted";
    tdSeen.textContent = d.last_seen ? relTime(d.last_seen) : t("dev_never");

    const tdActions = document.createElement("td");
    tdActions.className = "text-right whitespace-nowrap";
    tdActions.addEventListener("click", e => e.stopPropagation());

    const infoBtn = document.createElement("button");
    infoBtn.className = "btn btn-icon btn-ghost";
    infoBtn.title = t("dev_info");
    infoBtn.appendChild(iconSpan("info"));
    infoBtn.addEventListener("click", () => openDevice(d));
    tdActions.appendChild(infoBtn);

    if (d.source === "registered" && state.health.demo_mode === false) {
      const tutBtn = document.createElement("button");
      tutBtn.className = "btn btn-icon btn-ghost";
      tutBtn.title = t("dev_tutorial");
      tutBtn.appendChild(iconSpan("help"));
      tutBtn.addEventListener("click", () => showDeviceTutorial(d));
      tdActions.appendChild(tutBtn);
    }

    if (d.source === "registered") {
      const delBtn = document.createElement("button");
      delBtn.className = "btn btn-icon btn-ghost text-crit";
      delBtn.title = t("dev_delete");
      delBtn.appendChild(iconSpan("delete"));
      delBtn.addEventListener("click", () => deleteDevice(d.id, d.name));
      tdActions.appendChild(delBtn);
    }

    tr.appendChild(tdName);
    tr.appendChild(tdOs);
    tr.appendChild(tdId);
    tr.appendChild(tdStatus);
    tr.appendChild(tdLogs);
    tr.appendChild(tdSeen);
    tr.appendChild(tdActions);
    tbody.appendChild(tr);
  });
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
    if (state.health.demo_mode === false) showDeviceTutorial(device);
    else closeDialog("device-modal");
  } catch (e) {
    showErr(serverText(e.message) || t("dev_err_ip"));
  } finally {
    if (saveBtn) { saveBtn.disabled = false; saveBtn.textContent = t("dev_save"); }
  }
}

function renderTutorial(os) {
  const key = os === "windows" || os === "linux" ? os : "macos";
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

function showDeviceTutorial(device) {
  if (!el("device-modal")) return;
  openTutorialPanel("check_circle", t("dev_tut_heading"), t("dev_tut_intro")(device.name), false);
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
