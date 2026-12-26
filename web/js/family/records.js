import { blobUrl, html, istDate, join, toast } from "../lib.js";
import { deleteButton, empty, memberOptions, nameOf, sharedActions, tr } from "./ui.js";

const KINDS = [
  ["prescription", "📝", "Prescription"],
  ["lab_report", "🧪", "Lab report"],
  ["discharge", "🏥", "Discharge summary"],
  ["other", "📄", "Other"],
];
const STATUS = { reading: ["warn", "Sarvam is reading it…"], read: ["ok", "Read"], unread: ["", "Kept, not read yet"], failed: ["bad", "Could not be read"] };
const MAX_BYTES = 6_000_000;
const url = (ctx, tail = "") => `/v1/families/${ctx.familyId}/documents${tail}`;
const kindOf = (id) => KINDS.find(([k]) => k === id) ?? KINDS[3];
const whoFor = (ctx) => ctx.members("elder", "me", "adult");
const docOf = (ctx, d) => (ctx.extra.records ?? []).find((x) => x.id === Number(d.doc));
const personOf = (ctx, doc) => ctx.data.members.find((m) => m.id === doc?.member_id);
const addMedicine = (ctx, body) => ctx.api(`/v1/families/${ctx.familyId}/medicines`, { method: "POST", body });

function uploadCard(ctx) {
  const people = whoFor(ctx);
  if (!people.length) return empty("Add a family member first.");
  return html`
    <form class="form" data-form="doc-upload">
      <label class="field">${ctx.tr("Whose document")}<select name="member_id">${memberOptions(people, ctx.members("elder")[0]?.id)}</select></label>
      <label class="field">${ctx.tr("What it is")}<select name="kind">${join(KINDS.map(([k, icon, label]) => html`<option value="${k}">${icon} ${ctx.tr(label)}</option>`))}</select></label>
      <label class="field full">${ctx.tr("PDF or photo (up to 6 MB)")}<input name="file" type="file" accept="application/pdf,image/jpeg,image/png,image/webp" capture="environment" required></label>
      <div class="actions"><button class="btn primary">📤 ${ctx.tr("Upload and read")}</button></div>
    </form>
    <p class="muted"><small>${ctx.tr("Sarvam Document AI reads the paper. Nothing is added to her medicines until you tap.")}</small></p>`;
}

function testLine(ctx, t) {
  const mark = t.flag === "high" ? "🔺" : t.flag === "low" ? "🔻" : "";
  const range = t.reference_range ? ctx.tr("normal {range}", { range: t.reference_range }) : "";
  return html`<li class="doc-test ${t.flag ?? ""}"><span>${mark} <strong>${t.name}</strong></span><span>${t.value ?? ""} ${t.unit ?? ""}</span><small class="muted">${range}</small></li>`;
}

function loopState(ctx, r) {
  const taken = r.due ? ctx.tr("Taken {taken} of {due}", { taken: r.taken, due: r.due }) : ctx.tr("No dose due yet");
  return html`<span class="doc-loop"><span class="chip ok">✓ ${ctx.tr("Reminders at {times}", { times: r.times.join(", ") })}</span><span class="chip ${r.due && r.taken < r.due ? "warn" : ""}">💊 ${taken}</span></span>`;
}

function medicineLine(ctx, doc, m) {
  const when = [m.dose, m.when, m.duration].filter(Boolean).join(" · ");
  const action = m.reminder
    ? loopState(ctx, m.reminder)
    : m.on_list
    ? html`<span class="chip ok">✓ ${ctx.tr("Already in her reminders")}</span>`
    : html`<button class="btn sm primary" data-action="doc-add-medicine" data-doc="${doc.id}" data-name="${m.name}">➕ ${ctx.tr("Add to reminders")}</button>`;
  return html`<li class="row"><div class="main"><strong>💊 ${m.name}</strong><small>${when}${m.times.length ? ` · ${m.times.join(", ")}` : ""}</small></div><div class="side">${action}</div></li>`;
}

function insightsBlock(ctx, doc) {
  const ins = doc.insights;
  const alerts = ins.out_of_range.length
    ? html`<div class="doc-flag"><strong>⚠️ ${ctx.count(ins.out_of_range.length, "{n} result outside the normal range", "{n} results outside the normal range")}</strong>
        <ul class="doc-tests">${join(ins.out_of_range.map((t) => testLine(ctx, t)))}</ul></div>`
    : ins.tests.length ? html`<p class="chip ok">✓ ${ctx.tr("All results are in the normal range")}</p>` : "";
  const normal = ins.tests.filter((t) => t.flag !== "high" && t.flag !== "low");
  return html`
    ${alerts}
    ${normal.length ? html`<details><summary>${ctx.count(normal.length, "{n} other result", "{n} other results")}</summary><ul class="doc-tests">${join(normal.map((t) => testLine(ctx, t)))}</ul></details>` : ""}
    ${ins.medicines.length ? html`<h3>${ctx.tr("Medicines on this paper")}</h3><ul class="rows">${join(ins.medicines.map((m) => medicineLine(ctx, doc, m)))}</ul>` : ""}
    ${ins.medicines.filter((m) => !m.on_list).length > 1 ? html`<div class="actions"><button class="btn primary" data-action="doc-add-all" data-doc="${doc.id}">➕ ${ctx.tr("Add all to reminders")}</button></div>` : ""}
    ${ins.not_on_prescription.length ? html`<p class="doc-note">🩺 ${ctx.tr("Not on this prescription: {names}. Ask the doctor whether to continue.", { names: ins.not_on_prescription.join(", ") })}</p>` : ""}
    ${doc.diagnoses.length ? html`<p><strong>${ctx.tr("Diagnosis")}:</strong> ${doc.diagnoses.join("; ")}</p>` : ""}
    ${doc.advice.length ? html`<p><strong>${ctx.tr("Doctor's advice")}:</strong> ${doc.advice.join("; ")}</p>` : ""}
    ${doc.follow_up ? html`<p>📅 <strong>${ctx.tr("Follow-up")}:</strong> ${doc.follow_up}</p>` : ""}
    ${ins.unsure.length ? html`<p class="muted"><small>🔎 ${ctx.count(ins.unsure.length, "{n} detail was hard to read. Check it against the paper.", "{n} details were hard to read. Check them against the paper.")}</small></p>` : ""}`;
}

