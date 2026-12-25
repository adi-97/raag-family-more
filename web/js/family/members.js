import { html, join, raw, toast } from "../lib.js";
import { languageName, pickerOptions } from "../languages.js";
import { deleteButton, editActions, isEditing, memberOptions, nameOf, sharedActions } from "./ui.js";

const ROLE = { me: "You", adult: "Adult", elder: "Parent Raag calls", child: "Child", relative: "Close relative" };

const CHOICES = [
  { role: "elder", icon: "👵", title: "A parent Raag looks after", hint: "Raag calls them for medicines and check-ins" },
  { role: "adult", icon: "🧑", title: "An adult in the family", hint: "Can pay bills and approve orders" },
  { role: "child", icon: "🧒", title: "A child", hint: "Never contacted. Reminders go to a parent" },
  { role: "relative", icon: "🤝", title: "A close relative or friend", hint: "Shows up on Amma's page so she can call them" },
];

const RELATIONS = {
  elder: ["Mother", "Father", "Grandmother", "Grandfather", "Mother-in-law", "Father-in-law"],
  adult: ["Spouse", "Brother", "Sister", "Son", "Daughter", "Son-in-law", "Daughter-in-law"],
  me: ["Son", "Daughter", "Son-in-law", "Daughter-in-law", "Grandson", "Granddaughter"],
  child: ["Grandson", "Granddaughter", "Son", "Daughter", "Nephew", "Niece"],
  relative: ["Aunt", "Uncle", "Cousin", "Brother", "Sister", "Niece", "Nephew", "Neighbour", "Family friend", "Caretaker"],
};

const COLORS = ["linear-gradient(135deg,#f3c95b,#c9891a)", "linear-gradient(135deg,#7fc8a9,#2f8a63)", "linear-gradient(135deg,#8fb3f0,#3d68b8)", "linear-gradient(135deg,#f0a58f,#c25a3a)", "linear-gradient(135deg,#c3a3ef,#7a4bb3)"];

const memberKey = (m) => `member:${m.id}`;
const HOUSEHOLD = ["me", "adult", "elder", "child"];

export function avatar(m, size = "") {
  const color = COLORS[m.id % COLORS.length];
  return m.photo_url
    ? html`<img class="avatar photo ${size}" src="${m.photo_url}" alt="${m.name}">`
    : html`<span class="avatar ${size}" style="background:${color}" aria-hidden="true">${(m.name || "?").slice(0, 1)}</span>`;
}

function photoPicker(ctx, key, m) {
  const draft = ctx.photoDraft?.key === key ? ctx.photoDraft : null;
  const src = draft ? draft.data : m?.photo_url;
  const preview = src
    ? html`<img src="${src}" alt="">`
    : html`<span aria-hidden="true">📷</span>`;
  return html`<div class="photo-pick full">
    <label class="photo-drop" title="Choose a photo">${preview}<input type="file" accept="image/*" data-photo="${key}"></label>
    <div class="photo-copy"><strong>${src ? "Looks good" : "Add a photo"}</strong><small>Amma sees this face when she calls. A clear, close photo works best.</small>
      <button type="button" class="btn sm" data-action="photo-clear" data-key="${key}" ${src ? "" : "hidden"}>Remove photo</button>
    </div>
  </div>`;
}

function relationField(role, value) {
  const id = `rel-${role}`;
  return html`<label class="field">How they are related<input name="relation" list="${id}" value="${value ?? ""}" placeholder="${RELATIONS[role][0]}" maxlength="40"><datalist id="${id}">${join(RELATIONS[role].map((r) => html`<option value="${r}">`))}</datalist></label>`;
}

function fields(ctx, role, key, m = {}) {
  const isNew = !m.id;
  const phone = role === "child"
    ? ""
    : html`<label class="field">Phone<input name="phone" type="tel" inputmode="tel" value="${m.phone ?? ""}" placeholder="+91 98400 12345" pattern="\\+?[0-9][0-9 \\-]{6,18}" ${role === "elder" || role === "relative" ? "required" : ""}></label>`;
  const elder = role === "elder"
    ? html`
      <label class="field">Phone type<select name="device_type">
        <option value="basic_phone" ${m.device_type !== "smartphone" ? "selected" : ""}>Basic phone: Raag calls her</option>
        <option value="smartphone" ${m.device_type === "smartphone" ? "selected" : ""}>Smartphone: calls and her own page</option>
      </select></label>
      <label class="field">Calls between<span class="pair"><input name="from" type="time" value="${m.call_window?.[0] ?? "09:00"}" required><input name="to" type="time" value="${m.call_window?.[1] ?? "20:00"}" required></span></label>
      <label class="field full">Home address <small class="muted">Shared only when you approve an order or visit</small><textarea name="address" rows="2" maxlength="400">${m.address ?? ""}</textarea></label>`
    : "";
  const child = role === "child"
    ? html`
      <label class="field">Birth date<input name="birth_date" type="date" value="${m.birth_date ?? ""}" required></label>
      ${isNew ? html`<label class="field">Parent giving consent<select name="parent_id">${memberOptions(ctx.members("me", "adult"), ctx.owner()?.id)}</select></label>
      <label class="check full"><input type="checkbox" name="parent_consent" required> I am this child's parent or guardian and agree to keep their name and birthday in Raag. They are never called or messaged.</label>` : ""}`
    : "";
  return html`
    ${photoPicker(ctx, key, m)}
    <label class="field">Name<input name="name" value="${m.name ?? ""}" required maxlength="120" placeholder="Kamala"></label>
    <label class="field">What the family calls them<input name="form_of_address" value="${m.form_of_address ?? ""}" maxlength="40" placeholder="${role === "elder" ? "Amma" : role === "relative" ? "Chitti" : ""}"></label>
    ${relationField(role, m.relation)}
    <label class="field">Language they speak<select name="language">${raw(pickerOptions(m.language ?? ctx.owner()?.language))}</select></label>
    ${phone}${elder}${child}`;
}

