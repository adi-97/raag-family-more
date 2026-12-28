import { html, join, raw, rupees } from "../lib.js";
import { pickerOptions } from "../languages.js";
import { approvalActions } from "./today.js";
import { chip, clock, empty, phoneField } from "./ui.js";

const STATE = { requested: "warn", awaiting_family: "warn", approved: "warn", calling_shop: "warn", placed: "ok", delivered: "ok", not_delivered: "bad", declined: "mute", failed: "bad" };
const STATE_WORD = { requested: "asking {elder}", awaiting_family: "needs approval", approved: "approved", calling_shop: "calling shop", placed: "on the way", delivered: "delivered", not_delivered: "not delivered", declined: "declined", failed: "failed" };
const NEED = { open: "warn", ordering: "warn", handled: "ok", declined: "mute" };

const itemsText = (items) => items.map((i) => `${i.qty ?? 1} × ${i.name}`).join(", ");

const isOpen = (n) => n.status === "open" || n.status === "ordering";

function earlier(ctx) {
  const rows = (ctx.data.orders?.needs ?? []).filter((n) => !isOpen(n)).sort((a, b) => (b.resolved_at_ist ?? b.created_at_ist).localeCompare(a.resolved_at_ist ?? a.created_at_ist));
  if (!rows.length) return "";
  return html`<details><summary>${ctx.tr("Earlier requests")} (${rows.length})</summary><ul class="rows">${join(rows.map((n) => html`
    <li class="row"><div class="main"><strong>${ctx.needText(n)}</strong><small>${n.member} · ${clock(n.created_at_ist)}${n.resolved_at_ist ? ` · ${ctx.tr("Done {when}", { when: clock(n.resolved_at_ist) })}` : ""}${n.claimed_by ? ` · ${ctx.tr("Done by {name}", { name: n.claimed_by })}` : ""}</small></div>
    <div class="side">${chip(n.status, NEED, Object.fromEntries(Object.keys(NEED).map((k) => [k, ctx.tr(k)])))}</div></li>`))}</ul></details>`;
}

function needs(ctx) {
  const rows = (ctx.data.orders?.needs ?? []).filter(isOpen);
  if (!rows.length) return empty(ctx.tr("No requests. {elder} can say “I need…” on any call."));
  return html`<ul class="rows">${join(rows.map((n) => html`
    <li class="row"><div class="main"><strong>${ctx.needText(n)}</strong><small>${n.member} · ${clock(n.created_at_ist)}${n.claimed_by ? ` · ${ctx.tr("{name} is handling it", { name: n.claimed_by })}` : n.assigned_to ? ` · ${ctx.tr("For {name}", { name: n.assigned_to })}` : ""}</small></div>
    <div class="side">${chip(n.status, NEED, Object.fromEntries(Object.keys(NEED).map((k) => [k, ctx.tr(k)])))}${n.status === "open" && !n.claimed_by ? html`<button class="btn sm" data-action="claim" data-id="${n.id}">${ctx.tr("I'll handle it")}</button><button class="btn sm primary" data-action="prefill" data-need="${n.id}" data-text="${n.text}">${ctx.tr("Order")}</button>` : ""}${n.status === "open" ? html`<button class="btn sm" data-action="done" data-id="${n.id}">${ctx.tr("Mark done")}</button>` : ""}</div></li>`))}</ul>`;
}

function orders(ctx) {
  const rows = ctx.data.orders?.orders ?? [];
  if (!rows.length) return empty(ctx.tr("No orders yet."));
  return html`<ul class="rows">${join(rows.map((o) => html`
    <li class="row"><div class="main"><strong>${itemsText(o.items)}</strong> ${ctx.tr("from {shop}", { shop: o.shop })}
      <small>${ctx.tr("Limit {amount}", { amount: rupees(o.price_limit_paise) })}${o.quoted_price_paise != null ? ` · ${ctx.tr("shop said {amount}", { amount: rupees(o.quoted_price_paise) })}` : ""}${o.delivery_eta_minutes ? ` · ${ctx.tr("about {n} min", { n: o.delivery_eta_minutes })}` : ""}${o.note ? ` · ${o.note}` : ""}</small></div>
    <div class="side">${chip(o.state, STATE, Object.fromEntries(Object.entries(STATE_WORD).map(([k, v]) => [k, ctx.tr(v)])))}${o.approval?.status === "open" ? html`<button class="btn sm ok" data-action="approve" data-id="${o.approval.id}">${ctx.tr("Approve")}</button>` : ""}</div></li>`))}</ul>`;
}

function shopForm(ctx) {
  const elders = ctx.members("elder");
  if (!elders.length) return "";
  const shops = ctx.extra.orders?.shops ?? [];
  return html`<div class="card"><h2>🏪 ${ctx.tr("Trusted shops")} <small>${ctx.tr("Shops near {elder} that take phone orders")}</small></h2>
    ${shops.length ? html`<ul class="rows">${join(shops.map((s) => html`<li class="row"><div class="main"><strong>${s.name}</strong><small>${s.categories.join(", ")} · ${s.phone}</small></div><div class="side">${s.consented ? "✅" : "⏳"}</div></li>`))}</ul>` : ""}
    <form class="form" data-form="shop-add">
      <label class="field">${ctx.tr("For")}<select name="elder_id">${join(elders.map((e) => html`<option value="${e.id}">${e.form_of_address || e.name}</option>`))}</select></label>
      <label class="field">${ctx.tr("Shop name")}<input name="name" maxlength="120" required placeholder="Sri Krishna Bhavan"></label>
      ${phoneField("", true)}
      <label class="field">${ctx.tr("Language they speak")}<select name="language">${raw(pickerOptions(elders[0].language))}</select></label>
      <label class="field full">${ctx.tr("What they sell (comma separated)")}<input name="categories" required placeholder="${ctx.tr("tiffin, groceries")}"></label>
      <label class="check full"><input type="checkbox" name="consented"> ${ctx.tr("The shop agreed to take order calls from Raag")}</label>
      <div class="actions"><button class="btn primary">${ctx.tr("Add shop")}</button></div>
    </form></div>`;
}

