// Sesijos žetonas, užklausos į API ir tiesioginių atnaujinimų jungtis.

import { state } from "./state.js";

function endSession() {
  sessionStorage.removeItem("auth_token");
  sessionStorage.removeItem("auth_user");
  window.location.replace("/login");
}

// Užklausa su sesijos žetonu; 401 (sesija nebegalioja) grąžina į prisijungimo puslapį.
async function request(url, options = {}) {
  const token = sessionStorage.getItem("auth_token");
  const auth = token ? { Authorization: `Bearer ${token}` } : {};
  const r = await fetch(url, { ...options, headers: { ...auth, ...options.headers } });
  if (r.status === 401) {
    endSession();
    throw new Error("HTTP 401");
  }
  return r;
}

export async function fetchJSON(url) {
  const r = await request(url);
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

// Klaidos atveju meta Error su serverio `detail`.
export async function apiSend(url, method = "POST", body = null) {
  const r = await request(url, {
    method,
    headers: body !== null ? { "Content-Type": "application/json" } : {},
    body: body !== null ? JSON.stringify(body) : undefined,
  });
  let data = null;
  try { data = await r.json(); } catch (_) { /* tuščias atsakymas */ }
  if (!r.ok) {
    const detail = (data && data.detail) ? data.detail : `HTTP ${r.status}`;
    throw new Error(detail);
  }
  return data;
}

export function logout() {
  if (state.stream) { state.stream.close(); state.stream = null; }
  endSession();
}

export function requireAuth() {
  if (!sessionStorage.getItem("auth_token")) {
    window.location.replace("/login");
    return false;
  }
  return true;
}

// EventSource automatiškai kartotų panaudotą URL. Kiekvienai jungčiai imame naują raktą.
export function openStream(handlers, setLive) {
  if (state.stream) state.stream.close();
  let es, timer, closed = false;
  state.stream = {
    close() {
      closed = true;
      clearTimeout(timer);
      es?.close();
    },
  };

  function retry() {
    es?.close();
    if (closed) return;
    setLive(false);
    clearTimeout(timer);
    timer = setTimeout(connect, 3000);
  }

  async function connect() {
    if (closed || !sessionStorage.getItem("auth_token")) return;
    try {
      const { ticket } = await apiSend("/api/stream/ticket");
      if (closed || !sessionStorage.getItem("auth_token")) return;
      es = new EventSource("/api/stream?ticket=" + encodeURIComponent(ticket));
      es.onopen = () => setLive(true);
      es.onerror = retry;
      for (const [name, fn] of Object.entries(handlers)) {
        es.addEventListener(name, e => {
          try { fn(JSON.parse(e.data)); } catch (err) { console.error("Live event:", name, err); }
        });
      }
    } catch {
      retry();
    }
  }

  connect();
}
