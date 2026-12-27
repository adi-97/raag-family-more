import { html, istStamp, join } from "../lib.js";
import { canHear, hear } from "../talk.js";
import { chip, empty } from "./ui.js";
import { nudge, nudgeActions } from "./nudge.js";
import { dayGroups, foldedRows, openSection, sectionActions, sectionTabs } from "./sections.js";

const REFRESH_MS = 10000;
const SLIPS = 8;
const FEED_LIMIT = 100;
const PAGE = "activity";
const PER_GROUP = 3;
const GROUPS = [
  { id: "messages", icon: "💌", label: "Messages", kinds: ["message", "question", "answer"] },
  { id: "alerts", icon: "🔔", label: "Alerts", kinds: ["alert"] },
  { id: "calls", icon: "📞", label: "Calls", kinds: ["call", "conversation"] },
  { id: "kids", icon: "🧒", label: "Kids", kinds: ["kid", "kid_note"] },
  { id: "stories", icon: "📖", label: "Stories", kinds: ["story"] },
  { id: "updates", icon: "🛒", label: "Needs & updates" },
];
const GROUPED = new Set(GROUPS.flatMap((g) => g.kinds ?? []));
const TONE = { saved: "ok", private: "warn", escalated: "bad", ignored: "mute", open: "warn", handled: "ok", urgent: "bad", action: "warn", info: "mute", real: "ok", completed: "ok", failed: "bad", no_answer: "bad" };
const ICON = { intake: "🎙️", need: "🛒", expense: "💰", alert: "🔔", message: "💌", story: "📖", call: "📞", conversation: "☎️", kid_note: "✏️", kid: "🧒", question: "❓", answer: "💬" };
let cache = null;
let loadedAt = 0;

const PURPOSE = { reminders: "Medicine reminder call", consent: "Consent call", practice: "Practice call", order_confirm: "Order confirmation", shop_order: "Shop order", order_update: "Order update", delivery_followup: "Delivery follow-up" };

function words(ctx) {
  return { saved: ctx.tr("saved"), private: ctx.tr("private"), escalated: ctx.tr("escalated"), ignored: ctx.tr("ignored"), real: "real call", handled: ctx.tr("handled"), declined: ctx.tr("declined"), action: "needs action", in_progress: "calling" };
}

function said(ctx, item) {
  if (item.kind === "call") return ctx.tr(PURPOSE[item.text.replaceAll(" ", "_")] ?? item.text);
  const talk = item.kind === "conversation" && /^call with (.+)$/.exec(item.text);
  return talk ? ctx.tr("Call with {name}", { name: talk[1] }) : item.text;
}

function row(ctx, item) {
  return html`
    <li class="row act">
      <div class="main">
        <span aria-hidden="true">${ICON[item.kind] ?? "•"}</span> <strong>${item.who ?? ""}</strong> <small class="when">${istStamp(item.at)}</small>
        <span class="text">${said(ctx, item)}</span>
        ${item.translated_text ? html`<small>${item.translated_text}</small>` : ""}
      </div>
      <div class="side">${item.badge ? chip(item.badge, TONE, words(ctx)) : ""}</div>
    </li>`;
}

function groupsOf(feed) {
  return GROUPS.map((g) => {
    const items = feed.filter((i) => (g.kinds ? g.kinds.includes(i.kind) : !GROUPED.has(i.kind)));
    return { ...g, items, count: items.length };
  }).filter((g) => g.count);
}

function overview(ctx, groups) {
  return html`<div class="group-grid">${join(groups.map((g) => html`
    <section class="card section"><h2>${g.icon} ${ctx.tr(g.label)} <small>${g.count}</small></h2>${foldedRows(ctx, PAGE, g.id, g.items, (i) => row(ctx, i), PER_GROUP)}</section>`))}</div>`;
}

function feedView(ctx, feed) {
  if (!feed.length) return html`<div class="card">${empty(ctx.tr("Nothing yet"))}</div>`;
  const groups = groupsOf(feed);
  const sections = [{ id: "overview", icon: "🗂️", label: "At a glance" }, ...groups];
  const open = openSection(ctx, PAGE, sections);
  return html`${sectionTabs(ctx, PAGE, sections)}
    ${open.items ? html`<div class="card">${dayGroups(ctx, open.items, (i) => i.at, (i) => row(ctx, i))}</div>` : overview(ctx, groups)}`;
}

function slips(rows) {
  if (!rows.length) return "";
  return html`<div class="strip" aria-label="Sarvam">${join(rows.slice(0, SLIPS).map((r) => html`<span class="chip ${r.ok ? "" : "bad"}">${r.model} · ${r.op} · ${r.ms}ms</span>`))}</div>`;
}

function sendUpdate(ctx, text) {
  const me = ctx.owner();
  if (!me || !text.trim()) return;
  loadedAt = 0;
  return ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/members/${me.id}/intake`, { method: "POST", body: { text: text.trim(), language: ctx.lang } }), null);
}

export default {
  id: "activity",
  label: "Family activity",
  async load(ctx) {
    if (cache?.familyId === ctx.familyId && Date.now() - loadedAt < REFRESH_MS) return cache.data;
    const [feed, recent] = await Promise.all([
      ctx.api(`/v1/families/${ctx.familyId}/activity?limit=${FEED_LIMIT}`).catch(() => []),
      ctx.api(`/v1/families/${ctx.familyId}/sarvam/recent`).catch(() => []),
    ]);
    cache = { familyId: ctx.familyId, data: { feed, recent } };
    loadedAt = Date.now();
    return cache.data;
  },
  render(ctx) {
    const { feed, recent } = ctx.extra.activity;
    return html`
      <div class="grid">
        ${join(ctx.members("elder").map((e) => nudge(ctx, e)))}
        <div class="card">
          <form class="update" data-form="update">
            <input name="text" placeholder="${ctx.say(ctx.tr("Bought {elder}'s tablets for ₹240, calling her now"))}" aria-label="${ctx.say(ctx.tr("Bought {elder}'s tablets for ₹240, calling her now"))}" autocomplete="off">
            ${canHear() ? html`<button type="button" class="btn" data-action="mic">🎙️ ${ctx.tr("Speak")}</button>` : ""}
            <button class="btn primary">${ctx.tr("Send")}</button>
          </form>
        </div>
        ${feedView(ctx, feed)}
        <div class="card"><h2>${ctx.tr("Sarvam at work")}</h2>${slips(recent)}</div>
      </div>`;
  },
  forms: {
    update: (ctx, data) => sendUpdate(ctx, String(data.get("text") ?? "")),
  },
  actions: {
    ...nudgeActions,
    ...sectionActions,
    async mic(ctx, d, button) {
      const me = ctx.owner();
      if (!me) return;
      const label = button.textContent;
      button.textContent = `🎙️ ${ctx.tr("Listening…")}`;
      button.classList.add("busy");
      const text = await hear(ctx.lang, `/v1/families/${ctx.familyId}/members/${me.id}/hear`).catch(() => null);
      button.textContent = label;
      button.classList.remove("busy");
      if (!text) return ctx.toast(ctx.tr("Couldn't hear that. Try again."));
      sendUpdate(ctx, text);
    },
  },
};
