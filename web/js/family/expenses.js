import { html, join, rupees } from "../lib.js";
import { empty } from "./ui.js";
import { shortDate } from "./schedule.js";

const month = (ctx) => ctx.todayIst().slice(0, 7);

function byCategory(ctx, data) {
  const rows = Object.entries(data.by_category ?? {}).sort((a, b) => b[1] - a[1]);
  if (!rows.length) return empty(ctx.tr("Nothing spent this month yet."));
  const max = rows[0][1] || 1;
  return html`<div class="bars">${join(rows.map(([k, v]) => html`<div class="bar"><span>${ctx.tr(k || "other")}</span><div class="track"><div class="fill" style="width:${Math.round((v / max) * 100)}%"></div></div><span class="amt">${rupees(v)}</span></div>`))}</div>`;
}

function list(ctx, data) {
  const rows = data.expenses ?? data.items ?? [];
  if (!rows.length) return empty(ctx.tr("No expenses logged. {elder} can mention them on her evening check-in."));
  return html`<ul class="rows">${join(rows.map((e) => html`<li class="row"><div class="main"><strong>${rupees(e.amount_paise)}</strong> · ${ctx.tr(e.category || "other")}<small>${ctx.memberName(e.member_id)}${e.note ? ` · ${e.note}` : ""}${e.at_ist ? ` · ${shortDate(e.at_ist)}` : ""}${e.source ? ` · ${e.source}` : ""}</small></div></li>`))}</ul>`;
}

export default {
  id: "expenses",
  label: "Expenses",
  load: (ctx) => ctx.api(`/v1/families/${ctx.familyId}/expenses?month=${month(ctx)}`).catch(() => ({})),
  render(ctx) {
    const data = ctx.extra.expenses ?? {};
    const elders = ctx.members("elder", "me", "adult");
    return html`
      <div class="cols">
        <div class="grid">
          <div class="card"><h2>${ctx.tr("This month")} <small>${month(ctx)}</small></h2>
            <div class="stats"><div class="stat"><div class="v">${rupees(data.total_paise ?? 0)}</div><div class="k">${ctx.tr("Total spent")}</div></div>
            <div class="stat"><div class="v">${(data.expenses ?? data.items ?? []).length}</div><div class="k">${ctx.tr("Entries")}</div></div></div>
          </div>
          <div class="card"><h2>${ctx.tr("By category")}</h2>${byCategory(ctx, data)}</div>
          <div class="card"><h2>${ctx.tr("All entries")}</h2>${list(ctx, data)}</div>
        </div>
        <div class="card"><h2>${ctx.tr("Add an expense")}</h2>
          <form class="form" data-form="expense">
            <label class="field">${ctx.tr("Who spent")}<select name="member_id">${join(elders.map((m) => html`<option value="${m.id}">${m.form_of_address || m.name}</option>`))}</select></label>
            <label class="field">${ctx.tr("Amount ₹")}<input name="amount" type="number" min="1" required></label>
            <label class="field">${ctx.tr("Category")}<input name="category" placeholder="${ctx.tr("medicine, groceries…")}" list="cats"></label>
            <datalist id="cats"><option value="medicine"><option value="groceries"><option value="food"><option value="bills"><option value="transport"></datalist>
            <label class="field">${ctx.tr("Note")}<input name="note" placeholder="${ctx.tr("optional")}"></label>
            <div class="actions"><button class="btn primary">${ctx.tr("Add")}</button></div>
          </form>
        </div>
      </div>`;
  },
  forms: {
    expense(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(`/v1/families/${ctx.familyId}/expenses`, { method: "POST", body: { member_id: Number(f.get("member_id")), amount_paise: Math.round(Number(f.get("amount")) * 100), category: f.get("category") || null, note: f.get("note") || null } });
        form.reset();
      }, ctx.tr("Expense added."));
    },
  },
};