function body(role, f, isNew) {
  const text = (name) => (f.get(name) ?? "").trim() || null;
  const out = { name: text("name"), language: f.get("language"), form_of_address: text("form_of_address"), relation: text("relation") };
  if (role !== "child") out.phone = text("phone");
  if (role === "elder") Object.assign(out, { device_type: f.get("device_type"), address: text("address"), call_window_start: f.get("from"), call_window_end: f.get("to") });
  if (role === "child") out.birth_date = f.get("birth_date") || null;
  if (isNew && role === "child") Object.assign(out, { parent_id: Number(f.get("parent_id")), parent_consent: f.get("parent_consent") === "on" });
  if (isNew) out.role = role;
  return out;
}

function wizard(ctx) {
  const step = ctx.onboard;
  if (!step) return html`<button class="btn primary add-member" data-action="onboard-start">＋ Add a family member or relative</button>`;
  if (!step.role) {
    return html`<div class="onboard">
      <h3>Who are you adding?</h3>
      <div class="role-picks">${join(CHOICES.map((c) => html`<button class="role-pick" data-action="onboard-role" data-role="${c.role}"><span class="ico" aria-hidden="true">${c.icon}</span><strong>${c.title}</strong><small>${c.hint}</small></button>`))}</div>
      <div class="actions"><button class="btn sm" data-action="onboard-cancel">Cancel</button></div>
    </div>`;
  }
  const choice = CHOICES.find((c) => c.role === step.role);
  return html`<div class="onboard">
    <h3>${choice.icon} ${choice.title}</h3>
    <form class="form" data-form="member-add">${fields(ctx, step.role, "new", {})}
      <div class="actions full"><button class="btn primary">Save and add</button><button type="button" class="btn sm" data-action="onboard-start">Back</button><button type="button" class="btn sm" data-action="onboard-cancel">Cancel</button></div>
    </form>
  </div>`;
}

function memberRow(ctx, m) {
  const key = memberKey(m);
  if (isEditing(ctx, key)) {
    return html`<li class="row editing"><form class="form" data-form="member-edit" data-id="${m.id}" data-role="${m.role}">${fields(ctx, m.role, key, m)}<div class="full">${editActions("Save changes")}</div></form></li>`;
  }
  const bits = [m.relation, ROLE[m.role], languageName(m.language)].filter(Boolean);
  if (m.age_band) bits.push(m.age_band);
  if (m.phone) bits.push(m.phone);
  if (m.role === "elder") bits.push(m.device_type === "basic_phone" ? "basic phone" : "smartphone", `calls ${m.call_window.join("–")}`);
  const pause = m.role !== "elder"
    ? ""
    : m.status === "paused"
      ? html`<button class="btn sm" data-action="status" data-member="${m.id}" data-status="active">Resume calls</button>`
      : html`<button class="btn sm" data-action="status" data-member="${m.id}" data-status="paused">Pause calls</button>`;
  const remove = m.role === "me" ? "" : deleteButton(ctx, key, "Remove");
  return html`<li class="row"><div class="member">${avatar(m)}<div class="main"><strong>${m.name}${m.form_of_address ? ` (${m.form_of_address})` : ""}</strong><small>${bits.join(" · ")}</small></div></div><div class="side">${pause}<button class="btn sm" data-action="edit" data-key="${key}">Edit</button>${remove}</div></li>`;
}

function nudge(ctx) {
  const missing = ctx.members().filter((m) => !m.photo_url);
  if (!missing.length) return "";
  return html`<div class="photo-banner"><span aria-hidden="true">📷</span><div><strong>Add a photo for ${missing.length === 1 ? nameOf(missing[0]) : `${missing.length} people`}</strong><small>A face next to each name makes Amma's page easier to use.</small></div><div class="side">${join(missing.slice(0, 4).map((m) => html`<button class="btn sm" data-action="edit" data-key="${memberKey(m)}">${nameOf(m)}</button>`))}</div></div>`;
}

