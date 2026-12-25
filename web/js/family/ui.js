import { html, join } from "../lib.js";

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
  return html`<span class="chip ${tones[status] ?? ""}">${words[status] ?? String(status).replaceAll("_", " ")}</span>`;
}

export const empty = (text) => html`<p class="empty">${text}</p>`;

export const nameOf = (m) => m.form_of_address || m.name;

export function memberOptions(members, selected) {
  return join(members.map((m) => html`<option value="${m.id}" ${m.id === selected ? "selected" : ""}>${nameOf(m)}</option>`));
}

export function deleteButton(ctx, key, label = "Delete") {
  return ctx.confirming === key
    ? html`<button class="btn sm danger-solid" data-action="delete" data-key="${key}">Sure? ${label}</button><button class="btn sm" data-action="cancel" data-key="${key}">Keep</button>`
    : html`<button class="btn sm danger" data-action="ask-delete" data-key="${key}">${label}</button>`;
}

export const isEditing = (ctx, key) => ctx.editing === key;

export function editActions(label = "Save") {
  return html`<div class="actions"><button class="btn primary sm">${label}</button><button type="button" class="btn sm" data-action="cancel">Cancel</button></div>`;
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
