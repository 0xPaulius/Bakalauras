// Anomalijų puslapis: srauto grafikas, įspėjimai pagal tipą, chronologija, žurnalo įrašai.

import { el, emptyRow, setText } from "../dom.js";
import { state } from "../state.js";
import { alertExpl, alertTitle, t } from "../i18n.js";
import { alertRow, sevBadge } from "../alert-dialog.js";
import { alertsPerInterval, alertMatchesDevice, worstSeverity } from "../alert-window.js";
import { filteredAlerts, shownAlerts, updateSearchUI } from "../shell.js";
import { applyAxes, timeLabels, forget, themeOptions, token, track } from "../charts.js";
import { logLineClass, numFmt } from "../format.js";
import { fillDeviceSelect } from "./device-meta.js";

let ctx = {};   // main.js funkcijos, gaunamos per init()

export function render() {
  updateSearchUI();
  renderPulseChart();
  renderAlertTypes();
  renderChronology();
  populateLogsHostSelect();
  renderRawLogs();
}

export function renderPulseChart() {
  const canvas  = el("pulse-chart");
  const emptyEl = el("pulse-empty");
  if (!canvas) return;

  const pts = state.history;
  canvas.parentElement.classList.toggle("hidden", !pts.length);
  if (!pts.length) {
    setText("pulse-scope", "");
    if (state.pulseChart) { forget(state.pulseChart); state.pulseChart.destroy(); state.pulseChart = null; }
    canvas.classList.add("hidden");
    if (emptyEl) { emptyEl.classList.remove("hidden"); emptyEl.textContent = t("no_events"); }
    return;
  }
  canvas.classList.remove("hidden");
  if (emptyEl) emptyEl.classList.add("hidden");

  const host = state.trafficHost;
  const device = state.devices.find(d => d.hostname === host);
  // Grafike žymimi visi įkelti įspėjimai, ne tik 20 naujausių, kaip lentelėje.
  const alerts = filteredAlerts(state.windowAlerts)
    .filter(a => !host || alertMatchesDevice(a, device || { hostname: host }));
  const alertCounts = alertsPerInterval(pts, state.stepSeconds, alerts);
  const scope = [device?.name || host || t("dev_all"), t("chart_step")(state.stepSeconds / 60).toLowerCase()];
  setText("pulse-scope", scope.join(", "));

  const labels = timeLabels(pts, state.lang);
  const values = pts.map(p => p.count);
  const pointRadii = alertCounts.map(c => (c > 0 ? 5 : 0));
  if (state.pulseChart) {
    state.pulseChart.data.labels = labels;
    Object.assign(state.pulseChart.data.datasets[0], { data: values, pointRadius: pointRadii });
  } else {
    state.pulseChart = track(createPulseChart(canvas, labels, values, pointRadii), restylePulseChart);
  }
  state.pulseChart._alertCounts = alertCounts;
  restylePulseChart(state.pulseChart, themeOptions());
  state.pulseChart.update("none");
}

function createPulseChart(canvas, labels, values, pointRadii) {
  return new Chart(canvas, {
    type: "line",
    data: {
      labels,
      datasets: [{
        data: values,
        tension: 0,
        borderWidth: 1.5,
        pointRadius: pointRadii,
        pointHoverRadius: 6,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      interaction: { intersect: false, mode: "index" },
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: pulseTooltip } },
      },
      scales: {
        x: { ticks: { maxTicksLimit: 8 } },
        y: { beginAtZero: true },
      },
    },
  });
}

// Antra eilutė — tik intervalui, kuriame buvo įspėjimų.
function pulseTooltip(item) {
  const alerts = item.chart._alertCounts?.[item.dataIndex] || 0;
  const logs = t("pulse_tip_logs")(numFmt(item.parsed.y));
  return alerts > 0 ? [logs, t("pulse_tip_alerts")(alerts)] : logs;
}