function orderForm(ctx) {
  const shops = (ctx.extra.orders?.shops ?? []).filter((s) => s.consented);
  const prefill = ctx.orderPrefill;
  if (!shops.length) {
    return html`${prefill?.item ? html`<p><strong>${ctx.tr("Restock")}: ${prefill.item}</strong></p>` : ""}<p class="muted">${ctx.tr("Add a trusted shop first. Orders only go to shops that agreed.")}</p>`;
  }
  const elders = ctx.members("elder");
  const chemist = prefill?.item ? shops.find((s) => s.categories.some((c) => /med|pharm|chem|tablet/i.test(c))) : null;
  return html`
    <form class="form" data-form="order">
      <input type="hidden" name="need_id" id="order-need" value="${prefill?.needId ?? ""}">
      <label class="field">${ctx.tr("For")}<select name="elder_id">${join(elders.map((e) => html`<option value="${e.id}" ${e.id === prefill?.elderId ? "selected" : ""}>${e.form_of_address || e.name}</option>`))}</select></label>
      <label class="field">${ctx.tr("Shop")}<select name="shop_id">${join(shops.map((s) => html`<option value="${s.id}" ${chemist && s.id === chemist.id ? "selected" : ""}>${s.name} · ${s.categories.join(", ")}</option>`))}</select></label>
      <label class="field">${ctx.tr("Item")}<input name="item" id="order-item" value="${prefill?.item ?? ""}" placeholder="${ctx.tr("masala dosa")}" required></label>
      <label class="field">${ctx.tr("Quantity")}<input name="qty" type="number" min="1" value="${prefill?.qty ?? 2}" required></label>
      <label class="field">${ctx.tr("Up to ₹")}<input name="limit" type="number" min="1" value="${prefill?.limit ?? 180}" required></label>
      <label class="field" style="align-self:end"><span><input type="checkbox" name="confirmed"> ${ctx.tr("{elder} already said yes")}</span></label>
      <div class="actions"><button class="btn primary">${ctx.tr("Request order")}</button><small class="muted">${ctx.tr("Cash on delivery. Her address is shared only after approval.")}</small></div>
    </form>`;
}

export default {
  id: "orders",
  label: "Needs & orders",
  badge: (ctx) => (ctx.data.orders?.orders ?? []).filter((o) => o.approval?.status === "open").length + (ctx.data.orders?.needs ?? []).filter((n) => n.status === "open" && !n.claimed_by).length,
  load: async (ctx) => ({ shops: await ctx.api(`/v1/families/${ctx.familyId}/shops`).catch(() => []) }),
  render(ctx) {
    return html`
      <div class="cols">
        <div class="grid">
          <div class="card"><h2>${ctx.tr("Requests from parents")}</h2>${needs(ctx)}${earlier(ctx)}</div>
          <div class="card"><h2>${ctx.tr("Orders")}</h2>${orders(ctx)}</div>
        </div>
        <div class="grid">
          <div class="card"><h2>${ctx.tr("Order from a trusted shop")}</h2>${orderForm(ctx)}</div>
          ${shopForm(ctx)}
        </div>
      </div>`;
  },
  actions: {
    ...approvalActions,
    claim(ctx, d) {
      ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/needs/${d.id}/claim`, { method: "POST", body: { member_id: ctx.owner().id } }), ctx.tr("It's yours."));
    },
    done(ctx, d) {
      ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/needs/${d.id}/status`, { method: "POST", body: { status: "handled", member_id: ctx.owner().id } }), ctx.tr("Done"));
    },
    prefill(ctx, d) {
      ctx.orderPrefill = { needId: d.need, item: d.text };
      const needEl = document.getElementById("order-need");
      const itemEl = document.getElementById("order-item");
      if (needEl) needEl.value = d.need;
      if (itemEl) {
        itemEl.value = d.text;
        itemEl.focus();
      } else {
        ctx.render();
      }
    },
  },
  forms: {
    "shop-add"(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(`/v1/families/${ctx.familyId}/shops`, {
          method: "POST",
          body: {
            elder_id: Number(f.get("elder_id")),
            name: String(f.get("name")).trim(),
            phone: String(f.get("phone")).trim(),
            language: f.get("language"),
            categories: String(f.get("categories")).split(",").map((c) => c.trim()).filter(Boolean),
            consented: f.get("consented") === "on",
          },
        });
        delete ctx.extra.orders;
        form.reset();
      }, ctx.tr("Shop added."));
    },
    order(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(`/v1/families/${ctx.familyId}/orders`, {
          method: "POST",
          body: {
            elder_id: Number(f.get("elder_id")),
            shop_id: Number(f.get("shop_id")),
            items: [{ name: f.get("item"), qty: Number(f.get("qty")) }],
            price_limit_paise: Math.round(Number(f.get("limit")) * 100),
            need_id: f.get("need_id") ? Number(f.get("need_id")) : null,
            elder_confirmed: f.get("confirmed") === "on",
          },
        });
        ctx.orderPrefill = null;
        form.reset();
        await ctx.api("/v1/tick", { method: "POST" }).catch(() => null);
      }, ctx.tr("Order requested."));
    },
  },
};
