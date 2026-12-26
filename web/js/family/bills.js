import { html, join, rupees } from "../lib.js";
import { CUSTOM, catalog, payTarget, safeUrl } from "./apps.js";
import { handOff, registerHandoff } from "./handoff.js";
import { shortDate } from "./schedule.js";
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
        ${paying ? "" : html`<button class="btn primary sm" data-action="pay-now" data-id="${b.id}" title="${ctx.tr("Opens {app} in a new tab", { app: payTarget(ctx, b).label })}">${ctx.tr("Pay now")} · ${payTarget(ctx, b).label} ↗</button><button class="btn ok sm" data-action="edit" data-key="pay:${b.id}">${ctx.tr("Mark paid")}</button>`}
        <button class="btn sm" data-action="edit" data-key="${key}">${ctx.tr("Edit")}</button>
        ${deleteButton(ctx, key, ctx.tr("Delete"))}
      </div>
    </li>`;
}

function payments(ctx, expenses) {
  const rows = (expenses.expenses ?? expenses.items ?? []).filter((e) => e.category === "bills");
  if (!rows.length) return empty(ctx.tr("No bills paid this month yet."));
  return html`<ul class="rows compact">${join(rows.map((e) => html`<li class="row"><div class="main"><strong>${rupees(e.amount_paise)} · ${e.note ?? ctx.tr("Bill")}</strong><small>${ctx.memberName(e.member_id)} · ${e.at_ist?.slice(0, 10)}</small></div></li>`))}</ul>`;
}

export default {
  id: "bills",
  label: "House bills",
  badge: (ctx) => ctx.extra.bills?.bills?.filter((b) => b.status === "overdue" && !b.paid_recently).length ?? 0,
  async load(ctx) {
    const [bills, expenses] = await Promise.all([
      ctx.api(url(ctx)),
      ctx.api(`/v1/families/${ctx.familyId}/expenses?month=${month(ctx)}`).catch(() => ({})),
    ]);
    return { ...bills, expenses };
  },
  render(ctx) {
    const data = ctx.extra.bills ?? {};
    const bills = data.bills ?? [];
    const next = bills.find((b) => !b.paid_recently);
    const paidThisMonth = (data.expenses?.expenses ?? data.expenses?.items ?? []).filter((e) => e.category === "bills").reduce((s, e) => s + e.amount_paise, 0);
    return html`
      <div class="cols">
        <div class="grid">
          <div class="card"><div class="stats">
            <div class="stat"><div class="v">${rupees(data.month_total_paise ?? 0)}</div><div class="k">${ctx.tr("Bills a month, on average")}</div></div>
            <div class="stat"><div class="v">${data.due_soon_count ?? 0}</div><div class="k">${ctx.tr("Due soon or overdue")}</div></div>
            <div class="stat"><div class="v">${rupees(paidThisMonth)}</div><div class="k">${ctx.tr("Paid this month")}</div></div>
            <div class="stat"><div class="v">${next ? shortDate(next.next_due) : "—"}</div><div class="k">${next ? ctx.tr("Next: {name}", { name: next.name }) : ctx.tr("Nothing due")}</div></div>
          </div></div>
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
    "pay-now"(ctx, d) {
      const bill = ctx.extra.bills.bills.find((b) => b.id === Number(d.id));
      handOff({ type: "bill", id: bill.id, name: bill.name, amount_paise: bill.amount_paise, payer_id: bill.payer_id }, payTarget(ctx, bill).url);
    },
    delete(ctx, d, b) {
      ctx.confirming = null;
      ctx.run(() => ctx.api(url(ctx, `/${d.key.split(":")[1]}`), { method: "DELETE" }), ctx.tr("Bill removed."), b);
    },
  },
  forms: {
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
