import { dayLabel, html, istDate, join, time12 } from "../lib.js";
import { deleteButton, editActions, empty, isEditing, memberOptions, nameOf, sharedActions } from "./ui.js";
import { hm12 } from "./schedule.js";
import { CUSTOM, bookTarget, catalog, safeUrl } from "./apps.js";
import { handOff, registerHandoff } from "./handoff.js";

const RECORD_KINDS = [["visit", "🩺 Doctor visit"], ["report", "🧪 Test report"], ["prescription", "📄 Prescription"], ["vaccination", "💉 Vaccination"], ["surgery", "🏥 Surgery / admission"], ["other", "📌 Other"]];
const RECORD_ICON = Object.fromEntries(RECORD_KINDS.map(([k, label]) => [k, label.split(" ")[0]]));
const READINGS = {
  bp: { label: "Blood pressure", unit: "mmHg" },
  sugar: { label: "Blood sugar", unit: "mg/dL" },
  pulse: { label: "Pulse", unit: "bpm" },
  spo2: { label: "Oxygen (SpO₂)", unit: "%" },
  weight: { label: "Weight", unit: "kg" },
  temperature: { label: "Temperature", unit: "°F" },
};
const PROFILE = [
  ["blood_group", "Blood group", "B+"], ["allergies", "Allergies", "Penicillin"], ["conditions", "Conditions", "High BP, diabetes"],
  ["doctor_name", "Doctor", "Dr. Meena"], ["doctor_phone", "Doctor's phone", "+91…"], ["hospital", "Hospital", "City Care Hospital"],
  ["emergency_notes", "Emergency notes", "Where tablets are kept, who has a spare key"],
];

const people = (ctx) => ctx.members("elder", "me", "adult");
const selected = (ctx) => people(ctx).find((m) => m.id === ctx.medicalMember) ?? people(ctx).find((m) => m.role === "elder") ?? people(ctx)[0];
const base = (ctx) => `/v1/families/${ctx.familyId}`;
const value = (r) => (r.kind === "bp" ? `${r.systolic}/${r.diastolic}` : `${r.value}`);

function picker(ctx, current) {
  return html`<div class="pills">${join(people(ctx).map((m) => html`<button class="pill" data-action="person" data-id="${m.id}" aria-pressed="${m.id === current.id}">${nameOf(m)}</button>`))}</div>`;
}

function profileCard(ctx, data) {
  const p = data.profile ?? {};
  if (isEditing(ctx, "profile")) {
    return html`<form class="form" data-form="profile">
      ${join(PROFILE.map(([k, label, ph]) => html`<label class="field ${k === "emergency_notes" || k === "conditions" ? "full" : ""}">${label}<input name="${k}" value="${p[k] ?? ""}" placeholder="${ph}"></label>`))}
      <label class="field">Book appointments on<select name="booking_app"><option value="">Family's first choice (Apps)</option>${join(catalog(ctx).map((a) => html`<option value="${a.key}" ${a.key === p.booking_app ? "selected" : ""}>${a.label}</option>`))}<option value="${CUSTOM}" ${p.booking_url && !p.booking_app ? "selected" : ""}>Clinic's own website</option></select></label>
      <label class="field">Booking link<input name="booking_url" type="url" value="${p.booking_url ?? ""}" placeholder="https://… (optional)"></label>
      ${editActions()}
    </form>`;
  }
  const filled = PROFILE.filter(([k]) => p[k]);
  return html`
    ${filled.length ? html`<dl class="facts">${join(filled.map(([k, label]) => html`<div class="${k === "emergency_notes" ? "wide" : ""}"><dt>${label}</dt><dd>${k === "doctor_phone" ? html`<a href="tel:${p[k]}">${p[k]}</a>` : p[k]}</dd></div>`))}</dl>` : empty("No health profile yet. Add blood group, allergies and the doctor's number for emergencies.")}
    <div class="book">
      <strong>📅 Book a consultation</strong>
      <div class="book-actions">
        ${p.doctor_phone ? html`<a class="btn" href="tel:${p.doctor_phone}" data-action="call-doctor">📞 Call ${p.doctor_name || "the doctor"}</a>` : ""}
        <button class="btn primary" data-action="book">Book on ${bookTarget(ctx, p).label} ↗</button>
      </div>
    </div>
    <div class="card-actions"><button class="btn sm" data-action="edit" data-key="profile">${filled.length ? "Edit profile" : "Add profile"}</button></div>`;
}

