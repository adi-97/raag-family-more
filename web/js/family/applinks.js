import { html, join } from "../lib.js";
import { CUSTOM, safeUrl } from "./apps.js";
import { tr } from "./ui.js";

const ICONS = {
  electricity: "💡", water: "🚰", gas: "🔥", phone: "📱", internet: "🌐", rent: "🏠", maintenance: "🛠️",
  insurance: "🛡️", property_tax: "🏛️", doctor: "🩺", medicines: "💊", groceries: "🛒", other: "💳",
};

const data = (ctx) => ctx.extra.applinks ?? ctx.data?.apps ?? { catalog: [], purposes: [] };
const base = (ctx) => `/v1/families/${ctx.familyId}/apps`;

function appRow(app, i, count) {
  return html`<li class="app-row">
    <span class="app-rank">${i + 1}</span>
    <a class="app-name" href="${app.url}" target="_blank" rel="noopener">${app.label} <span aria-hidden="true">↗</span></a>
    <span class="app-tools">
      <button class="btn sm icon" data-action="app-move" data-id="${app.id}" data-to="${i - 1}" ${i === 0 ? "disabled" : ""} aria-label="${tr("Move {app} up", { app: app.label })}">↑</button>
      <button class="btn sm icon" data-action="app-move" data-id="${app.id}" data-to="${i + 1}" ${i === count - 1 ? "disabled" : ""} aria-label="${tr("Move {app} down", { app: app.label })}">↓</button>
      <button class="btn sm icon danger" data-action="app-remove" data-id="${app.id}" aria-label="${tr("Remove {app}", { app: app.label })}">✕</button>
    </span>
  </li>`;
}

function purposeCard(ctx, p) {
  const used = new Set(p.apps.map((a) => a.app_key));
  const choices = data(ctx).catalog.filter((c) => !used.has(c.key));
  return html`<div class="card app-card">
    <h2><span aria-hidden="true">${ICONS[p.key] ?? "🔗"}</span> ${p.label}</h2>
    ${p.apps.length ? html`<ol class="app-list">${join(p.apps.map((a, i) => appRow(a, i, p.apps.length)))}</ol>` : html`<p class="empty">${ctx.tr("No app yet.")}</p>`}
    <form class="app-add" data-form="app-add" data-purpose="${p.key}">
      <select name="app" data-sets="pick" aria-label="${ctx.tr("Add an app for {purpose}", { purpose: p.label })}">
        <option value="">＋ ${ctx.tr("Add an app")}</option>
        ${join(choices.map((c) => html`<option value="${c.key}">${c.label}</option>`))}
        <option value="${CUSTOM}">${ctx.tr("Other website…")}</option>
      </select>
      <span class="app-custom"><input name="label" placeholder="${ctx.tr("Name")}" maxlength="60"><input name="url" type="url" placeholder="https://"></span>
      <button class="btn sm primary">${ctx.tr("Add")}</button>
    </form>
  </div>`;
}

async function save(ctx, request, ok) {
  ctx.run(async () => {
    ctx.extra.applinks = await request();
  }, ok);
}

export default {
  id: "applinks",
  label: "Apps",
  load: (ctx) => ctx.api(base(ctx)),
  render(ctx) {
    return html`<div class="app-grid">${join(data(ctx).purposes.map((p) => purposeCard(ctx, p)))}</div>`;
  },
  actions: {
    "app-move"(ctx, d) {
      save(ctx, () => ctx.api(`${base(ctx)}/${d.id}/move`, { method: "POST", body: { position: Number(d.to) } }), null);
    },
    "app-remove"(ctx, d) {
      save(ctx, () => ctx.api(`${base(ctx)}/${d.id}`, { method: "DELETE" }), ctx.tr("Removed."));
    },
  },
  forms: {
    "app-add"(ctx, f, form) {
      const pick = f.get("app");
      if (!pick) return;
      const body = { purpose: form.dataset.purpose };
      if (pick === CUSTOM) {
        const url = safeUrl(String(f.get("url") || "").trim());
        const label = String(f.get("label") || "").trim();
        if (!url || !label) return form.querySelector(label ? '[name="url"]' : '[name="label"]').focus();
        Object.assign(body, { label, url });
      } else {
        body.app_key = pick;
      }
      save(ctx, () => ctx.api(base(ctx), { method: "POST", body }), ctx.tr("Added."));
    },
  },
};
