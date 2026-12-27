// Įėjimo modulis: duomenų įkėlimas, tiesioginiai atnaujinimai, kalbos perjungimas, puslapių sujungimas.

import { el, initDialog, setText } from "./dom.js";
import { state } from "./state.js";
import { fetchJSON, logout, openStream, requireAuth } from "./api.js";
import { applyLabels, t } from "./i18n.js";
import { hideBanner, initNavigation, initShortcuts, initTheme, navigate, refreshFrameLabels, renderHealth, setLive,
         setNavCount, showBanner, updateSearchUI } from "./shell.js";
import { recentThreats } from "./alert-window.js";
import { trailingThrottle } from "./throttle.js";
import { init as initAnomalies, populateLogsHostSelect, render as renderAnomaliesPage, renderPulseChart, renderRawLogs } from "./pages/anomalies.js";
import { render as renderAttackPage } from "./pages/attack.js";
import { enterDevicesPage, init as initDevices, render as renderDevicesPage } from "./pages/devices.js";
import { init as initDeviceDetail, loadDeviceDetail, maybeRefreshDeviceDetail } from "./pages/device-detail.js";
import { init as initNotifications, loadNotificationSettings } from "./pages/notifications.js";
import { closeRangeMenu, init as initOverview, populateTrafficDeviceSelect, render as renderOverview, renderAlertPanels,
         renderMetrics, renderRangeMenu, renderTrafficChart, renderTrafficDeviceStats } from "./pages/overview.js";

function applyHealth(data) {
  const modeChanged = state.health.demo_mode !== data.demo_mode;
  state.health = data;
  el("demo-notice").classList.toggle("hidden", !data.demo_mode);
  el("devices-connect-btn").classList.toggle("hidden", data.demo_mode !== false);
  if (modeChanged && state.page === "devices") renderDevicesPage();
  renderHealth();
}

async function loadHealth() {
  try {
    applyHealth(await fetchJSON("/api/health/status"));
  } catch (e) {
    loadFailed("Health:", e);
  }
}

function applyTrafficCurrent(data) {
  state.current = data;
  renderMetrics();
}

async function loadTrafficCurrent() {
  try {
    applyTrafficCurrent(await fetchJSON("/api/traffic/current"));
  } catch (e) {
    loadFailed("Traffic current:", e);
  }
}

let historySeq = 0;

async function loadTrafficHistory() {
  const seq = ++historySeq;
  try {
    const q = state.trafficHost ? `&host=${encodeURIComponent(state.trafficHost)}` : "";
    const data = await fetchJSON(`/api/traffic/history?hours=${state.rangeHours}${q}`);
    if (seq !== historySeq) return;
    state.history = data.points || [];
    state.stepSeconds = data.step_seconds;
    renderTrafficChart();
    if (state.page === "anomalies") renderPulseChart();
  } catch (e) {
    if (seq === historySeq) loadFailed("Traffic history:", e);
  }
}

function loadFailed(what, e) {
  console.error(what, e);
  showBanner(t("load_failed"), retryAll);
}

async function retryAll() {
  const detail = state.page === "devices" && state.deviceKey ? loadDeviceDetail() : null;
  await Promise.allSettled([loadHealth(), loadTrafficCurrent(), loadTrafficHistory(), loadAlerts(), loadDevices(), detail]);
}

let connectionLost = false;

// Atkūrus nutrūkusį ryšį, duomenys įkeliami iš naujo, o klaidos juosta lieka tik tada, kai to padaryti
// nepavyksta.
function onConnection(live) {
  setLive(live);
  if (live && connectionLost) {
    hideBanner();
    retryAll();
  }
  connectionLost = !live;
}

function applyAlerts(data) {
  state.alertsLoaded = true;
  state.windowAlerts = data.alerts || [];
  state.alerts = state.windowAlerts.slice(0, RECENT_TABLE_SIZE);
  renderAlertPanels();
  setNavCount(recentThreats(state.windowAlerts).length);
  if (state.page === "devices") renderDevicesPage();   // žemėlapio ir įrenginio spalva — pagal naujus įspėjimus
  if (state.page === "attack") attackCoverageRefresh.request();
  if (state.page === "anomalies") renderAnomaliesPage();
}

const ALERT_WINDOW_REFRESH_MS = 30 * 1000;
const ALERT_WINDOW_SIZE = 100;   // kaip serverio SSE (routers/stream.py ALERT_WINDOW_LIMIT)
const RECENT_TABLE_SIZE = 20;

function refreshAlertWindows() {
  renderAlertPanels();
  setNavCount(recentThreats(state.windowAlerts).length);
  if (state.page === "devices" && !state.deviceKey) renderDevicesPage();
}

async function loadAlerts() {
  try {
    applyAlerts(await fetchJSON(`/api/alerts/recent?limit=${ALERT_WINDOW_SIZE}`));
  } catch (e) {
    loadFailed("Alerts:", e);
  }
}

let attackCoverageSeq = 0;   // rodomas tik naujausios užklausos atsakymas

async function loadAttackCoverage() {
  const seq = ++attackCoverageSeq;
  try {
    const data = await fetchJSON("/api/attack/coverage");
    if (seq !== attackCoverageSeq) return;
    state.attackCoverage = data;
  } catch (e) {
    if (seq !== attackCoverageSeq) return;
    loadFailed("ATT&CK:", e);   // paskutiniai gauti duomenys lieka rodomi
  }
  renderAttackPage();
}

// SSE „alerts“ siunčiamas tik pasikeitus įspėjimams, todėl lango viduje gautas įvykis atidedamas, o ne
// atmetamas: naujas aptikimas matomas per ≤ 15 s (5 s SSE ciklas ir 10 s langas).
const ATTACK_REFRESH_MS = 10 * 1000;
const attackCoverageRefresh = trailingThrottle(() => {
  if (state.page === "attack") loadAttackCoverage();
}, ATTACK_REFRESH_MS);