function medicineRow(ctx, m) {
  const key = `medicine:${m.id}`;
  if (isEditing(ctx, key)) {
    return html`<li class="row editing"><form class="form" data-form="medicine-edit" data-id="${m.id}">
      <label class="field">Medicine<input name="name" value="${m.name}" required></label>
      <label class="field">When<input name="instructions" value="${m.instructions ?? ""}" placeholder="after breakfast"></label>
      <label class="field full">Times<input name="times" value="${(m.times ?? []).join(", ")}" placeholder="09:00, 21:00" required></label>
      ${editActions()}
    </form></li>`;
  }
  return html`<li class="row ${m.active ? "" : "paused"}">
    <div class="main"><strong>💊 ${m.name}</strong><small>${(m.times ?? []).map(hm12).join(", ")}${m.instructions ? ` · ${m.instructions}` : ""}${m.active ? "" : " · stopped"}</small></div>
    <div class="side wrap">${m.active ? html`<button class="btn sm" data-action="edit" data-key="${key}">Edit</button>${deleteButton(ctx, key, "Stop")}` : ""}</div>
  </li>`;
}

function medicinesCard(ctx, data, member) {
  const rows = data.medicines ?? [];
  return html`
    ${rows.length ? html`<ul class="rows">${join(rows.map((m) => medicineRow(ctx, m)))}</ul>` : empty("No medicines yet.")}
    <details class="add" ${rows.length ? "" : "open"}><summary>+ Add a medicine</summary>
      <form class="form" data-form="medicine-add">
        <label class="field">Medicine<input name="name" placeholder="Amlodipine 5 mg" required></label>
        <label class="field">When<input name="instructions" placeholder="after breakfast"></label>
        <label class="field full">Times<input name="times" placeholder="09:00, 21:00" required></label>
        <div class="actions"><button class="btn primary sm">Add medicine</button><small class="muted">${member.role === "elder" ? "She gets a call at these times." : "A notification at these times."}</small></div>
      </form>
    </details>`;
}

function trend(readings) {
  const bp = readings.filter((r) => r.kind === "bp").slice(0, 14).reverse();
  if (bp.length < 2) return "";
  const w = 320, h = 90, lo = 60, hi = 180;
  const x = (i) => Math.round((i / (bp.length - 1)) * (w - 20)) + 10;
  const y = (v) => Math.round(h - ((Math.min(Math.max(v, lo), hi) - lo) / (hi - lo)) * (h - 10)) - 5;
  const line = (k) => bp.map((r, i) => `${x(i)},${y(r[k])}`).join(" ");
  return html`<svg class="trend" viewBox="0 0 ${w} ${h}" role="img" aria-label="Blood pressure trend">
    <rect x="0" y="${y(140)}" width="${w}" height="${y(90) - y(140)}" class="band"></rect>
    <polyline points="${line("systolic")}" class="sys"></polyline><polyline points="${line("diastolic")}" class="dia"></polyline>
  </svg><p class="legend"><span class="sys">● Upper</span> <span class="dia">● Lower</span> <span class="muted">shaded = 90–140</span></p>`;
}

function readingsCard(ctx, data) {
  const readings = data.readings ?? [];
  const latest = Object.keys(READINGS).map((k) => readings.find((r) => r.kind === k)).filter(Boolean);
  const today = ctx.todayIst();
  return html`
    ${latest.length ? html`<div class="stats">${join(latest.map((r) => html`<div class="stat"><div class="v">${value(r)}<small> ${READINGS[r.kind].unit}</small></div><div class="k">${READINGS[r.kind].label} · ${dayLabel(istDate(r.at_ist), today)}</div></div>`))}</div>` : empty("No readings yet. Amma can say them on her evening call, or add one here.")}
    ${trend(readings)}
    ${readings.length ? html`<details class="add"><summary>All readings (${readings.length})</summary><ul class="rows compact">${join(readings.map((r) => html`<li class="row"><div class="main"><strong>${READINGS[r.kind]?.label ?? r.kind}: ${value(r)} ${READINGS[r.kind]?.unit ?? r.unit ?? ""}</strong><small>${dayLabel(istDate(r.at_ist), today)}, ${time12(r.at_ist)}</small></div></li>`))}</ul></details>` : ""}
    <details class="add"><summary>+ Add a reading</summary>
      <form class="form" data-form="reading" data-kind="bp">
        <label class="field">Type<select name="kind" data-sets="kind">${join(Object.entries(READINGS).map(([k, r]) => html`<option value="${k}">${r.label}</option>`))}</select></label>
        <label class="field" data-for-kind="bp">Upper / lower<span class="pair"><input name="systolic" type="number" placeholder="130"><input name="diastolic" type="number" placeholder="85"></span></label>
        <label class="field" data-for-kind="sugar pulse spo2 weight temperature">Value<input name="value" type="number" step="0.1"></label>
        <div class="actions"><button class="btn primary sm">Save reading</button></div>
      </form>
    </details>`;
}

