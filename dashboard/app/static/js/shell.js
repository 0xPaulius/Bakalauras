// Puslapio rėmas: navigacija, sistemos būklė, paieška.

import { el, iconSpan, setText } from "./dom.js";
import { state } from "./state.js";
import { alertTitle, serverText, serviceLabel, sevLabel, t } from "./i18n.js";
import { applyTheme } from "./charts.js";

const PAGES = ["dashboard", "anomalies", "devices", "attack", "messages"];
let onEnter = () => {};
let liveConnected = false;

// main.js perduoda, ką daryti atidarius puslapį; puslapis laikomas URL #fragmente.
export function initNavigation(enter) {
  onEnter = enter;
  document.querySelectorAll("[data-nav]").forEach(btn =>
    btn.addEventListener("click", () => navigate(btn.dataset.nav)));
  window.addEventListener("hashchange", () => showPage(routeFromHash()));
  showPage(routeFromHash());
}

// route — puslapis („devices“) arba įrenginys („devices/self“).
export function navigate(route) {
  if (location.hash === "#" + route) showPage(routeFromHash());
  else location.hash = route;
  window.scrollTo(0, 0);
}

function routeFromHash() {
  const [page, ...rest] = location.hash.slice(1).split("/");
  if (!PAGES.includes(page)) return { page: "dashboard", sub: "" };
  let sub = "";
  if (page === "devices" && rest.length) {
    try { sub = decodeURIComponent(rest.join("/")); } catch (_) { sub = ""; }
  }
  return { page, sub };
}

function showPage({ page, sub }) {
  document.querySelectorAll(".page").forEach(p => p.classList.toggle("active", p.id === "page-" + page));
  PAGES.forEach(p => { const b = el("nav-" + p); if (b) b.classList.toggle("active", p === page); });
  state.page = page;
  state.deviceKey = sub;
  setCrumb(t(page === "attack" ? "attack_page_title" : "nav_" + page));
  onEnter(page);
}

// Puslapio antraštė („Įrenginiai“ arba „Įrenginiai / MacBook“).
export function setCrumb(text) {
  setText("crumb-page", text);
}

export function initTheme(onChange) {
  el("theme-btn")?.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
    document.documentElement.dataset.theme = next;
    localStorage.setItem("theme", next);
    paintThemeButton();
    applyTheme();
    onChange();
  });
  paintThemeButton();
}

function paintThemeButton() {
  const btn = el("theme-btn");
  if (!btn) return;
  const light = document.documentElement.dataset.theme === "light";
  const icon = btn.querySelector(".material-symbols-outlined");
  if (icon) icon.textContent = light ? "dark_mode" : "light_mode";
  btn.title = t(light ? "theme_dark" : "theme_light");
}

// Ctrl/Cmd+K — į paiešką; Esc uždaro atvirą dialogą, o paieškos lauke — išvalo paiešką.
export function initShortcuts(clearSearch) {
  document.addEventListener("keydown", e => {
    const search = el("search-input");
    const dialog = document.querySelector(".dlg-backdrop:not(.hidden)");
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      search?.focus();
    } else if (e.key === "Escape" && dialog) {
      dialog.classList.add("hidden");
    } else if (e.key === "Escape" && document.activeElement === search) {
      clearSearch();
    }
  });
}

export function setLive(connected) {
  liveConnected = connected;
  const box = el("live-status");
  if (!box) return;
  box.textContent = t(connected ? "live" : "reconnecting");
  box.classList.toggle("is-warn", !connected);
}

// Po kalbos perjungimo: rėmo užrašai, kurie nėra statiniai data-i18n.
export function refreshFrameLabels() {
  setCrumb(t(state.page === "attack" ? "attack_page_title" : "nav_" + state.page));
  setLive(liveConnected);
  paintThemeButton();
}

export function setNavCount(n) {
  const badge = el("nav-anomalies-count");
  if (!badge) return;
  badge.textContent = n > 0 ? String(n) : "";
  badge.title = n > 0 ? t("threats_hint") : "";
  badge.classList.toggle("hidden", !(n > 0));
}

