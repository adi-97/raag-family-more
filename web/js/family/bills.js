import { html, join, rupees } from "../lib.js";
import { CUSTOM, catalog, payTarget, safeUrl } from "./apps.js";
import { handOff, registerHandoff } from "./handoff.js";
import { shortDate } from "./schedule.js";
import { canHear, hear, speak } from "../talk.js";
import { chip, deleteButton, editActions, empty, isEditing, memberOptions, paise, rupeesInput, sharedActions } from "./ui.js";

export const CATEGORIES = [
  ["electricity", "⚡", "Electricity"], ["water", "💧", "Water"], ["gas", "🔥", "Cooking gas"], ["internet", "🌐", "Internet"],
  ["phone", "📱", "Phone"], ["rent", "🏠", "Rent"], ["maintenance", "🧰", "Maintenance"], ["property_tax", "🏛️", "Property tax"],
  ["insurance", "🛡️", "Insurance"], ["other", "🧾", "Other"],
];
const ICON = Object.fromEntries(CATEGORIES.map(([k, i]) => [k, i]));
const FREQUENCIES = [["monthly", "Every month"], ["every_2_months", "Every 2 months"], ["quarterly", "Every 3 months"], ["yearly", "Every year"]];
const FREQ_LABEL = Object.fromEntries(FREQUENCIES);
const STATUS_TONE = { overdue: "bad", due_soon: "warn", upcoming: "", paid: "ok" };

const insight = { index: 0, answer: null, lang: null, ctx: null };
const voice = (ctx) => `/v1/families/${ctx.familyId}/members/${ctx.owner()?.id}/speak`;
const itemsOf = (ctx) => ctx.extra.bills?.insights ?? [];

async function loadInsights(ctx) {
  const res = await ctx.api(`/v1/families/${ctx.familyId}/bills/insights?language=${encodeURIComponent(ctx.lang)}`).catch(() => ({ items: [] }));
  return { items: res.items ?? [], lang: ctx.lang };
}

function step(ctx, delta) {
  const n = itemsOf(ctx).length;
  if (!n) return;
  insight.index = (insight.index + delta + n) % n;
  insight.answer = null;
  ctx.render();
}

function insightsCard(ctx) {
  const items = itemsOf(ctx);
  if (!items.length) return "";
  const i = Math.min(insight.index, items.length - 1);
  const item = items[i];
  return html`
    <div class="card section insights" data-insights>
      <h2>💡 ${ctx.tr("Bill insights")} <small>${ctx.tr("{n} of {total}", { n: i + 1, total: items.length })}</small></h2>
      <div class="row insight ${item.tone}" aria-live="polite">
        <span class="bill-icon" style="font-size:2.4rem">${item.icon}</span>
        <div class="main"><strong style="font-size:1.25rem;line-height:1.4">${item.spoken}</strong></div>
      </div>
      <div class="actions">
        <button class="btn" style="min-width:8rem;min-height:3rem" data-action="insight-prev">◀ ${ctx.tr("Previous")}</button>
        <button class="btn primary" style="min-height:3rem" data-action="insight-say">🔊 ${ctx.tr("Explain")}</button>
        <button class="btn" style="min-width:8rem;min-height:3rem" data-action="insight-next">${ctx.tr("Next")} ▶</button>
      </div>
      <form class="update" data-form="ask">
        <input name="question" placeholder="${ctx.tr("Ask about the bills")}" aria-label="${ctx.tr("Ask about the bills")}" autocomplete="off">
        ${canHear() ? html`<button type="button" class="btn" data-action="insight-mic">🎙️</button>` : ""}
        <button class="btn primary">${ctx.tr("Ask")}</button>
      </form>
      ${insight.answer ? html`<p class="insight-answer"><strong>${insight.answer}</strong></p>` : ""}
    </div>`;
}

async function askBills(ctx, question) {
  const text = String(question ?? "").trim();
  if (!text) return;
  const res = await ctx.api(url(ctx, "/ask"), { method: "POST", body: { question: text, language: ctx.lang } }).catch(() => null);
  insight.answer = res?.answer ?? ctx.tr("Sorry, I don't know that. Try asking about what is overdue, the total, or when a bill is due.");
  ctx.render();
  speak(insight.answer, ctx.lang, voice(ctx));
}

