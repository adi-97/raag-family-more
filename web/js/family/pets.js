import { html, join } from "../lib.js";
import { shortDate } from "./schedule.js";
import { clock, deleteButton, editActions, empty, isEditing, memberOptions, sharedActions } from "./ui.js";

const SPECIES = [["dog", "🐕", "Dog"], ["cat", "🐈", "Cat"], ["bird", "🦜", "Bird"], ["fish", "🐠", "Fish"], ["cow", "🐄", "Cow"], ["other", "🐾", "Other pet"]];
const DOODLES = { dog: ["/static/img/pet-dog.gif", "Bow bow!"], cat: ["/static/img/pet-cat.gif", "Meow!"] };
const WHAT = { feed: "Feed {name}", walk: "Walk {name}", water: "Water the {name}" };
const url = (ctx, path = "") => `/v1/families/${ctx.familyId}${path}`;
const times = (raw) => String(raw ?? "").split(/[\s,]+/).filter(Boolean);
const carers = (ctx) => ctx.members("elder", "me", "adult");

function doodle(ctx, species) {
  const [src, sound] = DOODLES[species];
  return html`<button type="button" class="pet-doodle" data-action="pet-sound" data-sound="${sound}" aria-label="${ctx.tr(sound)}"><img src="${src}" alt="" width="120" height="120"><span class="pet-say">${ctx.tr(sound)}</span></button>`;
}

function petFace(ctx, p) {
  return DOODLES[p.species] ? html`<img class="pet-thumb" src="${DOODLES[p.species][0]}" alt="" width="44" height="44">` : html`<span class="bill-icon">${p.icon}</span>`;
}

function petFields(ctx, p = {}) {
  return html`
    <label class="field">${ctx.tr("Name")}<input name="name" value="${p.name ?? ""}" placeholder="Tommy" required maxlength="60"></label>
    <label class="field">${ctx.tr("Type")}<select name="species">${join(SPECIES.map(([k, i, label]) => html`<option value="${k}" ${k === (p.species ?? "dog") ? "selected" : ""}>${i} ${ctx.tr(label)}</option>`))}</select></label>
    <label class="field">${ctx.tr("Who looks after")}<select name="carer">${memberOptions(carers(ctx), p.carer_id ?? ctx.members("elder")[0]?.id)}</select></label>
    <label class="field">${ctx.tr("Feeding times")}<input name="feed" value="${(p.feed_times ?? ["09:30", "19:00"]).join(", ")}" placeholder="09:30, 19:00"></label>
    <label class="field">${ctx.tr("Walk times")}<input name="walk" value="${(p.walk_times ?? []).join(", ")}" placeholder="${ctx.tr("optional")}"></label>
    <label class="field">${ctx.tr("Next vaccination")}<input name="vaccine" type="date" value="${p.vaccine_due ?? ""}"></label>
    <label class="field">${ctx.tr("Vet")}<input name="vet" value="${p.vet_name ?? ""}" placeholder="${ctx.tr("optional")}" maxlength="120"></label>
    <label class="field">${ctx.tr("Vet phone")}<input name="vet_phone" type="tel" value="${p.vet_phone ?? ""}" placeholder="${ctx.tr("optional")}"></label>
    <label class="field full">${ctx.tr("Notes")}<input name="notes" value="${p.notes ?? ""}" placeholder="${ctx.tr("Food, allergies, habits")}" maxlength="300"></label>`;
}

function readPet(f) {
  return {
    name: f.get("name"),
    species: f.get("species"),
    carer_id: Number(f.get("carer")),
    feed_times: times(f.get("feed")),
    walk_times: times(f.get("walk")),
    vaccine_due: f.get("vaccine") || null,
    vet_name: f.get("vet") || null,
    vet_phone: f.get("vet_phone") || null,
    notes: f.get("notes") || null,
  };
}

function plantFields(ctx, p = {}) {
  return html`
    <label class="field">${ctx.tr("Plant")}<input name="name" value="${p.name ?? ""}" placeholder="${ctx.tr("Tulsi")}" required maxlength="60"></label>
    <label class="field">${ctx.tr("Where")}<input name="place" value="${p.place ?? ""}" placeholder="${ctx.tr("Balcony")}" maxlength="60"></label>
    <label class="field">${ctx.tr("Who looks after")}<select name="carer">${memberOptions(carers(ctx), p.carer_id ?? ctx.members("elder")[0]?.id)}</select></label>
    <label class="field">${ctx.tr("Water every (days)")}<input name="every" type="number" min="1" max="60" value="${p.water_every_days ?? 1}" required></label>
    <label class="field">${ctx.tr("At")}<input name="at" type="time" value="${p.water_time ?? "10:00"}" required></label>
    <label class="field full">${ctx.tr("Notes")}<input name="notes" value="${p.notes ?? ""}" placeholder="${ctx.tr("Sun, soil, fertiliser")}" maxlength="300"></label>`;
}

