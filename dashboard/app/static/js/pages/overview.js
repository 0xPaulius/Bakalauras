// Apžvalgos puslapis: rodikliai, laiko intervalas, srauto grafikas, svarbiausi įvykiai.

import { el, emptyRow, setText } from "../dom.js";
import { state } from "../state.js";
import { sevLabel, t } from "../i18n.js";
import { numFmt, relTime } from "../format.js";
import { alertRow } from "../alert-dialog.js";
import { recentThreats, worstSeverity } from "../alert-window.js";
import { applyAxes, timeLabels, themeOptions, token, track } from "../charts.js";
import { fillDeviceSelect } from "./device-meta.js";

let ctx = {};   // main.js funkcijos, gaunamos per init()

const TIME_RANGES = [
  { h: 1,   key: "range_1h"  },
  { h: 6,   key: "range_6h"  },
  { h: 12,  key: "range_12h" },
  { h: 24,  key: "range_24h" },
  { h: 48,  key: "range_2d"  },
  { h: 168, key: "range_7d"  },
];

function currentRangeLabel() {
  const r = TIME_RANGES.find(x => x.h === state.rangeHours) || TIME_RANGES[3];
  return t(r.key);
}

export function renderRangeMenu() {
  const menu = el("range-menu");
  if (!menu) return;
  menu.textContent = "";
  TIME_RANGES.forEach(r => {
    const btn = document.createElement("button");
    btn.className = "menu-item" + (r.h === state.rangeHours ? " is-active" : "");
    btn.textContent = t(r.key);
    btn.addEventListener("click", () => setRange(r.h));
    menu.appendChild(btn);
  });
  setText("range-label", currentRangeLabel());
}

function toggleRangeMenu(ev) {
  ev.stopPropagation();
  const menu = el("range-menu");
  el("range-btn").setAttribute("aria-expanded", String(!menu.classList.toggle("hidden")));
}

export function closeRangeMenu() {
  const menu = el("range-menu");
  if (menu) menu.classList.add("hidden");
  el("range-btn")?.setAttribute("aria-expanded", "false");
}

function setRange(hours) {
  state.rangeHours = hours;
  localStorage.setItem("range_hours", String(hours));
  closeRangeMenu();
  renderRangeMenu();
  reloadChart();
}

function errorCount() {
  if (!state.current) return 0;
  // Syslog klaidų lygiai, pavadinti kaip syslog-ng ${LEVEL}.
  const s = state.current.by_severity || {};
  return (s.emerg || 0) + (s.alert || 0) + (s.crit || 0) + (s.err || 0);
}

export function renderMetrics() {
  const data = state.current;
  const errors = errorCount();
  setText("metric-logs-value", data ? numFmt(data.total) : "—");
  setText("metric-rate-value", data ? numFmt(data.logs_per_minute) : "—");
  setText("metric-errors-value", data ? numFmt(errors) : "—");
  const share = data?.total ? Math.round(errors * 1000 / data.total) / 10 : null;
  setText("metric-errors-pct", share == null ? "" : `${numFmt(share)} %`);
}

function reloadChart() {
  state.history = [];
  renderTrafficChart();
  ctx.loadTrafficHistory();
}

export function renderTrafficChart() {
  const canvas = el("traffic-chart");
  if (!canvas) return;
  const empty = !state.history.length;
  canvas.parentElement.classList.toggle("hidden", empty);
  el("traffic-empty").classList.toggle("hidden", !empty);
  if (empty) {
    for (const id of ["traffic-step", "chart-total", "traffic-avg", "traffic-max", "traffic-last"]) {
      setText(id, "—");
    }
    return;
  }
  const labels = timeLabels(state.history, state.lang);
  const values = state.history.map(p => p.count);
  const total = values.reduce((a, b) => a + b, 0);
  setText("traffic-step", t("chart_step")(state.stepSeconds / 60));
  setText("chart-total", numFmt(total));
  setText("traffic-avg", numFmt(Math.round(total / values.length * 10) / 10));
  setText("traffic-max", numFmt(Math.max(...values)));
  setText("traffic-last", numFmt(values.at(-1)));

  if (state.trafficChart) {
    state.trafficChart.data.labels = labels;
    state.trafficChart.data.datasets[0].data = values;
    state.trafficChart.update("none");
    return;
  }

  const chart = createTrafficChart(canvas, labels, values);
  restyleTrafficChart(chart, themeOptions());
  chart.update("none");
  state.trafficChart = track(chart, restyleTrafficChart);
}