document.addEventListener("keydown", (ev) => {
  const ctx = insight.ctx;
  if (!ctx || ctx.tab?.id !== "bills" || /^(INPUT|SELECT|TEXTAREA)$/.test(ev.target.tagName)) return;
  if (ev.key === "ArrowLeft") step(ctx, -1);
  if (ev.key === "ArrowRight") step(ctx, 1);
});

const url = (ctx, path = "") => `/v1/families/${ctx.familyId}/bills${path}`;
const month = (ctx) => ctx.todayIst().slice(0, 7);

function dueWords(ctx, b) {
  if (b.days_left < 0) return ctx.tr(b.days_left === -1 ? "{n} day overdue" : "{n} days overdue", { n: -b.days_left });
  if (b.days_left === 0) return ctx.tr("due today");
  if (b.days_left === 1) return ctx.tr("due tomorrow");
  return ctx.tr("due in {n} days", { n: b.days_left });
}

function fields(ctx, b = {}) {
  const home = b.home_member_id ?? ctx.members("elder")[0]?.id;
  return html`
    <label class="field">${ctx.tr("Bill")}<input name="name" value="${b.name ?? ""}" placeholder="${ctx.tr("Electricity")}" required></label>
    <label class="field">${ctx.tr("Type")}<select name="category">${join(CATEGORIES.map(([k, i, label]) => html`<option value="${k}" ${k === b.category ? "selected" : ""}>${i} ${ctx.tr(label)}</option>`))}</select></label>
    <label class="field">${ctx.tr("Provider")}<input name="provider" value="${b.provider ?? ""}" placeholder="${ctx.tr("optional")}"></label>
    <label class="field">${ctx.tr("Usual amount ₹")}<input name="amount" type="number" min="0" value="${rupeesInput(b.amount_paise)}" placeholder="${ctx.tr("optional")}"></label>
    <label class="field">${ctx.tr("Repeats")}<select name="frequency">${join(FREQUENCIES.map(([k, label]) => html`<option value="${k}" ${k === (b.frequency ?? "monthly") ? "selected" : ""}>${ctx.tr(label)}</option>`))}</select></label>
    <label class="field">${ctx.tr("Next due")}<input name="next_due" type="date" value="${b.next_due ?? ctx.todayIst()}" required></label>
    <label class="field">${ctx.tr("Whose home")}<select name="home">${memberOptions(ctx.members("elder", "me", "adult"), home)}</select></label>
    <label class="field">${ctx.tr("Who pays")}<select name="payer">${memberOptions(ctx.members("me", "adult"), b.payer_id ?? ctx.owner()?.id)}</select></label>
    <label class="field">${ctx.tr("Remind days before")}<input name="remind" type="number" min="0" max="15" value="${b.remind_days_before ?? 2}"></label>
    <label class="field">${ctx.tr("Pay with")}<select name="pay_app"><option value="">${ctx.tr("Family's first choice (Apps)")}</option>${join(catalog(ctx).map((a) => html`<option value="${a.key}" ${a.key === b.pay_app ? "selected" : ""}>${a.label}</option>`))}<option value="${CUSTOM}" ${b.pay_url && !b.pay_app ? "selected" : ""}>${ctx.tr("Other website")}</option></select></label>
    <label class="field full">${ctx.tr("Payment link")}<input name="pay_url" type="url" value="${b.pay_url ?? ""}" placeholder="${ctx.tr("https://… (optional, e.g. your electricity board's pay page)")}"></label>`;
}

function readFields(f) {
  return {
    name: f.get("name"),
    category: f.get("category"),
    provider: f.get("provider") || null,
    amount_paise: paise(f.get("amount")),
    frequency: f.get("frequency"),
    next_due: f.get("next_due"),
    home_member_id: Number(f.get("home")),
    payer_id: Number(f.get("payer")),
    remind_days_before: Number(f.get("remind")),
    pay_app: f.get("pay_app") && f.get("pay_app") !== CUSTOM ? f.get("pay_app") : null,
    pay_url: safeUrl(String(f.get("pay_url") || "").trim()),
  };
}