function recordForm(r = {}) {
  return html`
    <label class="field">Type<select name="kind">${join(RECORD_KINDS.map(([k, label]) => html`<option value="${k}" ${k === r.kind ? "selected" : ""}>${label}</option>`))}</select></label>
    <label class="field">Date<input name="on" type="date" value="${r.on ?? ""}" required></label>
    <label class="field">Title<input name="title" value="${r.title ?? ""}" placeholder="BP review" required></label>
    <label class="field">Doctor<input name="doctor" value="${r.doctor ?? ""}" placeholder="optional"></label>
    <label class="field full">Notes<textarea name="notes" rows="2" placeholder="What the doctor said, results, next steps">${r.notes ?? ""}</textarea></label>`;
}

function recordsCard(ctx, data) {
  const rows = data.records ?? [];
  return html`
    ${rows.length ? html`<ol class="timeline">${join(rows.map((r) => {
      const key = `record:${r.id}`;
      if (isEditing(ctx, key)) return html`<li class="editing"><form class="form" data-form="record-edit" data-id="${r.id}">${recordForm(r)}${editActions()}</form></li>`;
      return html`<li><span class="dot">${RECORD_ICON[r.kind] ?? "📌"}</span><div class="main"><strong>${r.title}</strong><small>${r.on}${r.doctor ? ` · ${r.doctor}` : ""}</small>${r.notes ? html`<p>${r.notes}</p>` : ""}</div>
        <div class="side wrap"><button class="btn sm" data-action="edit" data-key="${key}">Edit</button>${deleteButton(ctx, key)}</div></li>`;
    }))}</ol>` : empty("No records yet. Add doctor visits, test reports and prescriptions to keep them in one place.")}
    <details class="add" ${rows.length ? "" : "open"}><summary>+ Add a record</summary>
      <form class="form" data-form="record-add">${recordForm({ on: ctx.todayIst(), kind: "visit" })}<div class="actions"><button class="btn primary sm">Add record</button></div></form>
    </details>`;
}

function body(f, keys) {
  return Object.fromEntries(keys.map((k) => [k, (f.get(k) ?? "").toString().trim() || null]));
}

const timesOf = (f) => String(f.get("times")).split(",").map((t) => t.trim()).filter(Boolean).map((t) => t.padStart(5, "0"));

