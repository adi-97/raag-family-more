import { html, join } from "../lib.js";
import { deleteButton, editActions, empty, isEditing, memberOptions, nameOf, sharedActions } from "./ui.js";
import { hm12 } from "./schedule.js";

const base = (ctx) => `/v1/families/${ctx.familyId}`;
const people = (ctx) => ctx.members("elder", "me", "adult");
const timesOf = (f) => String(f.get("times")).split(",").map((t) => t.trim()).filter(Boolean).map((t) => t.padStart(5, "0"));

export function elderMedicines(ctx, list = []) {
  const elderIds = new Set(ctx.members("elder").map((m) => m.id));
  return sorted(list.filter((m) => m.active && elderIds.has(m.member_id)));
}

function sorted(list) {
  const rank = (m) => (m.running_low ? 0 : m.days_left != null ? 1 : 2);
  return [...list].sort((a, b) => rank(a) - rank(b) || (a.days_left ?? 9999) - (b.days_left ?? 9999) || a.name.localeCompare(b.name));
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

function editForm(ctx, m) {
  return html`<form class="form" data-form="medicine-edit" data-id="${m.id}">
    <label class="field">${ctx.tr("Medicine")}<input name="name" value="${m.name}" required></label>
    <label class="field">${ctx.tr("When")}<input name="instructions" value="${m.instructions ?? ""}" placeholder="${ctx.tr("after breakfast")}"></label>
    <label class="field">${ctx.tr("Times")}<input name="times" value="${(m.times ?? []).join(", ")}" placeholder="09:00, 21:00" required></label>
    ${editActions()}
  </form>`;
}

function stockTools(ctx, m, isElder) {
  const key = `stock:${m.id}`;
  if (isEditing(ctx, key)) {
    return html`<form class="stock med-count-form" data-form="medicine-count" data-id="${m.id}">
      <label class="med-inline-label">${ctx.tr("Tablets left")}<input name="tablets_left" type="number" min="0" max="1000" value="${m.tablets_left ?? ""}"></label>
      ${editActions()}
    </form>`;
  }
  return html`<div class="med-stock-tools">
    <form class="stock" data-form="medicine-refill" data-id="${m.id}">
      <input name="tablets" type="number" min="1" max="1000" placeholder="${ctx.tr("Bought")}" aria-label="${ctx.tr("Tablets bought")}" required>
      <button class="btn sm primary">${ctx.tr("Add tablets")}</button>
    </form>
    <button class="btn sm" type="button" data-action="edit" data-key="${key}">${ctx.tr("Set count")}</button>
    ${isElder ? html`<button class="btn sm" type="button" data-action="order-restock" data-member="${m.member_id}" data-name="${m.name}">🛒 ${ctx.tr("Order restock")}</button>` : ""}
    <button class="btn sm" type="button" data-action="edit" data-key="medicine:${m.id}">${ctx.tr("Edit")}</button>
    ${deleteButton(ctx, `medicine:${m.id}`, "Stop")}
  </div>`;
}

function medicineItem(ctx, m, isElder) {
  if (isEditing(ctx, `medicine:${m.id}`)) return html`<li class="row editing">${editForm(ctx, m)}</li>`;
  const schedule = `${(m.times ?? []).map(hm12).join(", ")}${m.instructions ? ` · ${m.instructions}` : ""}`;
  return html`
    <li class="row med-stock-row ${m.running_low ? "low" : ""}">
      <div class="main">
        <div class="med-stock-title"><strong>💊 ${m.name}</strong>${stockBadge(ctx, m)}</div>
        <small>${schedule}</small>
        <p class="med-stock-count">${stockText(ctx, m)}</p>
        ${stockTools(ctx, m, isElder)}
      </div>
    </li>`;
}

function stoppedItem(ctx, m) {
  return html`<li class="row paused">
    <div class="main"><strong>💊 ${m.name}</strong><small>${ctx.tr("stopped")}</small></div>
    <div class="side wrap"><button class="btn sm" data-action="restart-medicine" data-id="${m.id}">${ctx.tr("Restart")}</button>${deleteButton(ctx, `purge:${m.id}`, "Delete for good")}</div>
  </li>`;
}

function personCard(ctx, person, list) {
  const active = sorted(list.filter((m) => m.active));
  const stopped = list.filter((m) => !m.active);
  const isElder = person.role === "elder";
  if (!active.length && !stopped.length) return "";
  return html`<div class="card">
    <h2>💊 ${nameOf(person)} <small>${ctx.count(active.length, "{n} medicine", "{n} medicines")}</small></h2>
    ${active.length ? html`<ul class="rows">${join(active.map((m) => medicineItem(ctx, m, isElder)))}</ul>` : empty(ctx.tr("No medicines yet."))}
    ${stopped.length ? html`<details class="add"><summary>${ctx.count(stopped.length, "{n} stopped medicine", "{n} stopped medicines")}</summary><ul class="rows">${join(stopped.map((m) => stoppedItem(ctx, m)))}</ul></details>` : ""}
  </div>`;
}

function addCard(ctx, open) {
  const elder = ctx.members("elder")[0];
  return html`<div class="card">
    <details class="add" ${open ? "open" : ""}><summary>＋ ${ctx.tr("Add a medicine")}</summary>
      <form class="form" data-form="medicine-add">
        <label class="field">${ctx.tr("For")}<select name="member_id">${memberOptions(people(ctx), elder?.id)}</select></label>
        <label class="field">${ctx.tr("Medicine")}<input name="name" placeholder="Amlodipine 5 mg" required></label>
        <label class="field">${ctx.tr("When")}<input name="instructions" placeholder="${ctx.tr("after breakfast")}"></label>
        <label class="field">${ctx.tr("Times")}<input name="times" placeholder="09:00, 21:00" required></label>
        <div class="actions"><button class="btn primary sm">${ctx.tr("Add medicine")}</button><small class="muted">${ctx.tr("A parent gets a call at these times; others get a notification.")}</small></div>
      </form>
    </details>
    <p class="muted"><small>📄 ${ctx.tr("Have a prescription?")} <a href="/family/records" data-tab="records">${ctx.tr("Upload it in Papers and add its medicines in one tap →")}</a></small></p>
  </div>`;
}

export default {
  id: "medicines",
  label: "Medicines",
  badge(ctx) {
    const list = ctx.extra.medicines ?? ctx.extra.home?.medicines ?? [];
    return elderMedicines(ctx, list).filter((m) => m.running_low).length;
  },
  load(ctx) {
    return ctx.api(`${base(ctx)}/medicines`);
  },
  render(ctx) {
    const everyone = people(ctx);
    if (!everyone.length) return html`<div class="card">${empty(ctx.tr("Add a family member first."))}</div>`;
    const list = ctx.extra.medicines ?? [];
    const low = elderMedicines(ctx, list).filter((m) => m.running_low);
    const cards = everyone.map((p) => personCard(ctx, p, list.filter((m) => m.member_id === p.id))).filter(Boolean);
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
        ${addCard(ctx, !list.length)}
        ${cards.length ? join(cards) : html`<div class="card">${empty(ctx.tr("No medicines yet."))}</div>`}
      </div>`;
  },
  actions: {
    ...sharedActions,
    "order-restock"(ctx, d) {
      ctx.orderPrefill = { elderId: Number(d.member), item: d.name };
      ctx.go("orders");
    },
    "restart-medicine"(ctx, d, b) {
      ctx.confirming = null;
      ctx.run(() => ctx.api(`${base(ctx)}/medicines/${d.id}`, { method: "PATCH", body: { active: true } }), ctx.tr("Medicine restarted. Reminders are active again."), b);
    },
    delete(ctx, d, b) {
      const [kind, id] = d.key.split(":");
      const path = kind === "purge" ? `medicines/${id}/purge` : `medicines/${id}`;
      ctx.confirming = null;
      ctx.run(() => ctx.api(`${base(ctx)}/${path}`, { method: "DELETE" }), ctx.tr(kind === "purge" ? "Medicine deleted." : "Medicine stopped. No more reminders for it."), b);
    },
  },
  forms: {
    "medicine-add"(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(`${base(ctx)}/medicines`, { method: "POST", body: { member_id: Number(f.get("member_id")), name: f.get("name"), instructions: f.get("instructions") || null, times: timesOf(f) } });
        form.reset();
        await ctx.api("/v1/tick", { method: "POST" }).catch(() => null);
      }, ctx.tr("Medicine added. Reminders are set."));
    },
    "medicine-edit"(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(`${base(ctx)}/medicines/${form.dataset.id}`, { method: "PATCH", body: { name: f.get("name"), instructions: f.get("instructions") || null, times: timesOf(f) } });
        ctx.editing = null;
      }, ctx.tr("Medicine updated. Reminder times changed."));
    },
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