function billRow(ctx, b) {
  const key = `bill:${b.id}`;
  if (isEditing(ctx, key)) return html`<li class="row editing"><form class="form" data-form="edit" data-id="${b.id}">${fields(ctx, b)}${editActions()}</form></li>`;
  const paying = isEditing(ctx, `pay:${b.id}`);
  return html`
    <li class="row bill ${b.status}">
      <span class="bill-icon">${ICON[b.category] ?? "🧾"}</span>
      <div class="main"><strong>${b.name}${b.amount_paise != null ? ` · ${rupees(b.amount_paise)}` : ""}</strong>
        <small>${shortDate(b.next_due)} · ${dueWords(ctx, b)} · ${FREQ_LABEL[b.frequency] ? ctx.tr(FREQ_LABEL[b.frequency]) : b.frequency}${b.provider ? ` · ${b.provider}` : ""}</small>
        <small>${ctx.tr("{name} pays", { name: ctx.memberName(b.payer_id) })}${b.last_paid_on ? ` · ${ctx.tr("last paid {date}", { date: shortDate(b.last_paid_on) })}${b.last_paid_paise != null ? ` (${rupees(b.last_paid_paise)})` : ""}` : ""}</small>
        ${paying ? html`<form class="pay" data-form="pay" data-id="${b.id}">
          <label class="field">${ctx.tr("Paid ₹")}<input name="amount" type="number" min="1" value="${rupeesInput(b.amount_paise)}" required></label>
          <label class="field">${ctx.tr("By")}<select name="by">${memberOptions(ctx.members("me", "adult"), b.payer_id)}</select></label>
          <button class="btn ok sm">${ctx.tr("Save payment")}</button><button type="button" class="btn sm" data-action="cancel">${ctx.tr("Cancel")}</button>
        </form>` : ""}</div>
      <div class="side wrap">
        ${b.paid_recently ? chip("paid", STATUS_TONE, { paid: ctx.tr("paid ✓") }) : chip(b.status, STATUS_TONE, { overdue: ctx.tr("overdue"), due_soon: ctx.tr("due soon"), upcoming: ctx.tr("upcoming") })}
        ${paying ? "" : html`${b.paid_for_cycle ? "" : html`<button class="btn primary sm" data-action="pay-now" data-id="${b.id}" title="${ctx.tr("Opens {app} in a new tab", { app: payTarget(ctx, b).label })}">${ctx.tr("Pay now")} · ${payTarget(ctx, b).label} ↗</button><button class="btn ok sm" data-action="edit" data-key="pay:${b.id}">${ctx.tr("Mark paid")}</button>`}${b.can_undo ? html`<button class="btn sm" data-action="undo-paid" data-id="${b.id}">${ctx.tr("Undo payment")}</button>` : ""}`}
        <button class="btn sm" data-action="edit" data-key="${key}">${ctx.tr("Edit")}</button>
        ${deleteButton(ctx, key, ctx.tr("Delete"))}
      </div>
    </li>`;
}

function payments(ctx, expenses) {
  const rows = (expenses.expenses ?? expenses.items ?? []).filter((e) => e.category === "bills");
  if (!rows.length) return empty(ctx.tr("No bills paid this month yet."));
  return html`<ul class="rows compact">${join(rows.map((e) => html`<li class="row"><div class="main"><strong>${rupees(e.amount_paise)} · ${e.note ?? ctx.tr("Bill")}</strong><small>${ctx.memberName(e.member_id)} · ${e.at_ist ? shortDate(e.at_ist) : ""}</small></div></li>`))}</ul>`;
}