export function membersCard(ctx) {
  watchPhotos(ctx);
  const all = ctx.members();
  const household = all.filter((m) => HOUSEHOLD.includes(m.role));
  const relatives = all.filter((m) => m.role === "relative");
  return html`<div class="card members-card">
    <h2>👪 Family &amp; close relatives <small>${all.length} people</small></h2>
    ${nudge(ctx)}
    <h3 class="group-title">Household</h3>
    <ul class="rows">${join(household.map((m) => memberRow(ctx, m)))}</ul>
    <h3 class="group-title">Close relatives &amp; friends</h3>
    ${relatives.length ? html`<ul class="rows">${join(relatives.map((m) => memberRow(ctx, m)))}</ul>` : html`<p class="empty">Add aunts, uncles, cousins or a trusted neighbour. Amma can call them from her page.</p>`}
    ${wizard(ctx)}
  </div>`;
}

function resize(file) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      const side = Math.min(img.width, img.height);
      const canvas = Object.assign(document.createElement("canvas"), { width: 320, height: 320 });
      canvas.getContext("2d").drawImage(img, (img.width - side) / 2, (img.height - side) / 2, side, side, 0, 0, 320, 320);
      URL.revokeObjectURL(url);
      resolve(canvas.toDataURL("image/jpeg", 0.85));
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("That file is not a photo we can read."));
    };
    img.src = url;
  });
}

function showPreview(pick, src) {
  const drop = pick.querySelector(".photo-drop");
  drop.querySelector("img, span")?.remove();
  const shown = src ? Object.assign(document.createElement("img"), { src, alt: "" }) : Object.assign(document.createElement("span"), { textContent: "📷" });
  drop.prepend(shown);
  pick.querySelector(".photo-copy strong").textContent = src ? "Looks good" : "Add a photo";
  pick.querySelector("[data-action=photo-clear]").hidden = !src;
}

let watching = false;

function watchPhotos(ctx) {
  if (watching) return;
  watching = true;
  document.addEventListener("change", async (ev) => {
    const input = ev.target.closest?.("input[data-photo]");
    const file = input?.files?.[0];
    if (!file) return;
    try {
      ctx.photoDraft = { key: input.dataset.photo, data: await resize(file) };
      showPreview(input.closest(".photo-pick"), ctx.photoDraft.data);
    } catch (err) {
      input.value = "";
      toast(err.message);
    }
  });
}

async function savePhoto(ctx, key, id) {
  const draft = ctx.photoDraft?.key === key ? ctx.photoDraft : null;
  ctx.photoDraft = null;
  if (!draft) return;
  const path = `/v1/families/${ctx.familyId}/members/${id}/photo`;
  await (draft.data ? ctx.api(path, { method: "PUT", body: { image: draft.data } }) : ctx.api(path, { method: "DELETE" }));
}

export const memberActions = {
  ...sharedActions,
  edit(ctx, d) {
    ctx.photoDraft = null;
    ctx.onboard = null;
    sharedActions.edit(ctx, d);
  },
  cancel(ctx) {
    ctx.photoDraft = null;
    sharedActions.cancel(ctx);
  },
  "onboard-start"(ctx) {
    ctx.onboard = { role: null };
    ctx.editing = null;
    ctx.photoDraft = null;
    ctx.render();
  },
  "onboard-role"(ctx, d) {
    ctx.onboard = { role: d.role };
    ctx.render();
  },
  "onboard-cancel"(ctx) {
    ctx.onboard = null;
    ctx.photoDraft = null;
    ctx.render();
  },
  "photo-clear"(ctx, d, button) {
    ctx.photoDraft = { key: d.key, data: null };
    const pick = button.closest(".photo-pick");
    pick.querySelector("input[data-photo]").value = "";
    showPreview(pick, null);
  },
  delete(ctx, d) {
    const id = Number(d.key.split(":")[1]);
    ctx.confirming = null;
    ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/members/${id}`, { method: "DELETE" }), "Removed from the family.");
  },
};

export const memberForms = {
  "member-add"(ctx, f, form) {
    const role = ctx.onboard.role;
    ctx.run(async () => {
      const added = await ctx.api(`/v1/families/${ctx.familyId}/members`, { method: "POST", body: body(role, f, true) });
      await savePhoto(ctx, "new", added.id);
      ctx.onboard = null;
      form.reset();
    }, `${f.get("name")} is now part of the family.`, form.querySelector(".btn.primary"));
  },
  "member-edit"(ctx, f, form) {
    const id = Number(form.dataset.id);
    ctx.run(async () => {
      await ctx.api(`/v1/families/${ctx.familyId}/members/${id}`, { method: "PATCH", body: body(form.dataset.role, f, false) });
      await savePhoto(ctx, `member:${id}`, id);
      ctx.editing = null;
    }, "Saved.", form.querySelector(".btn.primary"));
  },
};
