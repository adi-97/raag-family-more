import { html, join, raw } from "../lib.js";
import { DEFAULT_LANGUAGE, pickerOptions } from "../languages.js";
import { canHear, hear } from "../talk.js";
import { CATEGORIES } from "./bills.js";
import { phoneField } from "./ui.js";

const state = { draft: null, open: false, text: "" };
const EXAMPLE = "My mother Kamala, Mysuru, speaks Kannada. BP tablet after breakfast, sugar tablet after dinner. Electricity bill on the 5th.";

function medicineRow(ctx, m, i) {
  return html`<fieldset class="field full talk-row" data-medicine="${i}">
    <label class="check"><input type="checkbox" name="keep-m${i}" checked> ${ctx.tr("Add")}</label>
    <label class="field">${ctx.tr("Medicine")}<input name="m${i}-name" value="${m.name}" maxlength="120" required></label>
    <label class="field">${ctx.tr("Times (24-hour, comma separated)")}<input name="m${i}-times" value="${m.times.join(", ")}" placeholder="09:00, 21:00" pattern="\\s*([01]?\\d|2[0-3]):[0-5]\\d(\\s*,\\s*([01]?\\d|2[0-3]):[0-5]\\d)*\\s*"></label>
    <label class="field">${ctx.tr("How to take it")}<input name="m${i}-instructions" value="${m.instructions ?? ""}" maxlength="200"></label>
  </fieldset>`;
}

function billRow(ctx, b, i) {
  const options = CATEGORIES.map(([key, icon, label]) => html`<option value="${key}" ${key === b.category ? "selected" : ""}>${icon} ${ctx.tr(label)}</option>`);
  return html`<fieldset class="field full talk-row" data-bill="${i}">
    <label class="check"><input type="checkbox" name="keep-b${i}" checked> ${ctx.tr("Add")}</label>
    <label class="field">${ctx.tr("Bill")}<input name="b${i}-name" value="${b.name}" maxlength="120" required></label>
    <label class="field">${ctx.tr("Kind")}<select name="b${i}-category">${join(options)}</select></label>
    <label class="field">${ctx.tr("Next due")}<input name="b${i}-due" type="date" value="${b.next_due ?? ""}"></label>
    <label class="field">${ctx.tr("Amount ₹ (optional)")}<input name="b${i}-amount" type="number" min="0" value="${b.amount_paise == null ? "" : b.amount_paise / 100}"></label>
  </fieldset>`;
}

function review(ctx) {
  const d = state.draft;
  const existing = ctx.members("elder")[0];
  const e = d.elder;
  const elderFields = existing
    ? html`<p class="muted full">${ctx.tr("Medicines and bills will be added for {elder}.")}</p>
      ${!existing.phone && d.medicines.length ? phoneField(e.phone, true) : ""}`
    : html`
      <label class="field">${ctx.tr("Name")}<input name="name" value="${e.name ?? ""}" maxlength="120" required></label>
      <label class="field">${ctx.tr("What the family calls them")}<input name="form_of_address" value="${e.form_of_address ?? ""}" maxlength="40" placeholder="${ctx.prefs().elder_nickname ?? ""}"></label>
      <label class="field">${ctx.tr("Language they speak")}<select name="language">${raw(pickerOptions(e.language ?? DEFAULT_LANGUAGE))}</select></label>
      <label class="field">${ctx.tr("Her town, for the weather")}<input name="city" value="${e.city ?? ""}" maxlength="60"></label>
      ${phoneField(e.phone, d.medicines.length > 0)}
      <label class="field">${ctx.tr("Phone type")}<select name="device_type">
        <option value="basic_phone" ${e.device_type !== "smartphone" ? "selected" : ""}>${ctx.tr("Basic phone: Raag calls her")}</option>
        <option value="smartphone" ${e.device_type === "smartphone" ? "selected" : ""}>${ctx.tr("Smartphone: calls and her own page")}</option>
      </select></label>`;
  return html`
    <form class="form form-grid" data-form="talk-setup-save">
      ${d.questions.length ? html`<div class="full talk-questions"><strong>${ctx.tr("Please check")}</strong><ul>${join(d.questions.map((q) => html`<li>${ctx.tr(q)}</li>`))}</ul></div>` : ""}
      ${elderFields}
      ${d.medicines.length ? html`<h3 class="group-title full">💊 ${ctx.tr("Medicines")}</h3>${join(d.medicines.map((m, i) => medicineRow(ctx, m, i)))}` : ""}
      ${d.bills.length ? html`<h3 class="group-title full">🧾 ${ctx.tr("Bills")}</h3>${join(d.bills.map((b, i) => billRow(ctx, b, i)))}` : ""}
      <div class="actions full">
        <button class="btn primary">${ctx.tr("Save all")}</button>
        <button type="button" class="btn" data-action="talk-setup-again">${ctx.tr("Start again")}</button>
      </div>
      <p class="muted full" style="font-size:12px">${d.source === "sarvam" ? ctx.tr("Filled by Sneham with Sarvam-105B. Nothing is saved until you press Save all.") : ctx.tr("Filled from your words on this device. Nothing is saved until you press Save all.")}</p>
    </form>`;
}