function readPlant(f) {
  return { name: f.get("name"), place: f.get("place") || null, carer_id: Number(f.get("carer")), water_every_days: Number(f.get("every")), water_time: f.get("at"), notes: f.get("notes") || null };
}

function vaccineWords(ctx, p) {
  if (p.vaccine_days_left == null) return "";
  if (p.vaccine_days_left < 0) return ctx.tr("vaccination overdue");
  if (p.vaccine_days_left === 0) return ctx.tr("vaccination today");
  return ctx.tr("vaccination in {n} days", { n: p.vaccine_days_left });
}

function petRow(ctx, p) {
  const key = `pet:${p.id}`;
  if (isEditing(ctx, key)) return html`<li class="row editing"><form class="form" data-form="edit-pet" data-id="${p.id}">${petFields(ctx, p)}${editActions()}</form></li>`;
  const meals = p.feed_times.length ? ctx.tr("meals at {times}", { times: p.feed_times.map((t) => clock(`2000-01-01T${t}:00`)).join(", ") }) : ctx.tr("no meal reminders");
  return html`
    <li class="row pet">
      ${petFace(ctx, p)}
      <div class="main"><strong>${p.name}</strong>
        <small>${meals}${p.walk_times.length ? ` · ${ctx.tr("walks at {times}", { times: p.walk_times.map((t) => clock(`2000-01-01T${t}:00`)).join(", ") })}` : ""}</small>
        <small>${ctx.tr("Looked after by {name}", { name: ctx.memberName(p.carer_id) })}${p.vaccine_due ? ` · ${shortDate(p.vaccine_due)} ${vaccineWords(ctx, p)}` : ""}${p.vet_name ? ` · ${p.vet_name}` : ""}</small>
        ${p.notes ? html`<small class="muted">${p.notes}</small>` : ""}</div>
      <div class="side wrap">
        ${p.vet_phone ? html`<a class="btn sm" href="tel:${p.vet_phone.replace(/[^\d+]/g, "")}">📞 ${ctx.tr("Vet")}</a>` : ""}
        <button class="btn sm" data-action="edit" data-key="${key}">${ctx.tr("Edit")}</button>
        ${deleteButton(ctx, key)}
      </div>
    </li>`;
}

function plantRow(ctx, p) {
  const key = `plant:${p.id}`;
  if (isEditing(ctx, key)) return html`<li class="row editing"><form class="form" data-form="edit-plant" data-id="${p.id}">${plantFields(ctx, p)}${editActions()}</form></li>`;
  const every = p.water_every_days === 1 ? ctx.tr("every day") : ctx.tr("every {n} days", { n: p.water_every_days });
  const next = p.next_water === ctx.todayIst() ? ctx.tr("water today") : ctx.tr("next {date}", { date: shortDate(p.next_water) });
  return html`
    <li class="row plant">
      <img class="pet-thumb" src="/static/img/plant.svg" alt="" width="44" height="44">
      <div class="main"><strong>${p.name}${p.place ? ` · ${p.place}` : ""}</strong>
        <small>${every} · ${clock(`2000-01-01T${p.water_time}:00`)} · ${next}</small>
        <small>${ctx.tr("Looked after by {name}", { name: ctx.memberName(p.carer_id) })}</small>
        ${p.notes ? html`<small class="muted">${p.notes}</small>` : ""}</div>
      <div class="side wrap">
        <button class="btn sm" data-action="edit" data-key="${key}">${ctx.tr("Edit")}</button>
        ${deleteButton(ctx, key)}
      </div>
    </li>`;
}

function todayList(ctx, tasks) {
  if (!tasks.length) return empty("Nothing to feed or water today.");
  return html`<ul class="rows compact">${join(tasks.map((t) => html`
    <li class="row ${t.done ? "done" : ""}">
      <span class="bill-icon">${t.what === "water" ? "🪴" : t.icon}</span>
      <div class="main"><strong>${ctx.tr(WHAT[t.what], { name: t.name })}</strong><small>${clock(t.at)}</small></div>
      <div class="side">${t.done ? html`<span class="chip ok">${ctx.tr("done ✓")}</span>` : html`<button class="btn ok sm" data-action="care-done" data-id="${t.reminder_id}" data-at="${t.at}">${ctx.tr("Mark done")}</button>`}</div>
    </li>`))}</ul>`;
}