export default {
  id: "bills",
  label: "House bills",
  badge: (ctx) => ctx.extra.bills?.bills?.filter((b) => b.status === "overdue" && !b.paid_recently).length ?? 0,
  async load(ctx) {
    const [bills, expenses, ins] = await Promise.all([
      ctx.api(url(ctx)),
      ctx.api(`/v1/families/${ctx.familyId}/expenses?month=${month(ctx)}`).catch(() => ({})),
      loadInsights(ctx),
    ]);
    return { ...bills, expenses, insights: ins.items, insightsLang: ins.lang };
  },
  render(ctx) {
    const data = ctx.extra.bills ?? {};
    const bills = data.bills ?? [];
    insight.ctx = ctx;
    if (data.insights && data.insightsLang !== ctx.lang && insight.lang !== ctx.lang) {
      insight.lang = ctx.lang;
      loadInsights(ctx).then((r) => {
        data.insights = r.items;
        data.insightsLang = r.lang;
        ctx.render();
      });
    }
    return html`
      <div class="cols">
        <div class="grid">
          ${insightsCard(ctx)}
          <div class="card section"><h2>🏠 ${ctx.tr("All house bills")} <small>${bills.length}</small></h2>
            ${bills.length ? html`<ul class="rows">${join(bills.map((b) => billRow(ctx, b)))}</ul>` : empty(ctx.tr("No bills yet. Add electricity, water, gas and internet so nobody misses a due date."))}
          </div>
        </div>
        <div class="grid sticky">
          <div class="card"><h2>${ctx.tr("Add a bill")}</h2><form class="form" data-form="add">${fields(ctx)}<div class="actions"><button class="btn primary">${ctx.tr("Add bill")}</button><small class="muted">${ctx.tr("The payer gets a reminder before each due date.")}</small></div></form></div>
          <div class="card"><h2>${ctx.tr("Paid this month")}</h2>${payments(ctx, data.expenses ?? {})}</div>
        </div>
      </div>`;
  },
  actions: {
    ...sharedActions,
    "insight-prev": (ctx) => step(ctx, -1),
    "insight-next": (ctx) => step(ctx, 1),
    "insight-say"(ctx) {
      const item = itemsOf(ctx)[Math.min(insight.index, itemsOf(ctx).length - 1)];
      return item && speak(item.spoken, ctx.lang, voice(ctx));
    },
    async "insight-mic"(ctx, d, button) {
      if (!ctx.owner()) return;
      button.classList.add("busy");
      const text = await hear(ctx.lang, `/v1/families/${ctx.familyId}/members/${ctx.owner().id}/hear`).catch(() => null);
      button.classList.remove("busy");
      if (!text) return ctx.toast(ctx.tr("Couldn't hear that. Try again."));
      return askBills(ctx, text);
    },
    "pay-now"(ctx, d) {
      const bill = ctx.extra.bills.bills.find((b) => b.id === Number(d.id));
      handOff({ type: "bill", id: bill.id, name: bill.name, amount_paise: bill.amount_paise, payer_id: bill.payer_id }, payTarget(ctx, bill).url);
    },
    "undo-paid"(ctx, d, b) {
      ctx.run(() => ctx.api(url(ctx, `/${d.id}/undo-paid`), { method: "POST" }), ctx.tr("Payment undone. The due date is back."), b);
    },
    delete(ctx, d, b) {
      ctx.confirming = null;
      ctx.run(() => ctx.api(url(ctx, `/${d.key.split(":")[1]}`), { method: "DELETE" }), ctx.tr("Bill removed."), b);
    },
  },
  forms: {
    ask(ctx, f, form) {
      form.reset();
      return askBills(ctx, f.get("question"));
    },
    add(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(url(ctx), { method: "POST", body: readFields(f) });
        form.reset();
      }, ctx.tr("Bill added. Reminders are set."));
    },
    edit(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(url(ctx, `/${form.dataset.id}`), { method: "PATCH", body: readFields(f) });
        ctx.editing = null;
      }, ctx.tr("Bill updated."));
    },
    pay(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(url(ctx, `/${form.dataset.id}/paid`), { method: "POST", body: { member_id: Number(f.get("by")), amount_paise: paise(f.get("amount")) } });
        ctx.editing = null;
      }, ctx.tr("Payment saved. Next due date moved on."));
    },
  },
};

registerHandoff("bill", {
  question: (b, ctx) => ctx.tr("Did you pay the {name} bill?", { name: b.name }),
  fields: (b, ctx) => html`
    <label class="field">${ctx.tr("Amount paid ₹")}<input name="amount" type="number" min="1" value="${rupeesInput(b.amount_paise)}" required></label>
    <label class="field">${ctx.tr("Paid by")}<select name="by">${memberOptions(ctx.members("me", "adult"), b.payer_id)}</select></label>`,
  yes: "Yes, paid",
  done: "Payment saved. Next due date moved on.",
  confirm: (ctx, b, f) => ctx.api(`/v1/families/${ctx.familyId}/bills/${b.id}/paid`, { method: "POST", body: { member_id: Number(f.get("by")), amount_paise: paise(f.get("amount")) } }),
});
