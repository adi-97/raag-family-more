import { dayLabel, html, istDate, join, time12 } from "../lib.js";
import { deleteButton, editActions, empty, isEditing, memberOptions, nameOf, sharedActions } from "./ui.js";
import { hm12 } from "./schedule.js";
import { CUSTOM, bookTarget, catalog, safeUrl } from "./apps.js";
import { handOff, registerHandoff } from "./handoff.js";

const RECORD_KINDS = [["visit", "🩺 Doctor visit"], ["report", "🧪 Test report"], ["prescription", "📄 Prescription"], ["vaccination", "💉 Vaccination"], ["surgery", "🏥 Surgery / admission"], ["other", "📌 Other"]];
const RECORD_ICON = Object.fromEntries(RECORD_KINDS.map(([k, label]) => [k, label.split(" ")[0]]));
const value1 = (cls = "sys") => [{ key: "value", cls }];
const READINGS = {
  bp: { label: "Blood pressure", unit: "mmHg", lo: 60, hi: 190, band: [90, 140], series: [{ key: "systolic", cls: "sys", label: "Upper" }, { key: "diastolic", cls: "dia", label: "Lower" }] },
  sugar: { label: "Blood sugar", unit: "mg/dL", lo: 50, hi: 280, band: [70, 180], series: value1() },
  pulse: { label: "Pulse", unit: "bpm", lo: 40, hi: 140, band: [60, 100], series: value1() },
  spo2: { label: "Oxygen (SpO₂)", unit: "%", lo: 85, hi: 100, band: [94, 100], series: value1("dia") },
  weight: { label: "Weight", unit: "kg", lo: 35, hi: 110, band: (pts) => [Math.max(20, Math.round(pts[0].value - 3)), Math.round(pts[0].value + 3)], series: value1() },
  temperature: { label: "Temperature", unit: "°F", lo: 94, hi: 104, band: [97, 99.5], series: value1() },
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
      ${join(PROFILE.map(([k, label, ph]) => html`<label class="field ${k === "emergency_notes" || k === "conditions" ? "full" : ""}">${ctx.tr(label)}<input name="${k}" value="${p[k] ?? ""}" placeholder="${ctx.tr(ph)}"></label>`))}
      <label class="field">${ctx.tr("Book appointments on")}<select name="booking_app"><option value="">${ctx.tr("Family's first choice (Apps)")}</option>${join(catalog(ctx).map((a) => html`<option value="${a.key}" ${a.key === p.booking_app ? "selected" : ""}>${a.label}</option>`))}<option value="${CUSTOM}" ${p.booking_url && !p.booking_app ? "selected" : ""}>${ctx.tr("Clinic's own website")}</option></select></label>
      <label class="field">${ctx.tr("Booking link")}<input name="booking_url" type="url" value="${p.booking_url ?? ""}" placeholder="${ctx.tr("https://… (optional)")}"></label>
      ${editActions()}
    </form>`;
  }
  const filled = PROFILE.filter(([k]) => p[k]);
  return html`
    ${filled.length ? html`<dl class="facts">${join(filled.map(([k, label]) => html`<div class="${k === "emergency_notes" ? "wide" : ""}"><dt>${ctx.tr(label)}</dt><dd>${k === "doctor_phone" ? html`<a href="tel:${p[k]}">${p[k]}</a>` : p[k]}</dd></div>`))}</dl>` : empty(ctx.tr("No health profile yet. Add blood group, allergies and the doctor's number for emergencies."))}
    <div class="book">
      <strong>📅 ${ctx.tr("Book a consultation")}</strong>
      <div class="book-actions">
        ${p.doctor_phone ? html`<a class="btn" href="tel:${p.doctor_phone}" data-action="call-doctor">📞 ${ctx.tr("Call {doctor}", { doctor: p.doctor_name || ctx.tr("the doctor") })}</a>` : ""}
        <button class="btn primary" data-action="book">${ctx.tr("Book on {app}", { app: bookTarget(ctx, p).label })} ↗</button>
      </div>
    </div>
    <div class="card-actions"><button class="btn sm" data-action="edit" data-key="profile">${ctx.tr(filled.length ? "Edit profile" : "Add profile")}</button></div>`;
}

function stock(ctx, m) {
  const left = m.tablets_left == null ? html`<span class="muted">${ctx.tr("Tablet count not set")}</span>` : html`${ctx.tr("{tablets} tablets · about {days} days left", { tablets: m.tablets_left, days: m.days_left })}${m.running_low ? html` <span class="chip bad">${ctx.tr("Running low")}</span>` : ""}`;
  return html`<form class="stock" data-form="medicine-refill" data-id="${m.id}">
    <small>${left}</small>
    <input name="tablets" type="number" min="1" max="1000" placeholder="${ctx.tr("Bought")}" aria-label="${ctx.tr("Tablets bought")}" required>
    <button class="btn sm">${ctx.tr("Add tablets")}</button>
  </form>`;
}

function medicineRow(ctx, m) {
  const key = `medicine:${m.id}`;
  if (isEditing(ctx, key)) {
    return html`<li class="row editing"><form class="form" data-form="medicine-edit" data-id="${m.id}">
      <label class="field">${ctx.tr("Medicine")}<input name="name" value="${m.name}" required></label>
      <label class="field">${ctx.tr("When")}<input name="instructions" value="${m.instructions ?? ""}" placeholder="${ctx.tr("after breakfast")}"></label>
      <label class="field">${ctx.tr("Times")}<input name="times" value="${(m.times ?? []).join(", ")}" placeholder="09:00, 21:00" required></label>
      <label class="field">${ctx.tr("Tablets left")}<input name="tablets_left" type="number" min="0" max="1000" value="${m.tablets_left ?? ""}"></label>
      ${editActions()}
    </form></li>`;
  }
  const buttons = m.active
    ? html`<button class="btn sm" data-action="edit" data-key="${key}">${ctx.tr("Edit")}</button>${deleteButton(ctx, key, "Stop")}`
    : html`<button class="btn sm" data-action="restart-medicine" data-id="${m.id}">${ctx.tr("Restart")}</button>${deleteButton(ctx, `purge:${m.id}`, "Delete for good")}`;
  return html`<li class="row ${m.active ? "" : "paused"}">
    <div class="main"><strong>💊 ${m.name}</strong><small>${(m.times ?? []).map(hm12).join(", ")}${m.instructions ? ` · ${m.instructions}` : ""}${m.active ? "" : ` · ${ctx.tr("stopped")}`}</small>${m.active ? stock(ctx, m) : ""}</div>
    <div class="side wrap">${buttons}</div>
  </li>`;
}

function medicinesCard(ctx, data, member) {
  const rows = data.medicines ?? [];
  return html`
    ${rows.length ? html`<ul class="rows">${join(rows.map((m) => medicineRow(ctx, m)))}</ul>` : empty(ctx.tr("No medicines yet."))}
    <details class="add" ${rows.length ? "" : "open"}><summary>+ ${ctx.tr("Add a medicine")}</summary>
      <form class="form" data-form="medicine-add">
        <label class="field">${ctx.tr("Medicine")}<input name="name" placeholder="Amlodipine 5 mg" required></label>
        <label class="field">${ctx.tr("When")}<input name="instructions" placeholder="${ctx.tr("after breakfast")}"></label>
        <label class="field">${ctx.tr("Times")}<input name="times" placeholder="09:00, 21:00" required></label>
        <label class="field">${ctx.tr("Tablets in hand")}<input name="tablets_left" type="number" min="0" max="1000"></label>
        <div class="actions"><button class="btn primary sm">${ctx.tr("Add medicine")}</button><small class="muted">${ctx.tr(member.role === "elder" ? "She gets a call at these times." : "A notification at these times.")}</small></div>
      </form>
    </details>`;
}

function vitalChart(ctx, kind, readings) {
  const cfg = READINGS[kind];
  const rows = readings.filter((r) => r.kind === kind);
  const pts = rows.slice(0, 14).reverse();
  if (!pts.length) return "";
  const [bandLo, bandHi] = typeof cfg.band === "function" ? cfg.band(pts) : cfg.band;
  const nums = pts.flatMap((r) => cfg.series.map((s) => Number(r[s.key])));
  const lo = Math.min(cfg.lo, bandLo, ...nums);
  const hi = Math.max(cfg.hi, bandHi, ...nums);
  const span = Math.max(hi - lo, 1);
  const w = 320, h = 90;
  const x = (i) => (pts.length === 1 ? Math.round(w / 2) : Math.round((i / (pts.length - 1)) * (w - 20)) + 10);
  const y = (v) => Math.round(h - ((Math.min(Math.max(v, lo), hi) - lo) / span) * (h - 14)) - 7;
  const line = (k) => pts.map((r, i) => `${x(i)},${y(r[k])}`).join(" ");
  const bandTop = y(bandHi);
  const bandHeight = Math.max(y(bandLo) - bandTop, 2);
  const primary = cfg.series[0];
  const flagged = pts.some((r) => r.flag);
  const singleDots = pts.length === 1
    ? cfg.series
        .filter((s) => s !== primary || !pts[0].flag)
        .map((s) => html`<circle cx="${x(0)}" cy="${y(pts[0][s.key])}" r="3.5" class="point-dot ${s.cls}"></circle>`)
    : [];
  const flagDots = pts
    .map((r, i) => (r.flag ? html`<circle cx="${x(i)}" cy="${y(r[primary.key])}" r="4.5" class="threshold-dot ${r.flag}"><title>${value(r)} ${cfg.unit}</title></circle>` : ""))
    .filter(Boolean);
  return html`<div class="trend-block" data-vital="${kind}">
    <div class="trend-head">
      <strong>${ctx.tr(cfg.label)}</strong>
      <span class="trend-latest">${ctx.tr("Latest: {value}", { value: `${value(rows[0])} ${cfg.unit}` })}</span>
    </div>
    <svg class="trend" viewBox="0 0 ${w} ${h}" role="img" aria-label="${ctx.tr("{vital} trend", { vital: ctx.tr(cfg.label) })}">
      <rect x="0" y="${bandTop}" width="${w}" height="${bandHeight}" class="band"></rect>
      ${pts.length > 1 ? join(cfg.series.map((s) => html`<polyline points="${line(s.key)}" class="${s.cls}"></polyline>`)) : ""}
      ${join([...singleDots, ...flagDots])}
    </svg>
    <p class="legend">
      ${join(cfg.series.filter((s) => s.label).map((s) => html`<span class="${s.cls}">● ${ctx.tr(s.label)}</span>`))}
      <span class="muted">${ctx.tr("normal {low}–{high} {unit}", { low: bandLo, high: bandHi, unit: cfg.unit })}</span>
      ${flagged ? html`<span class="flag-key">● ${ctx.tr("Alert threshold")}</span>` : ""}
    </p>
  </div>`;
}

function csvCell(v) {
  const s = String(v ?? "");
  return /[",\r\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s;
}

function downloadReadingsCsv(ctx) {
  const rows = ctx.extra.medical?.readings ?? [];
  if (!rows.length) return;
  const member = selected(ctx);
  const header = ["at_ist", "kind", "reading", "systolic", "diastolic", "value", "unit"];
  const lines = [
    header.join(","),
    ...rows.map((r) => [r.at_ist, r.kind, value(r), r.systolic ?? "", r.diastolic ?? "", r.value ?? "", r.unit ?? READINGS[r.kind]?.unit ?? ""].map(csvCell).join(",")),
  ];
  const blob = new Blob([`\uFEFF${lines.join("\r\n")}\r\n`], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  const slug = (member ? nameOf(member) : "member").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "member";
  link.href = url;
  link.download = `readings-${slug}-${ctx.todayIst()}.csv`;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  ctx.toast(ctx.tr("CSV downloaded."));
}

function readingsCard(ctx, data) {
  const readings = data.readings ?? [];
  const latest = Object.keys(READINGS).map((k) => readings.find((r) => r.kind === k)).filter(Boolean);
  const charts = Object.keys(READINGS).map((k) => vitalChart(ctx, k, readings)).filter(Boolean);
  const today = ctx.todayIst();
  return html`
    ${latest.length ? html`<div class="stats">${join(latest.map((r) => html`<div class="stat"><div class="v">${value(r)}<small> ${READINGS[r.kind].unit}</small></div><div class="k">${ctx.tr(READINGS[r.kind].label)} · ${dayLabel(istDate(r.at_ist), today)}</div></div>`))}</div>` : empty(ctx.tr("No readings yet. {elder} can say them on her evening call, or add one here."))}
    ${charts.length ? html`<div class="trend-list">${join(charts)}</div>` : ""}
    ${readings.length ? html`<details class="add"><summary>${ctx.tr("All readings")} · ${ctx.count(readings.length, "{n} reading", "{n} readings")}</summary><ul class="rows compact">${join(readings.map((r) => html`<li class="row"><div class="main"><strong>${READINGS[r.kind] ? ctx.tr(READINGS[r.kind].label) : r.kind}: ${value(r)} ${READINGS[r.kind]?.unit ?? r.unit ?? ""}</strong><small>${dayLabel(istDate(r.at_ist), today)}, ${time12(r.at_ist)}</small></div></li>`))}</ul></details>` : ""}
    <details class="add"><summary>+ ${ctx.tr("Add a reading")}</summary>
      <form class="form" data-form="reading" data-kind="bp">
        <label class="field">${ctx.tr("Type")}<select name="kind" data-sets="kind">${join(Object.entries(READINGS).map(([k, r]) => html`<option value="${k}">${ctx.tr(r.label)}</option>`))}</select></label>
        <label class="field" data-for-kind="bp">${ctx.tr("Upper / lower")}<span class="pair"><input name="systolic" type="number" placeholder="130"><input name="diastolic" type="number" placeholder="85"></span></label>
        <label class="field" data-for-kind="sugar pulse spo2 weight temperature">${ctx.tr("Value")}<input name="value" type="number" step="0.1"></label>
        <div class="actions"><button class="btn primary sm">${ctx.tr("Save reading")}</button></div>
      </form>
    </details>`;
}

function recordForm(ctx, r = {}) {
  return html`
    <label class="field">${ctx.tr("Type")}<select name="kind">${join(RECORD_KINDS.map(([k, label]) => html`<option value="${k}" ${k === r.kind ? "selected" : ""}>${ctx.tr(label)}</option>`))}</select></label>
    <label class="field">${ctx.tr("Date")}<input name="on" type="date" value="${r.on ?? ""}" required></label>
    <label class="field">${ctx.tr("Title")}<input name="title" value="${r.title ?? ""}" placeholder="${ctx.tr("BP review")}" required></label>
    <label class="field">${ctx.tr("Doctor")}<input name="doctor" value="${r.doctor ?? ""}" placeholder="${ctx.tr("optional")}"></label>
    <label class="field full">${ctx.tr("Notes")}<textarea name="notes" rows="2" placeholder="${ctx.tr("What the doctor said, results, next steps")}">${r.notes ?? ""}</textarea></label>`;
}

function recordsCard(ctx, data) {
  const rows = data.records ?? [];
  return html`
    ${rows.length ? html`<ol class="timeline">${join(rows.map((r) => {
      const key = `record:${r.id}`;
      if (isEditing(ctx, key)) return html`<li class="editing"><form class="form" data-form="record-edit" data-id="${r.id}">${recordForm(ctx, r)}${editActions()}</form></li>`;
      return html`<li><span class="dot">${RECORD_ICON[r.kind] ?? "📌"}</span><div class="main"><strong>${r.title}</strong><small>${r.on}${r.doctor ? ` · ${r.doctor}` : ""}</small>${r.notes ? html`<p>${r.notes}</p>` : ""}</div>
        <div class="side wrap"><button class="btn sm" data-action="edit" data-key="${key}">${ctx.tr("Edit")}</button>${deleteButton(ctx, key, ctx.tr("Delete"))}</div></li>`;
    }))}</ol>` : empty(ctx.tr("No records yet. Add doctor visits, test reports and prescriptions to keep them in one place."))}
    <details class="add" ${rows.length ? "" : "open"}><summary>+ ${ctx.tr("Add a record")}</summary>
      <form class="form" data-form="record-add">${recordForm(ctx, { on: ctx.todayIst(), kind: "visit" })}<div class="actions"><button class="btn primary sm">${ctx.tr("Add record")}</button></div></form>
    </details>`;
}

function body(f, keys) {
  return Object.fromEntries(keys.map((k) => [k, (f.get(k) ?? "").toString().trim() || null]));
}

const tablets = (f) => (f.get("tablets_left") === "" || f.get("tablets_left") == null ? null : Number(f.get("tablets_left")));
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
    if (!member) return empty(ctx.tr("Add a family member first."));
    const data = ctx.extra.medical ?? {};
    if (data.member_id !== member.id) return html`${picker(ctx, member)}<div class="grid"><div class="card skeleton" style="height:180px"></div></div>`;
    return html`
      ${picker(ctx, member)}
      <div class="cols">
        <div class="grid">
          <div class="card"><h2>🩺 ${ctx.tr("Health profile")} <small>${nameOf(member)}</small></h2>${profileCard(ctx, data)}</div>
          <div class="card"><h2>📈 ${ctx.tr("Readings")} ${(data.readings ?? []).length ? html`<button class="btn sm" type="button" data-action="download-csv">⬇ ${ctx.tr("Download CSV")}</button>` : ""}</h2>${readingsCard(ctx, data)}</div>
          <div class="card"><h2>🗂️ ${ctx.tr("Visits, reports & prescriptions")}</h2>${recordsCard(ctx, data)}</div>
        </div>
        <div class="grid sticky">
          <div class="card"><h2>💊 ${ctx.tr("Medicines")}</h2>${medicinesCard(ctx, data, member)}</div>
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
    "download-csv"(ctx) {
      downloadReadingsCsv(ctx);
    },
    "restart-medicine"(ctx, d, b) {
      ctx.confirming = null;
      ctx.run(() => ctx.api(`${base(ctx)}/medicines/${d.id}`, { method: "PATCH", body: { active: true } }), ctx.tr("Medicine restarted. Reminders are active again."), b);
    },
    delete(ctx, d, b) {
      const [kind, id] = d.key.split(":");
      const path = kind === "medicine" ? `medicines/${id}` : kind === "purge" ? `medicines/${id}/purge` : `medical/records/${id}`;
      const msg = kind === "medicine"
        ? "Medicine stopped. No more reminders for it."
        : kind === "purge"
          ? "Medicine deleted."
          : "Record removed.";
      ctx.confirming = null;
      ctx.run(() => ctx.api(`${base(ctx)}/${path}`, { method: "DELETE" }), ctx.tr(msg), b);
    },
  },
  forms: {
    profile(ctx, f) {
      ctx.run(async () => {
        const app = f.get("booking_app");
        const values = { ...body(f, PROFILE.map(([k]) => k)), booking_app: app && app !== CUSTOM ? app : null, booking_url: safeUrl(String(f.get("booking_url") || "").trim()) };
        await ctx.api(`${base(ctx)}/members/${ctx.medicalMember}/medical/profile`, { method: "PUT", body: values });
        ctx.editing = null;
      }, ctx.tr("Profile saved."));
    },
    "medicine-add"(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(`${base(ctx)}/medicines`, { method: "POST", body: { member_id: ctx.medicalMember, name: f.get("name"), instructions: f.get("instructions") || null, times: timesOf(f), tablets_left: tablets(f) } });
        form.reset();
        await ctx.api("/v1/tick", { method: "POST" }).catch(() => null);
      }, ctx.tr("Medicine added. Reminders are set."));
    },
    "medicine-refill"(ctx, f, form) {
      ctx.run(() => ctx.api(`${base(ctx)}/medicines/${form.dataset.id}/refill`, { method: "POST", body: { tablets: Number(f.get("tablets")) } }), ctx.tr("Tablets added."));
    },
    "medicine-edit"(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(`${base(ctx)}/medicines/${form.dataset.id}`, { method: "PATCH", body: { name: f.get("name"), instructions: f.get("instructions") || null, times: timesOf(f), tablets_left: tablets(f) } });
        ctx.editing = null;
      }, ctx.tr("Medicine updated. Reminder times changed."));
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
      }, ctx.tr("Reading saved."));
    },
    "record-add"(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(`${base(ctx)}/medical/records`, { method: "POST", body: { member_id: ctx.medicalMember, kind: f.get("kind"), ...body(f, ["title", "on", "doctor", "notes"]) } });
        form.reset();
      }, ctx.tr("Record added."));
    },
    "record-edit"(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api(`${base(ctx)}/medical/records/${form.dataset.id}`, { method: "PATCH", body: { kind: f.get("kind"), ...body(f, ["title", "on", "doctor", "notes"]) } });
        ctx.editing = null;
      }, ctx.tr("Record updated."));
    },
  },
};