function applyDevices(data) {
  state.devices = data.devices || [];
  state.collector = data.collector || null;
  state.devicesLoaded = true;
  populateTrafficDeviceSelect();
  populateLogsHostSelect();
  renderTrafficDeviceStats();
  if (state.page === "devices") { renderDevicesPage(); maybeRefreshDeviceDetail(); if (state.search) updateSearchUI(); }
}

async function loadDevices() {
  try {
    applyDevices(await fetchJSON("/api/devices/map"));
  } catch (e) {
    loadFailed("Devices:", e);
  }
}

let rawLogsSeq = 0;

async function loadRawLogs() {
  const seq = ++rawLogsSeq;
  try {
    const q = state.logsHost ? `&host=${encodeURIComponent(state.logsHost)}` : "";
    const data = await fetchJSON(`/api/traffic/logs?limit=200${q}`);
    if (seq !== rawLogsSeq) return;
    state.rawLogs = data.lines || [];
    renderRawLogs();
  } catch (e) {
    if (seq === rawLogsSeq) loadFailed("Raw logs:", e);
  }
}

function applyI18n() {
  applyLabels();
  if (state.page === "attack") renderAttackPage();
  renderRangeMenu();
  setText("view-all-chrono", state.showAllAlerts ? t("show_less") : t("view_all_chrono"));
  refreshFrameLabels();
  document.documentElement.lang = state.lang;
}

function toggleLang() {
  state.lang = state.lang === "lt" ? "en" : "lt";
  localStorage.setItem("lang", state.lang);
  applyI18n();
  renderHealth();
  setNavCount(recentThreats(state.windowAlerts).length);
  updateSearchUI();
  setText("notify-status", "");
  renderOverview();
  if (state.page === "anomalies") renderAnomaliesPage();
  if (state.page === "devices")   renderDevicesPage();
}

function maybeRefreshHistory() {
  // Grafiko duomenys priklauso nuo pasirinkto laikotarpio ir įrenginio, todėl per SSE nesiunčiami:
  // gavęs srauto įvykį, klientas juos įkelia pats, bet ne dažniau kaip kas 12 s.
  const now = Date.now();
  if (now - state._lastHistory > 12000) {
    state._lastHistory = now;
    loadTrafficHistory();
    if (state.page === "anomalies") loadRawLogs();
  }
}

function enterPage(page) {
  if (page === "anomalies") { renderAnomaliesPage(); loadRawLogs(); }
  if (page === "devices")   enterDevicesPage();
  if (page === "attack")    attackCoverageRefresh.run();
  if (page === "messages")  loadNotificationSettings();
}

const streamHandlers = {
  health:  applyHealth,
  alerts:  applyAlerts,
  devices: applyDevices,
  traffic: data => { applyTrafficCurrent(data); maybeRefreshHistory(); },
};

function clearSearch() {
  state.search = "";
  const searchInput = el("search-input");
  if (searchInput) searchInput.value = "";
  updateSearchUI();
  if (state.page === "anomalies") renderAnomaliesPage();
  else if (state.page === "devices") renderDevicesPage();
}

async function init() {
  if (!requireAuth()) return;

  applyI18n();
  setText("user-name", sessionStorage.getItem("auth_user") || "");
  setLive(false);
  // Keičiant temą perpiešiame SVG žemėlapį ir įrenginio grafikus.
  initTheme(() => { if (state.page === "devices") renderDevicesPage(); });
  initShortcuts(clearSearch);

  // Puslapių moduliai main.js neimportuoja (susidarytų ciklas), todėl jo funkcijas gauna per ctx.
  const ctx = { loadTrafficHistory, loadTrafficCurrent, loadRawLogs, loadDevices, loadFailed };
  initOverview(ctx);
  initAnomalies(ctx);
  initDevices(ctx);
  initDeviceDetail(ctx);
  initNotifications();
  initDialog("alert-info-modal");
  el("lang-btn")?.addEventListener("click", toggleLang);
  el("logout-btn")?.addEventListener("click", logout);
  initNavigation(enterPage);

  const searchInput = el("search-input");
  const clearBtn    = el("search-clear");

  if (searchInput) {
    searchInput.addEventListener("input", () => {
      state.search = searchInput.value.trim().toLowerCase();
      updateSearchUI();
      if (state.search && state.page === "dashboard") {
        navigate("anomalies");
      } else if (state.page === "anomalies") {
        renderAnomaliesPage();
      } else if (state.page === "devices") {
        if (state.deviceKey) navigate("devices");   // paieška — įrenginių sąraše
        else renderDevicesPage();
      }
    });
  }

  if (clearBtn) clearBtn.addEventListener("click", clearSearch);

  // Laiko intervalo meniu uždaromas paspaudus kitur
  document.addEventListener("click", (ev) => {
    const btn = el("range-btn");
    const menu = el("range-menu");
    if (menu && !menu.classList.contains("hidden") &&
        btn && !btn.contains(ev.target) && !menu.contains(ev.target)) {
      closeRangeMenu();
    }
  });

  await Promise.allSettled([
    loadHealth(),
    loadTrafficCurrent(),
    loadTrafficHistory(),
    loadAlerts(),
    loadDevices(),
  ]);

  openStream(streamHandlers, onConnection);
  // Valandos langas „sensta“ ir be naujų įvykių: plytelė, meniu skaičius ir žemėlapis perskaičiuojami.
  setInterval(refreshAlertWindows, ALERT_WINDOW_REFRESH_MS);

  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState !== "visible") return;
    loadTrafficHistory();
    if (state.page === "devices" && state.deviceKey) loadDeviceDetail();
  });
}

init();