function restylePulseChart(chart, o) {
  const ok = token("--ok");
  const crit = token("--crit");
  const colors = (chart._alertCounts || []).map(c => (c > 0 ? crit : ok));
  Object.assign(chart.data.datasets[0], { borderColor: ok, pointBackgroundColor: colors, pointBorderColor: colors });
  applyAxes(chart, o);
}

// Tipai pagal dažnumą tarp rodomų įspėjimų ir aukščiausias tų įspėjimų lygis.
function renderAlertTypes() {
  const tbody = el("alert-types-table");
  if (!tbody) return;
  tbody.textContent = "";

  const alerts = filteredAlerts();
  const total = shownAlerts().length;   // ieškant — iš kiek įspėjimų ieškota, o ne kiek rasta
  setText("alert-types-scope", total ? t("cards_scope")(total) : "");
  const byType = {};
  for (const a of alerts) (byType[a.alert_type] = byType[a.alert_type] || []).push(a);
  const types = Object.entries(byType).sort((a, b) => b[1].length - a[1].length);

  if (!types.length) {
    emptyRow(tbody, 3, t("no_events"));
    return;
  }

  types.forEach(([type, list]) => {
    const sample = list[0];   // naujausias: jo backend tekstai (LT) — kai žodyne tipo nėra
    const worst = worstSeverity(list);
    const tr = document.createElement("tr");
    tr.title = alertExpl(type) || sample.explanation || "";
    const name = document.createElement("td");
    name.textContent = alertTitle(type, sample.title);
    const sev = document.createElement("td");
    if (worst) sev.appendChild(sevBadge(worst));
    const count = document.createElement("td");
    count.className = "text-right tabular-nums";
    count.textContent = numFmt(list.length);
    tr.append(name, sev, count);
    tbody.appendChild(tr);
  });
}

function renderChronology() {
  const tbody = el("chronology-table");
  if (!tbody) return;
  tbody.textContent = "";
  el("view-all-chrono").classList.toggle("hidden", !state.showAllAlerts && state.windowAlerts.length <= state.alerts.length);
  setText("view-all-chrono", state.showAllAlerts ? t("show_less") : t("view_all_chrono"));

  const alerts = filteredAlerts();
  if (!alerts.length) {
    emptyRow(tbody, 6, t("no_events"));
    return;
  }
  alerts.forEach(a => tbody.appendChild(alertRow(a)));
}

function toggleShowAllAlerts() {
  state.showAllAlerts = !state.showAllAlerts;
  render();
}

function onLogsHostChange() {
  const sel = el("logs-host-select");
  state.logsHost = sel ? sel.value : "";
  ctx.loadRawLogs();
}

export function populateLogsHostSelect() {
  const sel = el("logs-host-select");
  if (sel) state.logsHost = fillDeviceSelect(sel, state.logsHost);
}

function logMatchesQuery(l, q) {
  return [l.line, l.host, l.program, l.severity]
    .some(f => String(f || "").toLowerCase().includes(q));
}

export function renderRawLogs() {
  const listEl = el("logs-list");
  const emptyEl = el("logs-empty");
  if (!listEl) return;
  listEl.textContent = "";

  const q = state.search;
  const logs = q ? state.rawLogs.filter(l => logMatchesQuery(l, q)) : state.rawLogs;

  if (!logs.length) {
    if (emptyEl) { emptyEl.classList.remove("hidden"); emptyEl.textContent = t("logs_empty"); }
    return;
  }
  if (emptyEl) emptyEl.classList.add("hidden");

  logs.forEach(l => {
    const row = document.createElement("div");
    row.className = logLineClass(l.severity);
    row.textContent = l.line || "";
    listEl.appendChild(row);
  });
}

export function init(context) {
  ctx = context;
  el("view-all-chrono")?.addEventListener("click", toggleShowAllAlerts);
  el("logs-host-select")?.addEventListener("change", onLogsHostChange);
  el("logs-refresh-btn")?.addEventListener("click", () => ctx.loadRawLogs());
}