export function showBanner(text, retry) {
  const box = el("app-banner");
  if (!box) return;
  box.className = "banner is-error";
  while (box.firstChild) box.removeChild(box.firstChild);
  const msg = document.createElement("span");
  msg.className = "flex-1";
  msg.textContent = text;
  const again = document.createElement("button");
  again.className = "btn";
  again.textContent = t("retry");
  again.addEventListener("click", () => { hideBanner(); retry(); });
  const close = document.createElement("button");
  close.className = "btn btn-icon";
  close.title = t("close");
  close.append(iconSpan("close"));
  close.addEventListener("click", hideBanner);
  box.append(iconSpan("error"), msg, again, close);
}

export function hideBanner() {
  el("app-banner")?.classList.add("hidden");
}

export function renderHealth() {
  const { overall, services } = state.health;
  const badgeEl = el("health-badge");
  if (!badgeEl) return;
  // Tai žurnalų rinkimo būklė, ne saugumo įvertinimas, todėl „Sistema veikia“, o ne „Saugi“.
  const level = ["ok", "warning", "critical"].includes(overall) ? overall : "unknown";
  badgeEl.textContent = t("health_" + level);
  badgeEl.className = `app-health is-${level}`;
  badgeEl.title = [t("health_title"),
                   ...(services || []).map(s => `${serviceLabel(s)}: ${serverText(s.message)}`)].join("\n");
}

function alertMatchesQuery(a, q) {
  const fields = [
    alertTitle(a.alert_type, a.title || ""),
    a.source_ip || "",
    a.source_host || "",
    a.severity || "",
    sevLabel(a.severity) || "",
    a.alert_type || "",
  ];
  return fields.some(f => f.toLowerCase().includes(q));
}

// Lentelėse rodomas sąrašas: 20 naujausių arba visi įkelti.
export function shownAlerts() {
  return state.showAllAlerts ? state.windowAlerts : state.alerts;
}

export function filteredAlerts(src = shownAlerts()) {
  const q = state.search;
  return q ? src.filter(a => alertMatchesQuery(a, q)) : src;
}

// Serveris rikiuoja pagal dabartinį įrašų skaičių; čia tvarka pastovi (šaltinis, tada vardas), kad žemėlapio
// mazgai ir lentelės eilutės nešokinėtų.
const DEVICE_SOURCE_ORDER = { self: 0, discovered: 1, registered: 2 };

export function visibleDevices(list = state.devices) {
  const shown = state.showOfflineDevices ? list : list.filter(d => d.online);
  const rank = d => DEVICE_SOURCE_ORDER[d.source] ?? 3;
  return [...shown].sort((a, b) => rank(a) - rank(b)
    || String(a.name || "").localeCompare(String(b.name || ""), state.lang)
    || String(a.hostname || "").localeCompare(String(b.hostname || "")));
}

export function filteredDevices() {
  const q = state.search;
  if (!q) return state.devices;
  return state.devices.filter(d =>
    [d.name, d.ip, d.hostname, d.os].some(f => String(f || "").toLowerCase().includes(q))
  );
}

// Daiktavardžio forma pagal skaičių: 1, 21 rezultatas; 2–9, 22–29 rezultatai; 0, 10–20 rezultatų.
function ltResultsWord(n) {
  const last2 = n % 100;
  const last = n % 10;
  if (last2 >= 11 && last2 <= 19) return "rezultatų";
  if (last === 1) return "rezultatas";
  if (last >= 2 && last <= 9) return "rezultatai";
  return "rezultatų";
}

export function updateSearchUI() {
  const clearBtn  = el("search-clear");
  const countEl   = el("search-count");
  const q         = state.search;

  if (clearBtn) clearBtn.classList.toggle("hidden", !q);

  if (!countEl) return;
  if (!q) {
    countEl.classList.add("hidden");
    return;
  }

  const count = state.page === "devices" ? visibleDevices(filteredDevices()).length : filteredAlerts().length;
  countEl.textContent = state.lang === "lt"
    ? `${count} ${ltResultsWord(count)}`
    : `${count} result${count === 1 ? "" : "s"}`;
  countEl.classList.remove("hidden");
}
