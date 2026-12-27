import { html, join } from "../lib.js";
import { editActions, empty, isEditing, nameOf, sharedActions } from "./ui.js";
import { hm12 } from "./schedule.js";

const base = (ctx) => `/v1/families/${ctx.familyId}`;

export function elderMedicines(ctx, list = []) {
  const elderIds = new Set(ctx.members("elder").map((m) => m.id));
  const rank = (m) => (m.running_low ? 0 : m.days_left != null ? 1 : 2);
  return list
    .filter((m) => m.active && elderIds.has(m.member_id))
    .sort((a, b) => rank(a) - rank(b) || (a.days_left ?? 9999) - (b.days_left ?? 9999) || a.name.localeCompare(b.name));
}

function stockBadge(ctx, m) {
  if (m.tablets_left == null) return html`<span class="chip warn">${ctx.tr("Tablet count not set")}</span>`;
  if (m.running_low) return html`<span class="chip bad">${ctx.tr("Running low")}</span>`;
  return html`<span class="chip ok">${ctx.tr("In stock")}</span>`;
}

function stockText(ctx, m) {
  if (m.tablets_left == null) return ctx.tr("Add tablets bought or set the current tablet count.");
  return ctx.tr("{tablets} tablets · about {days} days left", { tablets: m.tablets_left, days: m.days_left });
}

function medicineItem(ctx, m, elders) {
  const elder = elders.find((e) => e.id === m.member_id);
  const who = elders.length > 1 && elder ? `${nameOf(elder)} · ` : "";
  const schedule = `${who}${(m.times ?? []).map(hm12).join(", ")}${m.instructions ? ` · ${m.instructions}` : ""}`;
  const key = `stock:${m.id}`;

  return html`
    <li class="row med-stock-row ${m.running_low ? "low" : ""}">
      <div class="main">
        <div class="med-stock-title">
          <strong>💊 ${m.name}</strong>
          ${stockBadge(ctx, m)}
        </div>
        <small>${schedule}</small>
        <p class="med-stock-count">${stockText(ctx, m)}</p>
        ${isEditing(ctx, key)
          ? html`<form class="stock med-count-form" data-form="medicine-count" data-id="${m.id}">
              <label class="med-inline-label">${ctx.tr("Tablets left")}
                <input name="tablets_left" type="number" min="0" max="1000" value="${m.tablets_left ?? ""}">
              </label>
              ${editActions()}
            </form>`
          : html`<div class="med-stock-tools">
              <form class="stock" data-form="medicine-refill" data-id="${m.id}">
                <input name="tablets" type="number" min="1" max="1000" placeholder="${ctx.tr("Bought")}" aria-label="${ctx.tr("Tablets bought")}" required>
                <button class="btn sm primary">${ctx.tr("Add tablets")}</button>
              </form>
              <button class="btn sm" type="button" data-action="edit" data-key="${key}">${ctx.tr("Set count")}</button>
              <button class="btn sm" type="button" data-action="order-restock" data-member="${m.member_id}" data-name="${m.name}">🛒 ${ctx.tr("Order restock")}</button>
            </div>`}
      </div>
    </li>`;
}

export default {
  id: "medicines",
  label: "Medicines & restock",
  badge(ctx) {
    const list = ctx.extra.medicines ?? ctx.extra.home?.medicines ?? [];
    return elderMedicines(ctx, list).filter((m) => m.running_low).length;
  },
  load(ctx) {
    return ctx.api(`${base(ctx)}/medicines`);
  },
  render(ctx) {
    const elders = ctx.members("elder");
    if (!elders.length) return html`<div class="card">${empty(ctx.tr("Add a family member first."))}</div>`;
    const rows = elderMedicines(ctx, ctx.extra.medicines ?? []);
    const low = rows.filter((m) => m.running_low);

    return html`
      <div class="grid">
        ${low.length
          ? html`<div class="card med-low-banner" role="status">
              <span class="med-low-ico" aria-hidden="true">⚠️</span>
              <div class="med-low-copy">
                <strong>${ctx.count(low.length, "{n} medicine is running low", "{n} medicines are running low")}</strong>
                <p>${low.map((m) => m.name).join(", ")} — ${ctx.tr("Refill soon so {elder} does not miss a dose.")}</p>
              </div>
            </div>`
          : ""}
        <div class="card">
          <h2>
            <span>💊 ${ctx.tr("Active medicines")}</span>
            <a class="btn sm" href="/family/medical" data-tab="medical">${ctx.tr("Dose schedule →")}</a>
          </h2>
          ${rows.length
            ? html`<ul class="rows">${join(rows.map((m) => medicineItem(ctx, m, elders)))}</ul>`
            : empty(ctx.tr("No medicines yet."))}
        </div>
      </div>`;
  },
  actions: {
    ...sharedActions,
    "order-restock"(ctx, d) {
      ctx.orderPrefill = { elderId: Number(d.member), item: d.name };
      ctx.go("orders");
    },
  },
  forms: {
    "medicine-refill"(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(`${base(ctx)}/medicines/${form.dataset.id}/refill`, { method: "POST", body: { tablets: Number(f.get("tablets")) } });
        form.reset();
      }, ctx.tr("Tablets added."));
    },
    "medicine-count"(ctx, f, form) {
      const raw = f.get("tablets_left");
      const tablets_left = raw === "" || raw == null ? null : Number(raw);
      ctx.run(async () => {
        await ctx.api(`${base(ctx)}/medicines/${form.dataset.id}`, { method: "PATCH", body: { tablets_left } });
        ctx.editing = null;
      }, ctx.tr("Tablet count updated."));
    },
  },
};
