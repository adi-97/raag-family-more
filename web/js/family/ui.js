import { dayLabel, html, join } from "../lib.js";
import { speechCode } from "../languages.js";

export const tr = (text, vars) => window.__raagCtx.tr(text, vars);
const locale = () => speechCode(window.__raagCtx.lang);

export function clock(iso) {
  const [h, m] = String(iso).slice(11, 16).split(":").map(Number);
  return new Date(Date.UTC(2000, 0, 1, h, m)).toLocaleTimeString(locale(), { hour: "numeric", minute: "2-digit", timeZone: "UTC" });
}

export function dayText(dateStr, todayStr) {
  const label = dayLabel(dateStr, todayStr);
  if (label === "Today") return tr("Today");
  if (label === "Tomorrow") return tr("Tomorrow");
  return new Date(`${dateStr}T12:00:00+05:30`).toLocaleDateString(locale(), { weekday: "short", day: "numeric", month: "short", timeZone: "Asia/Kolkata" });
}

export const weekdayName = (i) => new Date(Date.UTC(2000, 0, 3 + i)).toLocaleDateString(locale(), { weekday: "short", timeZone: "UTC" });
export const monthName = (i) => new Date(Date.UTC(2000, i, 1)).toLocaleDateString(locale(), { month: "short", timeZone: "UTC" });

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
};

const TONE = { done: "ok", completed: "ok", delivered: "warn", planned: "warn", later: "warn", missed: "bad", declined: "bad", failed: "bad", no_answer: "bad", skipped: "mute", cancelled: "mute" };

export function chip(status, tones = TONE, words = WORDS) {
  return html`<span class="chip ${tones[status] ?? ""}">${tr(words[status] ?? String(status).replaceAll("_", " "))}</span>`;
}

export const empty = (text) => html`<p class="empty">${tr(text)}</p>`;

export const nameOf = (m) => m.form_of_address || m.name;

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