function headerDoodles(ctx, pets) {
  const kinds = [...new Set(pets.map((p) => p.species).filter((s) => DOODLES[s]))];
  return html`<div class="pet-doodles">${join((kinds.length ? kinds : ["dog", "cat"]).map((s) => doodle(ctx, s)))}<span class="pet-doodle plant-doodle"><img src="/static/img/plant.svg" alt="" width="120" height="120"></span></div>`;
}

export default {
  id: "pets",
  label: "Pets & plants",
  badge: (ctx) => (ctx.extra.pets?.today ?? []).filter((t) => !t.done && new Date(t.at) <= new Date()).length,
  load: (ctx) => ctx.api(url(ctx, "/pets")),
  render(ctx) {
    const data = ctx.extra.pets ?? {};
    const pets = data.pets ?? [];
    const plants = data.plants ?? [];
    return html`
      <div class="cols">
        <div class="grid">
          <div class="card pets-hero">${headerDoodles(ctx, pets)}<h2>${ctx.tr("Today for pets and plants")}</h2>${todayList(ctx, data.today ?? [])}</div>
          <div class="card section"><h2>🐾 ${ctx.tr("Pets")} <small>${pets.length}</small></h2>
            ${pets.length ? html`<ul class="rows">${join(pets.map((p) => petRow(ctx, p)))}</ul>` : empty("No pets yet. Add one and Raag will remind whoever feeds it.")}</div>
          <div class="card section"><h2>🪴 ${ctx.tr("Plants")} <small>${plants.length}</small></h2>
            ${plants.length ? html`<ul class="rows">${join(plants.map((p) => plantRow(ctx, p)))}</ul>` : empty("No plants yet. Add the tulsi or the balcony pots.")}</div>
        </div>
        <div class="grid sticky">
          <div class="card"><h2>${ctx.tr("Add a pet")}</h2><form class="form" data-form="add-pet">${petFields(ctx)}<div class="actions"><button class="btn primary">${ctx.tr("Add pet")}</button><small class="muted">${ctx.tr("Elders are asked on a call, within their call hours.")}</small></div></form></div>
          <div class="card"><h2>${ctx.tr("Add a plant")}</h2><form class="form" data-form="add-plant">${plantFields(ctx)}<div class="actions"><button class="btn primary">${ctx.tr("Add plant")}</button></div></form></div>
        </div>
      </div>`;
  },
  actions: {
    ...sharedActions,
    "pet-sound"(ctx, d, el) {
      el.classList.remove("speaking");
      void el.offsetWidth;
      el.classList.add("speaking");
      if ("speechSynthesis" in window) {
        const say = new SpeechSynthesisUtterance(d.sound);
        say.rate = 1.1;
        say.pitch = d.sound === "Meow!" ? 1.6 : 0.8;
        speechSynthesis.cancel();
        speechSynthesis.speak(say);
      }
    },
    "care-done"(ctx, d, b) {
      ctx.run(() => ctx.api(url(ctx, "/pets/done"), { method: "POST", body: { reminder_id: Number(d.id), at: d.at } }), ctx.tr("Marked done."), b);
    },
    delete(ctx, d, b) {
      const [kind, id] = d.key.split(":");
      ctx.confirming = null;
      ctx.run(() => ctx.api(url(ctx, `/${kind}s/${id}`), { method: "DELETE" }), ctx.tr(kind === "pet" ? "Pet removed." : "Plant removed."), b);
    },
  },
  forms: {
    "add-pet"(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(url(ctx, "/pets"), { method: "POST", body: readPet(f) });
        form.reset();
      }, ctx.tr("Pet added. Reminders are set."));
    },
    "edit-pet"(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(url(ctx, `/pets/${form.dataset.id}`), { method: "PUT", body: readPet(f) });
        ctx.editing = null;
      }, ctx.tr("Saved."));
    },
    "add-plant"(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(url(ctx, "/plants"), { method: "POST", body: readPlant(f) });
        form.reset();
      }, ctx.tr("Plant added. Watering reminders are set."));
    },
    "edit-plant"(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(url(ctx, `/plants/${form.dataset.id}`), { method: "PUT", body: readPlant(f) });
        ctx.editing = null;
      }, ctx.tr("Saved."));
    },
  },
};
