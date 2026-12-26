import { html, join } from "../lib.js";
import { dayText, deleteButton, editActions, empty, isEditing, memberOptions } from "./ui.js";

const ICON = { birthday: "🎂", anniversary: "💐", festival: "🪔" };
const ADULTS = ["me", "adult"];
const key = (o) => `greet:${o.id}`;
const data = (ctx) => ctx.extra.reminders?.greetings ?? { occasions: [], festivals: [] };
const url = (ctx, id, tail = "") => `/v1/families/${ctx.familyId}/occasions${id ? `/${id}` : ""}${tail}`;

export const loadGreetings = (ctx) => ctx.api(url(ctx)).catch(() => ({ occasions: [], festivals: [] }));

function title(ctx, o) {
  if (o.kind === "festival") return ctx.tr(o.name);
  return ctx.tr(o.kind === "birthday" ? "Birthday" : "Anniversary");
}

function when(ctx, o) {
  const day = dayText(o.next_date, ctx.todayIst());
  if (o.past) return ctx.tr("{day} (past)", { day });
  if (o.days_left === 0) return ctx.tr("Today");
  if (o.days_left === 1) return ctx.tr("Tomorrow");
  return ctx.tr("{day} · in {n} days", { day, n: o.days_left });
}

function recordForm(ctx, o) {
  return html`
    <li class="row editing"><form class="form" data-form="greeting" data-id="${o.id}">
      <label class="field">${ctx.tr("From")}<select name="from">${memberOptions(ctx.members(...ADULTS), ctx.owner()?.id)}</select></label>
      <label class="field full">${ctx.tr("Your greeting")}<textarea name="text" rows="2" maxlength="500" required placeholder="${ctx.tr("Happy Pongal, Amma! We love you.")}"></textarea></label>
      ${editActions("Save greeting")}
    </form></li>`;
}

function editForm(ctx, o) {
  return html`
    <li class="row editing"><form class="form" data-form="occasion-edit" data-id="${o.id}">
      <label class="field">${ctx.tr("Date")}<input name="on_date" type="date" value="${o.on_date}" required></label>
      ${editActions()}
    </form></li>`;
}

function row(ctx, o) {
  if (isEditing(ctx, key(o))) return editForm(ctx, o);
  if (isEditing(ctx, `${key(o)}:record`)) return recordForm(ctx, o);
  const said = o.greetings.map((g) => html`<small>💬 ${g.from}: ${g.text}</small>`);
  return html`
    <li class="row ${o.past ? "paused" : ""}">
      <div class="main"><strong>${ICON[o.kind]} ${title(ctx, o)}</strong>
        <small>${when(ctx, o)}</small>${join(said)}</div>
      <div class="side wrap">
        ${o.past ? "" : html`<button class="btn sm" data-action="edit" data-key="${key(o)}:record">🎙️ ${ctx.tr("Record greeting")}</button>`}
        <button class="btn sm" data-action="edit" data-key="${key(o)}">${ctx.tr("Edit")}</button>
        ${deleteButton(ctx, key(o))}
      </div>
    </li>`;
}

function addForm(ctx) {
  const elder = ctx.members("elder")[0];
  const born = elder?.birth_date ?? "";
  return html`
    <form class="form" data-form="occasion-add">
      <label class="field">${ctx.tr("Occasion")}<select name="kind"><option value="birthday">🎂 ${ctx.tr("Birthday")}</option><option value="anniversary">💐 ${ctx.tr("Anniversary")}</option></select></label>
      <label class="field">${ctx.tr("Date")}<input name="on_date" type="date" value="${born}" required></label>
      <div class="actions"><button class="btn primary sm">${ctx.tr("Add occasion")}</button></div>
    </form>`;
}

function festivals(ctx) {
  const have = new Set(data(ctx).occasions.filter((o) => o.kind === "festival").map((o) => o.name));
  const todo = data(ctx).festivals.filter((f) => !have.has(f.name));
  if (!todo.length) return "";
  return html`
    <p class="muted"><small>${ctx.tr("Festival dates are only a guide for 2027. Check yours and press Edit to change a date.")}</small></p>
    <div class="actions wrap">${join(todo.map((f) => html`<button class="btn sm" data-action="add-festival" data-name="${f.name}" data-date="${f.date}">🪔 ${ctx.tr(f.name)} · ${dayText(f.date, ctx.todayIst())}</button>`))}</div>`;
}

export function greetingsCard(ctx) {
  if (!ctx.members("elder")[0]) return "";
  const rows = data(ctx).occasions;
  return html`
    <div class="card"><h2>🎉 ${ctx.tr("Greetings")} <small>${ctx.tr("Festivals, birthdays, anniversaries")}</small></h2>
      ${rows.length ? html`<ul class="rows">${join(rows.map((o) => row(ctx, o)))}</ul>` : empty(ctx.tr("No occasions yet. Add one below."))}
      ${festivals(ctx)}
      ${addForm(ctx)}
      <p class="muted"><small>${ctx.tr("The day before, every adult is asked to record a greeting. On the day, her helper reads them out on a call and shows them on her page.")}</small></p>
    </div>`;
}

export const greetingActions = {
  "add-festival"(ctx, d, b) {
    const elder = ctx.members("elder")[0];
    ctx.run(() => ctx.api(url(ctx), { method: "POST", body: { elder_id: elder.id, kind: "festival", name: d.name, on_date: d.date } }), ctx.tr("Added. Dates are only a guide, so check it."), b);
  },
};

export const greetingForms = {
  "occasion-add"(ctx, f, form) {
    const elder = ctx.members("elder")[0];
    const kind = f.get("kind");
    ctx.run(async () => {
      await ctx.api(url(ctx), { method: "POST", body: { elder_id: elder.id, kind, name: kind, on_date: f.get("on_date") } });
      form.reset();
    }, ctx.tr("Added."));
  },
  "occasion-edit"(ctx, f, form) {
    ctx.run(async () => {
      await ctx.api(url(ctx, form.dataset.id), { method: "PATCH", body: { on_date: f.get("on_date") } });
      ctx.editing = null;
    }, ctx.tr("Saved."));
  },
  greeting(ctx, f, form) {
    ctx.run(async () => {
      await ctx.api(url(ctx, form.dataset.id, "/greetings"), { method: "POST", body: { from_member_id: Number(f.get("from")), text: f.get("text") } });
      ctx.editing = null;
    }, ctx.tr("Greeting saved. It will be read out on the day."));
  },
};

export const isGreetingKey = (k) => String(k).startsWith("greet:");
export const deleteGreeting = (ctx, k, b) => {
  ctx.confirming = null;
  const id = String(k).split(":")[1];
  ctx.run(() => ctx.api(url(ctx, id), { method: "DELETE" }), ctx.tr("Occasion removed."), b);
};
