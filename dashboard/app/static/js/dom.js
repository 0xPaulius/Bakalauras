// Maži DOM pagalbininkai (be importų, kad moduliai nesudarytų ciklų).

export function el(id) { return document.getElementById(id); }

export function setText(id, val) {
  const e = el(id);
  if (e) e.textContent = val;
}

// Piktograma: jos vardas („close“, „delete“) yra šrifto ženklas, todėl ekrano skaitytuvas jo neskaito.
export function iconSpan(name, className = "") {
  const span = document.createElement("span");
  span.className = `material-symbols-outlined ${className}`.trim();
  span.setAttribute("aria-hidden", "true");
  span.textContent = name;
  return span;
}

// Viena eilutė per visus stulpelius, kai lentelėje nėra įrašų.
export function emptyRow(tbody, cols, text) {
  const tr = document.createElement("tr");
  const td = document.createElement("td");
  td.colSpan = cols;
  td.className = "empty";
  td.textContent = text;
  tr.appendChild(td);
  tbody.appendChild(tr);
}

// Dialogas: parodomas, fokusas — į pirmą matomą laukelį, o jei jo nėra — į pirmą mygtuką.
export function openDialog(id) {
  const d = el(id);
  if (!d) return;
  d.classList.remove("hidden");
  const items = [...d.querySelectorAll("input, select, textarea, button")]
    .filter(x => !x.disabled && x.getClientRects().length);
  (items.find(x => x.tagName !== "BUTTON") || items[0])?.focus();
}

export function closeDialog(id) {
  el(id)?.classList.add("hidden");
}

// Dialogą uždaro jo [data-close] mygtukai ir paspaudimas šalia lango (Esc — shell.js).
export function initDialog(id) {
  const dialog = el(id);
  dialog?.addEventListener("click", e => { if (e.target === dialog) closeDialog(id); });
  document.querySelectorAll(`[data-close="${id}"]`).forEach(btn =>
    btn.addEventListener("click", () => closeDialog(id)));
}