function createTrafficChart(canvas, labels, values) {
  return new Chart(canvas, {
    type: "bar",
    data: {
      labels,
      datasets: [{
        data: values,
        backgroundColor: token("--accent"),   // be spalvos Chart.js parinktų savo
        maxBarThickness: 26,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      interaction: { intersect: false, mode: "index" },
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: ctx => t("pulse_tip_logs")(numFmt(ctx.parsed.y)) } },
      },
      scales: {
        x: { ticks: { maxTicksLimit: 8 } },
        y: { beginAtZero: true },
      },
    },
  });
}

function restyleTrafficChart(chart, o) {
  chart.data.datasets[0].backgroundColor = token("--accent");
  applyAxes(chart, o);
}

function onTrafficDeviceChange() {
  const sel = el("traffic-device-select");
  state.trafficHost = sel ? sel.value : "";
  reloadChart();
  renderTrafficDeviceStats();
}

export function populateTrafficDeviceSelect() {
  const sel = el("traffic-device-select");
  if (!sel) return;
  if (fillDeviceSelect(sel, state.trafficHost) !== state.trafficHost) {   // įrenginys dingo iš sąrašo
    state.trafficHost = "";
    reloadChart();
  }
}

export function renderTrafficDeviceStats() {
  const box = el("traffic-device-stats");
  if (!box) return;
  const d = state.trafficHost ? state.devices.find(x => x.hostname === state.trafficHost) : null;
  if (!d) { box.classList.add("hidden"); return; }
  box.classList.remove("hidden");
  setText("tds-status",   d.online ? t("dev_status_online") : t("dev_status_offline"));
  setText("tds-logs5m",   numFmt(d.logs_5m || 0));
  setText("tds-lastseen", d.last_seen ? relTime(d.last_seen) : t("dev_never"));
  setText("tds-alerts",   String(d.alert_count || 0));
}

function renderKeyEvents() {
  const tbody = el("key-events-table");
  if (!tbody) return;
  tbody.textContent = "";
  if (!state.alerts.length) { emptyRow(tbody, 6, t("no_events")); return; }
  state.alerts.slice(0, 4).forEach(a => tbody.appendChild(alertRow(a)));
}

// Plytelė raudona, kai yra aukšto ar kritinio lygio grėsmių, geltona — kai tik vidutinio.
function renderThreats() {
  const threats = recentThreats(state.windowAlerts);
  const worst = worstSeverity(threats);
  setText("hero-threats", state.alertsLoaded ? numFmt(threats.length) : "—");
  const panel = el("threat-panel");
  panel?.classList.toggle("stat-threat", worst === "high" || worst === "critical");
  panel?.classList.toggle("stat-threat-warn", worst === "medium");
}

const SEVERITIES = ["critical", "high", "medium", "low"];

function renderSeverityBreakdown() {
  const box = el("sev-breakdown");
  if (!box) return;
  box.textContent = "";
  const shown = state.alerts.length;
  const scope = state.windowAlerts.length > shown ? t("cards_scope")(shown) : `${t("total")} ${numFmt(shown)}`;
  setText("severity-scope", state.alertsLoaded ? scope : "");
  if (!state.alerts.length) {
    const empty = document.createElement("div");
    empty.className = "empty";
    empty.textContent = t("no_events");
    box.appendChild(empty);
    return;
  }
  const counts = Object.fromEntries(SEVERITIES.map(s => [s, 0]));
  state.alerts.forEach(a => { if (a.severity in counts) counts[a.severity]++; });
  SEVERITIES.forEach(s => {
    const row = document.createElement("div");
    row.className = "gauge-row";
    const label = document.createElement("span");
    label.textContent = sevLabel(s);
    const trackEl = document.createElement("div");
    trackEl.className = "gauge-track";
    const fill = document.createElement("div");
    fill.className = `gauge-fill bg-sev-${s}`;
    fill.style.width = `${counts[s] / state.alerts.length * 100}%`;
    trackEl.appendChild(fill);
    const count = document.createElement("b");
    count.className = `sev-${s}`;
    count.textContent = String(counts[s]);
    row.append(label, trackEl, count);
    box.appendChild(row);
  });
}

export function renderAlertPanels() {
  renderKeyEvents();
  renderThreats();
  renderSeverityBreakdown();
}

export function init(context) {
  ctx = context;
  el("range-btn")?.addEventListener("click", toggleRangeMenu);
  el("traffic-device-select")?.addEventListener("change", onTrafficDeviceChange);
  el("refresh-btn")?.addEventListener("click", () => { ctx.loadTrafficHistory(); ctx.loadTrafficCurrent(); });
}

export function render() {
  renderMetrics();
  renderAlertPanels();
  renderTrafficChart();
  populateTrafficDeviceSelect();
  renderTrafficDeviceStats();
}