registerHandoff("booking", {
  question: (b, ctx) => ctx.tr("Did you book an appointment for {name}?", { name: b.name }),
  fields: (b, ctx) => html`
    <label class="field">${ctx.tr("Date")}<input name="on" type="date" value="${ctx.todayIst()}" required></label>
    <label class="field">${ctx.tr("Time")}<input name="time" type="time" value="10:00" required></label>
    <label class="field">${ctx.tr("With")}<input name="doctor" value="${b.doctor}" placeholder="${ctx.tr("Doctor or clinic")}"></label>
    <label class="field">${ctx.tr("Remind")}<select name="reminded">${memberOptions(ctx.members("elder", "me", "adult"), b.member_id)}</select></label>`,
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
        title: doctor ? ctx.tr("Doctor appointment at {time} with {doctor}", { time: hm12(f.get("time")), doctor }) : ctx.tr("Doctor appointment at {time}", { time: hm12(f.get("time")) }),
        channel: isElder ? "call" : "notification",
        done_rule: isElder ? "ack" : "tap",
        schedule: { type: "lead", due: f.get("on"), offsets_days: [1, 0], time: "08:00" },
      },
    });
    await ctx.api(`/v1/families/${ctx.familyId}/medical/records`, {
      method: "POST",
      body: { member_id: b.member_id, kind: "visit", title: ctx.tr("Appointment booked"), on: f.get("on"), doctor: doctor || null, notes: ctx.tr("At {time}", { time: hm12(f.get("time")) }) },
    });
  },
});