export default {
  id: "medical",
  label: "Medical records",
  load(ctx) {
    const member = selected(ctx);
    if (!member) return Promise.resolve({});
    ctx.medicalMember = member.id;
    return ctx.api(`${base(ctx)}/members/${member.id}/medical`);
  },
  render(ctx) {
    const member = selected(ctx);
    if (!member) return empty("Add a family member first.");
    const data = ctx.extra.medical ?? {};
    if (data.member_id !== member.id) return html`${picker(ctx, member)}<div class="grid"><div class="card skeleton" style="height:180px"></div></div>`;
    return html`
      ${picker(ctx, member)}
      <div class="cols">
        <div class="grid">
          <div class="card"><h2>🩺 Health profile <small>${nameOf(member)}</small></h2>${profileCard(ctx, data)}</div>
          <div class="card"><h2>📈 Readings</h2>${readingsCard(ctx, data)}</div>
          <div class="card"><h2>🗂️ Visits, reports & prescriptions</h2>${recordsCard(ctx, data)}</div>
        </div>
        <div class="grid sticky">
          <div class="card"><h2>💊 Medicines</h2>${medicinesCard(ctx, data, member)}</div>
        </div>
      </div>`;
  },
  actions: {
    ...sharedActions,
    book(ctx) {
      const member = selected(ctx);
      const p = ctx.extra.medical?.profile ?? {};
      handOff({ type: "booking", member_id: member.id, name: nameOf(member), doctor: p.doctor_name ?? "" }, bookTarget(ctx, p).url);
    },
    "call-doctor"(ctx) {
      const member = selected(ctx);
      const p = ctx.extra.medical?.profile ?? {};
      sessionStorage.setItem("handoff", JSON.stringify({ type: "booking", member_id: member.id, name: nameOf(member), doctor: p.doctor_name ?? "", at: Date.now() }));
    },
    person(ctx, d) {
      ctx.medicalMember = Number(d.id);
      ctx.editing = null;
      ctx.render();
      ctx.refresh();
    },
    delete(ctx, d, b) {
      const [kind, id] = d.key.split(":");
      const path = kind === "medicine" ? `medicines/${id}` : `medical/records/${id}`;
      ctx.confirming = null;
      ctx.run(() => ctx.api(`${base(ctx)}/${path}`, { method: "DELETE" }), kind === "medicine" ? "Medicine stopped. No more reminders for it." : "Record removed.", b);
    },
  },
  forms: {
    profile(ctx, f) {
      ctx.run(async () => {
        const app = f.get("booking_app");
        const values = { ...body(f, PROFILE.map(([k]) => k)), booking_app: app && app !== CUSTOM ? app : null, booking_url: safeUrl(String(f.get("booking_url") || "").trim()) };
        await ctx.api(`${base(ctx)}/members/${ctx.medicalMember}/medical/profile`, { method: "PUT", body: values });
        ctx.editing = null;
      }, "Profile saved.");
    },
    "medicine-add"(ctx, f, form) {
      const clip = ctx.data.clips.find((c) => c.purpose === "medicine_time");
      ctx.run(async () => {
        await ctx.api(`${base(ctx)}/medicines`, { method: "POST", body: { member_id: ctx.medicalMember, name: f.get("name"), instructions: f.get("instructions") || null, times: timesOf(f), opening_clip_id: clip?.id ?? null } });
        form.reset();
        await ctx.api("/v1/tick", { method: "POST" }).catch(() => null);
      }, "Medicine added. Reminders are set.");
    },
    "medicine-edit"(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(`${base(ctx)}/medicines/${form.dataset.id}`, { method: "PATCH", body: { name: f.get("name"), instructions: f.get("instructions") || null, times: timesOf(f) } });
        ctx.editing = null;
      }, "Medicine updated. Reminder times changed.");
    },
    reading(ctx, f, form) {
      const kind = f.get("kind");
      const reading = kind === "bp"
        ? { systolic: Number(f.get("systolic")), diastolic: Number(f.get("diastolic")) }
        : { value: Number(f.get("value")) };
      ctx.run(async () => {
        await ctx.api(`${base(ctx)}/readings`, { method: "POST", body: { member_id: ctx.medicalMember, kind, ...reading } });
        form.reset();
        form.dataset.kind = "bp";
      }, "Reading saved.");
    },
    "record-add"(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(`${base(ctx)}/medical/records`, { method: "POST", body: { member_id: ctx.medicalMember, kind: f.get("kind"), ...body(f, ["title", "on", "doctor", "notes"]) } });
        form.reset();
      }, "Record added.");
    },
    "record-edit"(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(`${base(ctx)}/medical/records/${form.dataset.id}`, { method: "PATCH", body: { kind: f.get("kind"), ...body(f, ["title", "on", "doctor", "notes"]) } });
        ctx.editing = null;
      }, "Record updated.");
    },
  },
};

registerHandoff("booking", {
  question: (b) => `Did you book an appointment for ${b.name}?`,
  fields: (b, ctx) => html`
    <label class="field">Date<input name="on" type="date" value="${ctx.todayIst()}" required></label>
    <label class="field">Time<input name="time" type="time" value="10:00" required></label>
    <label class="field">With<input name="doctor" value="${b.doctor}" placeholder="Doctor or clinic"></label>
    <label class="field">Remind<select name="reminded">${memberOptions(ctx.members("elder", "me", "adult"), b.member_id)}</select></label>`,
  yes: "Yes, add a reminder",
  done: "Appointment saved. Reminders the day before and that morning.",
  async confirm(ctx, b, f) {
    const reminded = Number(f.get("reminded"));
    const isElder = ctx.members("elder").some((m) => m.id === reminded);
    const doctor = String(f.get("doctor") || "").trim();
    await ctx.api(`/v1/families/${ctx.familyId}/reminders`, {
      method: "POST",
      body: {
        for_member_id: b.member_id,
        reminded_member_id: reminded,
        kind: "appointment",
        title: `Doctor appointment at ${hm12(f.get("time"))}${doctor ? ` with ${doctor}` : ""}`,
        channel: isElder ? "call" : "notification",
        done_rule: isElder ? "ack" : "tap",
        schedule: { type: "lead", due: f.get("on"), offsets_days: [1, 0], time: "08:00" },
      },
    });
    await ctx.api(`/v1/families/${ctx.familyId}/medical/records`, {
      method: "POST",
      body: { member_id: b.member_id, kind: "visit", title: "Appointment booked", on: f.get("on"), doctor: doctor || null, notes: `At ${hm12(f.get("time"))}` },
    });
  },
});
