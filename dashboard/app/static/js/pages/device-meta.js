// Įrenginių OS ir šaltinio užrašai, maršruto raktas ir pasirinkimo sąrašas (bendri keliems puslapiams).

import { state } from "../state.js";
import { t } from "../i18n.js";

// tutorial — prijungimo instrukcijos raktas (maršrutizatoriui instrukcijos nėra).
export const OS_META = {
  macos:   { icon: "laptop_mac",     label: () => t("dev_os_macos"),   tutorial: "macos" },
  windows: { icon: "laptop_windows", label: () => t("dev_os_windows"), tutorial: "windows" },
  linux:   { icon: "dns",            label: () => t("dev_os_linux"),   tutorial: "linux" },
  router:  { icon: "router",         label: () => t("dev_os_router") },
  server:  { icon: "dns",            label: () => t("dev_os_server"),  tutorial: "linux" },
  unknown: { icon: "devices_other",  label: () => t("dev_os_unknown") },
};

const SRC_LABEL = {
  self:       () => t("src_self"),
  registered: () => t("src_registered"),
  discovered: () => t("src_discovered"),
};

export function osLabel(d) {
  return (OS_META[d.os] || OS_META.unknown).label();
}

export function sourceLabel(d) {
  return (SRC_LABEL[d.source] || (() => d.source))();
}

// #devices/<raktas>: savo serveris — „self“ (tikras hostname URL'e nerodomas), kiti — hostname.
export function deviceKey(d) {
  return d.source === "self" ? "self" : d.hostname;
}

// Pasirinkimo sąrašas: „Visi įrenginiai“ (reikšmė "") ir žemėlapio įrenginiai. Grąžina likusį pasirinkimą:
// jei įrenginio `selected` sąraše nebėra, lieka „Visi įrenginiai“.
export function fillDeviceSelect(sel, selected) {
  sel.textContent = "";
  const optAll = document.createElement("option");
  optAll.value = "";
  optAll.textContent = t("dev_all");
  sel.appendChild(optAll);
  state.devices.forEach(d => {
    const o = document.createElement("option");
    o.value = d.hostname;
    o.textContent = d.ip ? `${d.name} (${d.ip})` : d.name;
    sel.appendChild(o);
  });
  sel.value = selected;
  if (sel.value !== selected) sel.value = "";
  return sel.value;
}
