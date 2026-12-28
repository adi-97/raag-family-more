import { dayLabel, html, join } from "../lib.js";
import { dateText, monthText, speechCode, weekdayText } from "../languages.js";

export const tr = (text, vars) => window.__raagCtx.tr(text, vars);
const locale = () => speechCode(window.__raagCtx.lang);

export function clock(iso) {
  const [h, m] = String(iso).slice(11, 16).split(":").map(Number);
  return new Date(Date.UTC(2000, 0, 1, h, m)).toLocaleTimeString(locale(), { hour: "numeric", minute: "2-digit", timeZone: "UTC" });
}

export const HOME_ZONE = "Asia/Kolkata";
const ALIASES = { "Asia/Calcutta": HOME_ZONE };
export const viewerZone = () => {
  const zone = Intl.DateTimeFormat().resolvedOptions().timeZone || HOME_ZONE;
  return ALIASES[zone] ?? zone;
};
const ZONES = ["Asia/Kolkata", "Asia/Dubai", "Asia/Riyadh", "Asia/Qatar", "Asia/Kuwait", "Asia/Muscat", "Asia/Singapore", "Asia/Kuala_Lumpur", "Asia/Tokyo", "Europe/London", "Europe/Berlin", "Europe/Paris", "Europe/Dublin", "America/New_York", "America/Chicago", "America/Los_Angeles", "America/Toronto", "America/Vancouver", "Australia/Sydney", "Australia/Melbourne", "Pacific/Auckland", "Africa/Nairobi"];

export function localClock(iso, zone) {
  return new Date(iso).toLocaleTimeString(locale(), { hour: "numeric", minute: "2-digit", timeZone: zone });
}

export function dualClock(iso) {
  const zone = viewerZone();
  if (!iso || zone === HOME_ZONE) return clock(iso);
  const hers = clock(iso);
  const yours = localClock(iso, zone);
  return hers === yours ? hers : tr("{hers} her time · {yours} yours", { hers, yours });
}

export function zoneOptions(current) {
  const pick = current || HOME_ZONE;
  const list = [...new Set([...ZONES, viewerZone(), pick])];
  return join(list.map((z) => html`<option value="${z}" ${z === pick ? "selected" : ""}>${z.replace(/^.*\//, "").replaceAll("_", " ")} (${z})</option>`));
}

export function dayText(dateStr, todayStr) {
  const label = dayLabel(dateStr, todayStr);
  if (label === "Today") return tr("Today");
  if (label === "Tomorrow") return tr("Tomorrow");
  return dateText(new Date(`${dateStr}T12:00:00+05:30`), window.__raagCtx.lang);
}

export const weekdayName = (i) => weekdayText((i + 1) % 7, window.__raagCtx.lang);
export const monthName = (i) => monthText(i, window.__raagCtx.lang);

export function agoText(n) {
  if (n == null) return tr("no call logged yet");
  if (n === 0) return tr("today");
  if (n === 1) return tr("yesterday");
  return tr("{n} days ago", { n });
}

const WORDS = {
  scheduled: "scheduled",
  pending: "scheduled",
  planned: "call planned",
  delivered: "sent",
  done: "done",
  later: "later",
  declined: "said no",
  missed: "missed",
  skipped: "not sent",
  cancelled: "cancelled",
  queued: "dialling",
  in_progress: "on the call",
  completed: "answered",
  no_answer: "no answer",
  failed: "failed",
  unknown: "status unknown",
};

const TONE = { done: "ok", completed: "ok", delivered: "warn", planned: "warn", later: "warn", missed: "bad", declined: "bad", failed: "bad", no_answer: "bad", skipped: "mute", cancelled: "mute" };

export function chip(status, tones = TONE, words = WORDS) {
  return html`<span class="chip ${tones[status] ?? ""}">${tr(words[status] ?? String(status).replaceAll("_", " "))}</span>`;
}

export const empty = (text) => html`<p class="empty">${tr(text)}</p>`;

const PHONE_PATTERN = "\\+?[0-9][0-9 \\-]{6,18}";

export const phoneField = (value = "", required = false) =>
  html`<label class="field">${tr("Phone")}<input name="phone" type="tel" inputmode="tel" value="${value ?? ""}" placeholder="+91 98400 12345" pattern="${PHONE_PATTERN}" ${required ? "required" : ""}></label>`;

export const nameOf = (m) => m.form_of_address || m.name;

const BRIEF_TITLES = { evening_prep: "Plan for tomorrow", morning: "Morning summary", weekly: "Weekly summary", bedtime_story: "Bedtime story reminder" };
export const titleOf = (r) => (r.kind === "brief" ? tr(BRIEF_TITLES[r.title.split(":")[0]] ?? "Family summary") : window.__raagCtx.local(r.title));

export function memberOptions(members, selected) {
  return join(members.map((m) => html`<option value="${m.id}" ${m.id === selected ? "selected" : ""}>${nameOf(m)}</option>`));
}

export function deleteButton(ctx, key, label = "Delete") {
  return ctx.confirming === key
    ? html`<button class="btn sm danger-solid" data-action="delete" data-key="${key}">${tr("Sure? {action}", { action: tr(label) })}</button><button class="btn sm" data-action="cancel" data-key="${key}">${tr("Keep")}</button>`
    : html`<button class="btn sm danger" data-action="ask-delete" data-key="${key}">${tr(label)}</button>`;
}

export const isEditing = (ctx, key) => ctx.editing === key;

export function editActions(label = "Save") {
  return html`<div class="actions"><button class="btn primary sm">${tr(label)}</button><button type="button" class="btn sm" data-action="cancel">${tr("Cancel")}</button></div>`;
}

export const sharedActions = {
  edit(ctx, d) {
    ctx.editing = d.key;
    ctx.confirming = null;
    ctx.render();
  },
  "ask-delete"(ctx, d) {
    ctx.confirming = d.key;
    ctx.render();
  },
  cancel(ctx) {
    ctx.editing = null;
    ctx.confirming = null;
    ctx.render();
  },
};

export const paise = (rupeesValue) => (rupeesValue === "" || rupeesValue == null ? null : Math.round(Number(rupeesValue) * 100));
export const rupeesInput = (p) => (p == null ? "" : String(p / 100));