function explainButton(ctx, doc) {
  const person = personOf(ctx, doc);
  if (!doc.insights || person?.role !== "elder") return "";
  const today = doc.explained_at && istDate(doc.explained_at) === istDate(new Date().toISOString());
  if (today) return html`<span class="chip ok">🩺 ${ctx.tr("Explained today")}</span>`;
  return html`<button class="btn sm primary" data-action="doc-explain" data-doc="${doc.id}">🩺 ${ctx.tr("Explain to {name}", { name: nameOf(person) })}</button>`;
}

const medicineBody = (doc, m) => ({
  member_id: doc.member_id,
  name: m.name,
  instructions: m.when || null,
  times: m.times.length ? m.times : ["09:00"],
  document_id: doc.id,
});

function documentCard(ctx, doc) {
  const [, icon, label] = kindOf(doc.kind);
  const [tone, word] = STATUS[doc.status] ?? STATUS.unread;
  const person = personOf(ctx, doc);
  const meta = [person && nameOf(person), doc.doctor, doc.hospital, doc.date].filter(Boolean).join(" · ");
  return html`
    <div class="card doc-card">
      <h2>${icon} ${ctx.tr(label)} <small>${doc.filename}</small> <span class="chip ${tone}">${ctx.tr(word)}</span></h2>
      ${meta ? html`<p class="muted">${meta}</p>` : ""}
      ${doc.insights ? insightsBlock(ctx, doc) : ""}
      <div class="actions">
        ${explainButton(ctx, doc)}
        ${doc.has_file ? html`<button class="btn sm" data-action="doc-open" data-doc="${doc.id}">👁️ ${ctx.tr("View the file")}</button>` : ""}
        ${deleteButton(ctx, `doc:${doc.id}`)}
      </div>
    </div>`;
}

const readFile = (file) => new Promise((resolve, reject) => {
  const reader = new FileReader();
  reader.onload = () => resolve(reader.result);
  reader.onerror = () => reject(new Error(tr("The file could not be read.")));
  reader.readAsDataURL(file);
});

export default {
  id: "records",
  label: "Records & insights",
  load: (ctx) => ctx.api(url(ctx)),
  render(ctx) {
    const docs = ctx.extra.records ?? [];
    return html`
      <div class="cols">
        <div class="grid">${docs.length ? join(docs.map((d) => documentCard(ctx, d))) : html`<div class="card">${empty("No documents yet. Upload a prescription or a lab report.")}</div>`}</div>
        <div class="grid sticky"><div class="card"><h2>📤 ${ctx.tr("Add a document")}</h2>${uploadCard(ctx)}</div></div>
      </div>`;
  },
  actions: {
    ...sharedActions,
    "doc-add-medicine"(ctx, d, b) {
      const doc = docOf(ctx, d);
      const m = doc?.insights?.medicines.find((x) => x.name === d.name);
      if (!m) return;
      const body = medicineBody(doc, m);
      ctx.run(
        () => addMedicine(ctx, body),
        ctx.tr("Added at {times}. Change the time in Medical if needed.", { times: body.times.join(", ") }),
        b,
      );
    },
    "doc-add-all"(ctx, d, b) {
      const doc = docOf(ctx, d);
      const todo = (doc?.insights?.medicines ?? []).filter((m) => !m.on_list);
      if (!todo.length) return;
      ctx.run(async () => {
        for (const m of todo) await addMedicine(ctx, medicineBody(doc, m));
      }, ctx.count(todo.length, "Added {n} medicine to reminders.", "Added {n} medicines to reminders."), b);
    },
    "doc-explain"(ctx, d, b) {
      const doc = docOf(ctx, d);
      const person = personOf(ctx, doc);
      if (!person) return;
      ctx.run(() => ctx.api(url(ctx, `/${doc.id}/explain`), { method: "POST" }), ctx.tr("Sent to {name}'s page, in their language.", { name: nameOf(person) }), b);
    },
    async "doc-open"(ctx, d) {
      const link = await blobUrl(url(ctx, `/${d.doc}/file`)).catch(() => null);
      if (!link) return toast(ctx.tr("The file could not be opened."));
      window.open(link, "_blank", "noopener");
    },
    delete(ctx, d, b) {
      ctx.confirming = null;
      ctx.run(() => ctx.api(url(ctx, `/${d.key.split(":")[1]}`), { method: "DELETE" }), ctx.tr("Document removed."), b);
    },
  },
  forms: {
    "doc-upload"(ctx, f, form) {
      const file = f.get("file");
      if (!file?.size) return;
      if (file.size > MAX_BYTES) return toast(ctx.tr("The file is too large; keep it under 6 MB."));
      ctx.run(async () => {
        const data = await readFile(file);
        await ctx.api(url(ctx), { method: "POST", body: { member_id: Number(f.get("member_id")), kind: f.get("kind"), filename: file.name, file: data } });
        form.reset();
      }, ctx.tr("Uploaded. Sarvam is reading it now."));
    },
  },
};