export function talkSetupCard(ctx) {
  if (!ctx.data) return "";
  if (!state.open && ctx.members("elder").length) return "";
  const body = state.draft
    ? review(ctx)
    : html`
      <form class="form" data-form="talk-setup-read">
        <label class="field full">${ctx.tr("Tell me about who you care for: her name, town, language, medicines and when she takes them, and bills with their due dates.")}
          <textarea name="text" rows="4" maxlength="1000" required placeholder="${ctx.tr(EXAMPLE)}">${state.text}</textarea></label>
        <div class="actions full">
          ${canHear() ? html`<button type="button" class="btn" data-action="talk-setup-mic">🎙️ ${ctx.tr("Say it")}</button>` : ""}
          <button class="btn primary">${ctx.tr("Fill the forms")}</button>
          <button type="button" class="btn" data-action="talk-setup-example">${ctx.tr("Use the example")}</button>
        </div>
      </form>`;
  return html`<div class="card talk-setup" id="talk-setup"><h2>🗣️ ${ctx.tr("Set up by talking")} <small>${ctx.tr("Speak or type once. You check everything before it is saved.")}</small></h2>${body}</div>`;
}

const minutes = (t) => t.split(",").map((x) => x.trim()).filter(Boolean).map((x) => x.padStart(5, "0"));

async function save(ctx, f) {
  const d = state.draft;
  const base = `/v1/families/${ctx.familyId}`;
  let elder = ctx.members("elder")[0];
  if (!elder) {
    const text = (k) => String(f.get(k) ?? "").trim() || null;
    elder = await ctx.api(`${base}/members`, {
      method: "POST",
      body: { role: "elder", name: text("name"), form_of_address: text("form_of_address"), relation: d.elder.relation, language: f.get("language"), phone: text("phone"), device_type: f.get("device_type") },
    });
    if (text("city")) await ctx.api(`${base}/settings`, { method: "PUT", body: { elders: { [elder.id]: { city: text("city") } } } });
  } else if (!elder.phone && f.get("phone")) {
    elder = await ctx.api(`${base}/members/${elder.id}`, { method: "PATCH", body: { phone: String(f.get("phone")).trim() } });
  }
  for (const [i] of d.medicines.entries()) {
    const times = minutes(String(f.get(`m${i}-times`) ?? ""));
    if (!f.get(`keep-m${i}`) || !times.length) continue;
    await ctx.api(`${base}/medicines`, { method: "POST", body: { member_id: elder.id, name: f.get(`m${i}-name`), instructions: f.get(`m${i}-instructions`) || null, times } });
  }
  for (const [i] of d.bills.entries()) {
    const due = f.get(`b${i}-due`);
    if (!f.get(`keep-b${i}`) || !due) continue;
    const amount = f.get(`b${i}-amount`);
    await ctx.api(`${base}/bills`, {
      method: "POST",
      body: { home_member_id: elder.id, name: f.get(`b${i}-name`), category: f.get(`b${i}-category`), frequency: "monthly", next_due: due, amount_paise: amount === "" ? null : Math.round(Number(amount) * 100) },
    });
  }
  state.draft = null;
  state.text = "";
  state.open = false;
}

export const talkSetupForms = {
  "talk-setup-read"(ctx, f) {
    state.text = String(f.get("text") ?? "").trim();
    ctx.run(async () => {
      state.draft = await ctx.api(`/v1/families/${ctx.familyId}/setup/read`, { method: "POST", body: { text: state.text } });
      state.open = true;
    });
  },
  "talk-setup-save"(ctx, f) {
    const skipped = state.draft.medicines.filter((_, i) => f.get(`keep-m${i}`) && !minutes(String(f.get(`m${i}-times`) ?? "")).length).length
      + state.draft.bills.filter((_, i) => f.get(`keep-b${i}`) && !f.get(`b${i}-due`)).length;
    ctx.run(() => save(ctx, f), skipped ? ctx.tr("Saved. Items without a time or due date were left out.") : ctx.tr("Saved."));
  },
};

export const talkSetupActions = {
  async "talk-setup-mic"(ctx, d, button) {
    const me = ctx.owner();
    if (!me) return;
    button.classList.add("busy");
    const text = await hear(ctx.lang, `/v1/families/${ctx.familyId}/members/${me.id}/hear`).catch(() => null);
    button.classList.remove("busy");
    if (!text) return ctx.toast(ctx.tr("Couldn't hear that. Try again."));
    const box = document.querySelector('#talk-setup textarea[name="text"]');
    box.value = `${box.value} ${text}`.trim();
    state.text = box.value;
  },
  "talk-setup-example"(ctx) {
    state.text = EXAMPLE;
    const box = document.querySelector('#talk-setup textarea[name="text"]');
    if (box) box.value = state.text;
  },
  "talk-setup-again"(ctx) {
    state.draft = null;
    ctx.render();
  },
  "talk-setup-open"(ctx) {
    state.open = true;
    ctx.render();
    document.getElementById("talk-setup")?.scrollIntoView({ block: "start", behavior: "smooth" });
  },
};
