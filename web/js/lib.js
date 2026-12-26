export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
export const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ESCAPES[c]);

export const raw = (s) => ({ __html: s, toString: () => s });
const part = (v) => (v && v.__html !== undefined ? v.__html : Array.isArray(v) ? v.map(part).join("") : esc(v));

export function html(strings, ...values) {
  return raw(strings.reduce((out, s, i) => out + part(values[i - 1]) + s));
}
export const join = (items) => raw(items.map(part).join(""));

export const AUTH_TOKEN_KEY = "raagAuthToken";

function authHeaders() {
  const token = localStorage.getItem(AUTH_TOKEN_KEY);
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export async function blobUrl(path) {
  const res = await fetch(path, { headers: authHeaders() });
  if (!res.ok) throw new Error(res.statusText);
  return URL.createObjectURL(await res.blob());
}

export async function api(path, { method = "GET", body } = {}) {
  const headers = authHeaders();
  if (body) headers["Content-Type"] = "application/json";
  const res = await fetch(path, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail ?? detail; } catch (_) {}
    throw new Error(typeof detail === "string" ? detail : detail.map?.((d) => d.msg).join(", ") ?? "Something went wrong");
  }
  return res.status === 204 ? null : res.json();
}

export function toast(text) {
  let el = $("#toast");
  if (!el) {
    el = document.createElement("div");
    el.id = "toast";
    el.className = "toast";
    el.setAttribute("role", "status");
    document.body.append(el);
  }
  el.textContent = text;
  el.classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => el.classList.remove("show"), 2400);
}

const IST = "Asia/Kolkata";
export const istDate = (iso) => iso.slice(0, 10);

const IST_STAMP = new Intl.DateTimeFormat("en-IN", { timeZone: "Asia/Kolkata", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
export const istStamp = (iso) => IST_STAMP.format(new Date(iso));

export function time12(iso) {
  const [h, m] = iso.slice(11, 16).split(":").map(Number);
  return `${((h + 11) % 12) + 1}:${String(m).padStart(2, "0")} ${h >= 12 ? "pm" : "am"}`;
}

export function dayLabel(dateStr, todayStr) {
  if (todayStr && dateStr === todayStr) return "Today";
  if (todayStr && dateStr === addDays(todayStr, 1)) return "Tomorrow";
  return new Date(`${dateStr}T12:00:00+05:30`).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short", timeZone: IST });
}

function addDays(dateStr, n) {
  const d = new Date(`${dateStr}T12:00:00+05:30`);
  d.setTime(d.getTime() + n * 86400000);
  return d.toLocaleDateString("en-CA", { timeZone: IST });
}

export const rupees = (paise) => (paise == null ? "" : `₹${(paise / 100).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`);

export function daysAgo(n) {
  if (n == null) return "no call logged yet";
  if (n === 0) return "today";
  if (n === 1) return "yesterday";
  return `${n} days ago`;
}

export function wireMenus() {
  document.addEventListener("click", (ev) => {
    document.querySelectorAll("details.menu[open]").forEach((menu) => {
      if (!menu.contains(ev.target) || ev.target.closest(".menu-panel a, .menu-panel button:not(.theme-chip)")) menu.open = false;
    });
  });
}

export const fill = (text, values) => Object.entries(values).reduce((out, [k, v]) => out.replaceAll(`{${k}}`, v ?? ""), text);

export const named = (value, names) => (typeof value === "string" ? fill(value, names) : Object.fromEntries(Object.entries(value).map(([k, v]) => [k, fill(v, names)])));
