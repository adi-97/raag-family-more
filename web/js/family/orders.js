import { html, join, rupees, time12 } from "../lib.js";
import { approvalActions } from "./today.js";
import { chip, empty } from "./ui.js";

const STATE = { requested: "warn", awaiting_family: "warn", approved: "warn", calling_shop: "warn", placed: "ok", delivered: "ok", not_delivered: "bad", declined: "mute", failed: "bad" };
const STATE_WORD = { requested: "asking {elder}", awaiting_family: "needs approval", approved: "approved", calling_shop: "calling shop", placed: "on the way", delivered: "delivered", not_delivered: "not delivered", declined: "declined", failed: "failed" };
const NEED = { open: "warn", ordering: "warn", handled: "ok", declined: "mute" };

const itemsText = (items) => items.map((i) => `${i.qty ?? 1} × ${i.name}`).join(", ");

function needs(ctx) {
  const rows = ctx.data.orders?.needs ?? [];
  if (!rows.length) return empty(ctx.tr("No requests. {elder} can say “I need…” on any call."));
  return html`<ul class="rows">${join(rows.map((n) => html`
    <li class="row"><div class="main"><strong>${n.text}</strong><small>${n.member} · ${time12(n.created_at_ist)}${n.claimed_by ? ` · ${ctx.tr("{name} is handling it", { name: n.claimed_by })}` : ""}</small></div>
    <div class="side">${chip(n.status, NEED, Object.fromEntries(Object.keys(NEED).map((k) => [k, ctx.tr(k)])))}${n.status === "open" && !n.claimed_by ? html`<button class="btn sm" data-action="claim" data-id="${n.id}">${ctx.tr("I'll handle it")}</button><button class="btn sm primary" data-action="prefill" data-need="${n.id}" data-text="${n.text}">${ctx.tr("Order")}</button>` : ""}</div></li>`))}</ul>`;
}

function orders(ctx) {
  const rows = ctx.data.orders?.orders ?? [];
  if (!rows.length) return empty(ctx.tr("No orders yet."));
  return html`<ul class="rows">${join(rows.map((o) => html`
    <li class="row"><div class="main"><strong>${itemsText(o.items)}</strong> ${ctx.tr("from {shop}", { shop: o.shop })}
      <small>${ctx.tr("Limit {amount}", { amount: rupees(o.price_limit_paise) })}${o.quoted_price_paise != null ? ` · ${ctx.tr("shop said {amount}", { amount: rupees(o.quoted_price_paise) })}` : ""}${o.delivery_eta_minutes ? ` · ${ctx.tr("about {n} min", { n: o.delivery_eta_minutes })}` : ""}${o.note ? ` · ${o.note}` : ""}</small></div>
    <div class="side">${chip(o.state, STATE, Object.fromEntries(Object.entries(STATE_WORD).map(([k, v]) => [k, ctx.tr(v)])))}${o.approval?.status === "open" ? html`<button class="btn sm ok" data-action="approve" data-id="${o.approval.id}">${ctx.tr("Approve")}</button>` : ""}</div></li>`))}</ul>`;
}

function orderForm(ctx) {
  const shops = ctx.extra.orders?.shops ?? [];
  const elders = ctx.members("elder");
  return html`
    <form class="form" data-form="order">
      <input type="hidden" name="need_id" id="order-need">
      <label class="field">${ctx.tr("For")}<select name="elder_id">${join(elders.map((e) => html`<option value="${e.id}">${e.form_of_address || e.name}</option>`))}</select></label>
      <label class="field">${ctx.tr("Shop")}<select name="shop_id">${join(shops.filter((s) => s.consented).map((s) => html`<option value="${s.id}">${s.name} · ${s.categories.join(", ")}</option>`))}</select></label>
      <label class="field">${ctx.tr("Item")}<input name="item" id="order-item" placeholder="${ctx.tr("masala dosa")}" required></label>
      <label class="field">${ctx.tr("Quantity")}<input name="qty" type="number" min="1" value="2" required></label>
      <label class="field">${ctx.tr("Up to ₹")}<input name="limit" type="number" min="1" value="180" required></label>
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
          <div class="card"><h2>${ctx.tr("Requests from parents")}</h2>${needs(ctx)}</div>
          <div class="card"><h2>${ctx.tr("Orders")}</h2>${orders(ctx)}</div>
        </div>
        <div class="card"><h2>${ctx.tr("Order from a trusted shop")}</h2>${orderForm(ctx)}</div>
      </div>`;
  },
  actions: {
    ...approvalActions,
    claim(ctx, d) {
      ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/needs/${d.id}/claim`, { method: "POST", body: { member_id: ctx.owner().id } }), ctx.tr("It's yours."));
    },
    prefill(ctx, d) {
      document.getElementById("order-need").value = d.need;
      document.getElementById("order-item").value = d.text;
      document.getElementById("order-item").focus();
    },
  },
  forms: {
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
        form.reset();
        await ctx.api("/v1/tick", { method: "POST" }).catch(() => null);
      }, ctx.tr("Order requested."));
    },
  },
};
