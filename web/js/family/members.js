import { html, join, raw, toast } from "../lib.js";
import { DEFAULT_LANGUAGE, languageName, pickerOptions } from "../languages.js";
import { deleteButton, editActions, isEditing, memberOptions, nameOf, phoneField, sharedActions, viewerZone, zoneOptions } from "./ui.js";

const ROLE = { me: "You", adult: "Adult", elder: "Parent Raag calls", child: "Child", relative: "Close relative" };

const CHOICES = [
  { role: "elder", icon: "👵", title: "A parent Raag looks after", hint: "Invite by token so they join with their own account", access: "viewer" },
  { role: "adult", icon: "🧑", title: "An adult in the family", hint: "Invite by token so they join with their own account", access: "caregiver" },
  { role: "child", icon: "🧒", title: "A child", hint: "Invite by token so they join under the family", access: "viewer" },
  { role: "relative", icon: "🤝", title: "A close relative or friend", hint: "Invite by token so they join with their own account", access: "viewer" },
];

const INVITE_ROLES = [
  ["caregiver", "Caregiver · Manage care, bills & orders"],
  ["admin", "Admin · Full access & invites"],
  ["viewer", "Viewer · Read-only updates"],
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

function avatar(m, size = "") {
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
    <label class="photo-drop" title="${ctx.tr("Choose a photo")}">${preview}<input type="file" accept="image/*" data-photo="${key}"></label>
    <div class="photo-copy"><strong>${ctx.tr(src ? "Looks good" : "Add a photo")}</strong><small>${ctx.tr("{elder} sees this face when she calls. A clear, close photo works best.")}</small>
      <button type="button" class="btn sm" data-action="photo-clear" data-key="${key}" ${src ? "" : "hidden"}>${ctx.tr("Remove photo")}</button>
    </div>
  </div>`;
}

function relationField(ctx, role, value) {
  const id = `rel-${role}`;
  return html`<label class="field">${ctx.tr("How they are related")}<input name="relation" list="${id}" value="${value ?? ""}" placeholder="${ctx.tr(RELATIONS[role][0])}" maxlength="40"><datalist id="${id}">${join(RELATIONS[role].map((r) => html`<option value="${ctx.tr(r)}">`))}</datalist></label>`;
}

function fields(ctx, role, key, m = {}) {
  const isNew = !m.id;
  const phone = role === "child"
    ? ""
    : phoneField(m.phone, role === "elder" || role === "relative");
  const elder = role === "elder"
    ? html`
      <label class="field">${ctx.tr("Phone type")}<select name="device_type">
        <option value="basic_phone" ${m.device_type !== "smartphone" ? "selected" : ""}>${ctx.tr("Basic phone: Raag calls her")}</option>
        <option value="smartphone" ${m.device_type === "smartphone" ? "selected" : ""}>${ctx.tr("Smartphone: calls and her own page")}</option>
      </select></label>
      <label class="field">${ctx.tr("Calls between")}<span class="pair"><input name="from" type="time" value="${m.call_window?.[0] ?? "09:00"}" required><input name="to" type="time" value="${m.call_window?.[1] ?? "20:00"}" required></span></label>
      <label class="field full">${ctx.tr("Home address")} <small class="muted">${ctx.tr("Shared only when you approve an order or visit")}</small><textarea name="address" rows="2" maxlength="400">${m.address ?? ""}</textarea></label>`
    : "";
  const child = role === "child"
    ? html`
      <label class="field">${ctx.tr("Birth date")}<input name="birth_date" type="date" value="${m.birth_date ?? ""}" required></label>
      ${isNew ? html`<label class="field">${ctx.tr("Parent giving consent")}<select name="parent_id">${memberOptions(ctx.members("me", "adult"), ctx.owner()?.id)}</select></label>
      <label class="check full"><input type="checkbox" name="parent_consent" required> ${ctx.tr("I am this child's parent or guardian and agree to keep their name and birthday in Raag. They are never called or messaged.")}</label>` : ""}`
    : "";
  return html`
    ${photoPicker(ctx, key, m)}
    <label class="field">${ctx.tr("Name")}<input name="name" value="${m.name ?? ""}" required maxlength="120" placeholder="Kamala"></label>
    <label class="field">${ctx.tr("What the family calls them")}<input name="form_of_address" value="${m.form_of_address ?? ""}" maxlength="40" placeholder="${role === "elder" ? ctx.prefs().elder_nickname ?? "" : role === "relative" ? "Chitti" : ""}" list="nickname-ideas"></label>
    <datalist id="nickname-ideas">${join((ctx.prefs().nickname_suggestions ?? []).map((n) => html`<option value="${n}"></option>`))}</datalist>
    ${relationField(ctx, role, m.relation)}
    <label class="field">${ctx.tr("Language they speak")}<select name="language">${raw(pickerOptions(m.language ?? (role === "elder" ? DEFAULT_LANGUAGE : ctx.owner()?.language)))}</select></label>
    ${["me", "adult"].includes(role) ? html`<label class="field">${ctx.tr("Where they live (time zone)")}<select name="time_zone">${zoneOptions(m.time_zone ?? (isNew ? viewerZone() : null))}</select></label>` : ""}
    ${phone}${elder}${child}`;
}

function body(role, f, isNew) {
  const text = (name) => (f.get(name) ?? "").trim() || null;
  const out = { name: text("name"), language: f.get("language"), form_of_address: text("form_of_address"), relation: text("relation") };
  if (role !== "child") out.phone = text("phone");
  if (["me", "adult"].includes(role)) out.time_zone = f.get("time_zone") || null;
  if (role === "elder") Object.assign(out, { device_type: f.get("device_type"), address: text("address"), call_window_start: f.get("from"), call_window_end: f.get("to") });
  if (role === "child") out.birth_date = f.get("birth_date") || null;
  if (isNew && role === "child") Object.assign(out, { parent_id: Number(f.get("parent_id")), parent_consent: f.get("parent_consent") === "on" });
  if (isNew) out.role = role;
  return out;
}

function myFamilyRole(ctx) {
  if (!ctx.authUser) return null;
  const membership = (ctx.authUser.families ?? []).find((f) => f.family_id === ctx.familyId);
  return membership?.role ?? null;
}

function canInvite(ctx) {
  const role = myFamilyRole(ctx);
  return role === "owner" || role === "admin";
}

function inviteMemberStep(ctx, step) {
  const choice = CHOICES.find((c) => c.role === step.role) ?? CHOICES[1];
  if (!ctx.authUser) {
    return html`<div class="onboard">
      <h3>${choice.icon} ${ctx.tr(choice.title)}</h3>
      <p class="muted">${ctx.tr("Family members join using an invite token linked to their own account. Sign in first to generate a token.")}</p>
      <div class="actions">
        <a class="btn primary" href="/family/users" data-tab="users">🔐 ${ctx.tr("Sign in")}</a>
        <button type="button" class="btn sm" data-action="onboard-start">${ctx.tr("Back")}</button>
        <button type="button" class="btn sm" data-action="onboard-cancel">${ctx.tr("Cancel")}</button>
      </div>
    </div>`;
  }
  if (!canInvite(ctx)) {
    return html`<div class="onboard">
      <h3>${choice.icon} ${ctx.tr(choice.title)}</h3>
      <p class="muted">${ctx.tr("Only a family owner or admin can generate invite tokens.")}</p>
      <div class="actions"><button type="button" class="btn sm" data-action="onboard-cancel">${ctx.tr("Close")}</button></div>
    </div>`;
  }
  const created = step.invite;
  if (created) {
    const link = `${location.origin}/family/users?invite=${encodeURIComponent(created.code)}`;
    return html`<div class="onboard">
      <h3>🎟️ ${ctx.tr("Share this invite token")}</h3>
      <p class="muted">${ctx.tr("They can paste this token while creating a new account, or later under Users & access → Join a family.")}</p>
      <div class="row" style="margin:10px 0">
        <div class="main">
          <strong class="code-box">${created.code}</strong>
          <small>${link}</small>
        </div>
        <div class="side">
          <button type="button" class="btn sm primary" data-action="invite-copy" data-text="${created.code}">${ctx.tr("Copy token")}</button>
          <button type="button" class="btn sm" data-action="invite-copy" data-text="${link}">${ctx.tr("Copy link")}</button>
        </div>
      </div>
      <div class="actions">
        <button type="button" class="btn sm" data-action="onboard-role" data-role="${step.role}">${ctx.tr("Create another token")}</button>
        <button type="button" class="btn sm" data-action="onboard-cancel">${ctx.tr("Done")}</button>
      </div>
    </div>`;
  }
  return html`<div class="onboard">
    <h3>${choice.icon} ${ctx.tr(choice.title)}</h3>
    <p class="muted">${ctx.tr("Generate a token to share. Once they sign up or join with it, their profile is added to the family automatically.")}</p>
    <form class="form" data-form="member-invite">
      <label class="field">${ctx.tr("Access role")}<select name="role">${join(INVITE_ROLES.map(([k, label]) => html`<option value="${k}" ${k === choice.access ? "selected" : ""}>${ctx.tr(label)}</option>`))}</select></label>
      <label class="field">${ctx.tr("Restrict to email (optional)")}<input name="email" type="email" placeholder="rahul@example.com"></label>
      <div class="actions full">
        <button class="btn primary">${ctx.tr("Generate invite token")}</button>
        <button type="button" class="btn sm" data-action="onboard-start">${ctx.tr("Back")}</button>
        <button type="button" class="btn sm" data-action="onboard-cancel">${ctx.tr("Cancel")}</button>
      </div>
    </form>
  </div>`;
}

function wizard(ctx) {
  if (ctx.authUser && !canInvite(ctx)) {
    return html`<p class="muted" style="margin-top:12px">${ctx.tr("Only a family owner or admin can invite new members.")}</p>`;
  }
  const step = ctx.onboard;
  if (!step) return html`<button class="btn primary add-member" data-action="onboard-start">＋ ${ctx.tr("Add a family member or relative")}</button>`;
  if (!step.role) {
    return html`<div class="onboard">
      <h3>${ctx.tr("Who are you adding?")}</h3>
      <div class="role-picks">${join(CHOICES.map((c) => html`<button class="role-pick" data-action="onboard-role" data-role="${c.role}"><span class="ico" aria-hidden="true">${c.icon}</span><strong>${ctx.tr(c.title)}</strong><small>${ctx.tr(c.hint)}</small></button>`))}</div>
      <div class="actions"><button class="btn sm" data-action="onboard-cancel">${ctx.tr("Cancel")}</button></div>
    </div>`;
  }
  return inviteMemberStep(ctx, step);
}

function pairingNote(ctx, m) {
  const p = ctx.pairing;
  if (!p || p.member_id !== m.id) return "";
  const where = m.role === "child" ? ctx.tr("Kids") : ctx.tr("Grandparent");
  return html`<div class="pair-code" role="status">
    <span class="pair-digits">${p.code.replace(/(\d{3})(\d{3})/, "$1 $2")}</span>
    <small>${ctx.tr("On {name}'s phone, open Raag, tap {where} and type this number. It works once, for {n} minutes.", { name: m.form_of_address || m.name, where, n: p.minutes })}</small>
  </div>`;
}

function memberRow(ctx, m) {
  const key = memberKey(m);
  if (isEditing(ctx, key)) {
    return html`<li class="row editing"><form class="form" data-form="member-edit" data-id="${m.id}" data-role="${m.role}">${fields(ctx, m.role, key, m)}<div class="full">${editActions(ctx.tr("Save changes"))}</div></form></li>`;
  }
  const bits = [m.relation, ctx.tr(ROLE[m.role]), languageName(m.language)].filter(Boolean);
  if (m.age_band) bits.push(m.age_band);
  if (m.phone) bits.push(m.phone);
  if (m.role === "elder") bits.push(ctx.tr(m.device_type === "basic_phone" ? "basic phone" : "smartphone"), ctx.tr("calls {window}", { window: m.call_window.join("–") }));
  const pause = m.role !== "elder"
    ? ""
    : m.status === "paused"
      ? html`<button class="btn sm" data-action="status" data-member="${m.id}" data-status="active">${ctx.tr("Resume calls")}</button>`
      : html`<button class="btn sm" data-action="status" data-member="${m.id}" data-status="paused">${ctx.tr("Pause calls")}</button>`;
  const remove = m.role === "me" ? "" : deleteButton(ctx, key, ctx.tr("Remove"));
  const setup = m.role === "elder" || m.role === "child" ? html`<button class="btn sm" data-action="pair-code" data-member="${m.id}">📱 ${ctx.tr("Set up their phone")}</button>` : "";
  const billsNote = ctx.confirming === key ? html`<small class="muted">${ctx.tr("The bills {name} pays will move to the main caregiver.", { name: m.name })}</small>` : "";
  return html`<li class="row${ctx.pairing?.member_id === m.id ? " pairing" : ""}"><div class="member">${avatar(m)}<div class="main"><strong>${m.name}${m.form_of_address ? ` (${m.form_of_address})` : ""}</strong><small>${bits.join(" · ")}</small>${billsNote}</div></div><div class="side">${setup}${pause}<button class="btn sm" data-action="edit" data-key="${key}">${ctx.tr("Edit")}</button>${remove}</div>${pairingNote(ctx, m)}</li>`;
}

function nudge(ctx) {
  const missing = ctx.members().filter((m) => !m.photo_url);
  if (!missing.length) return "";
  return html`<div class="photo-banner"><span aria-hidden="true">📷</span><div><strong>${ctx.tr("Add a photo for {who}", { who: missing.length === 1 ? nameOf(missing[0]) : ctx.tr("{n} people", { n: missing.length }) })}</strong><small>${ctx.tr("A face next to each name makes {elder}'s page easier to use.")}</small></div><div class="side">${join(missing.slice(0, 4).map((m) => html`<button class="btn sm" data-action="edit" data-key="${memberKey(m)}">${nameOf(m)}</button>`))}</div></div>`;
}

const ROTA_AREAS = [
  ["care", "Medicines and health"],
  ["orders", "Needs and orders"],
  ["bills", "Bills"],
];

function rotaSection(ctx) {
  const helpers = ctx.members("me", "adult");
  if (helpers.length < 2) return "";
  const rota = ctx.data.rota ?? {};
  const pick = (area) => html`<select name="${area}"><option value="">${ctx.tr("Everyone")}</option>${join(helpers.map((m) => html`<option value="${m.id}" ${rota[area] === m.id ? "selected" : ""}>${m.name}</option>`))}</select>`;
  return html`<h3 class="group-title">${ctx.tr("Who handles what")}</h3>
    <p class="muted">${ctx.tr("New alerts and requests go to this person first. Urgent ones still go to everyone.")}</p>
    <form class="form" data-form="rota-save">
      ${join(ROTA_AREAS.map(([area, label]) => html`<label class="field">${ctx.tr(label)}${pick(area)}</label>`))}
      <div class="actions full"><button class="btn primary">${ctx.tr("Save")}</button></div>
    </form>`;
}

export function membersCard(ctx) {
  watchPhotos(ctx);
  const all = ctx.members();
  const household = all.filter((m) => HOUSEHOLD.includes(m.role));
  const relatives = all.filter((m) => m.role === "relative");
  return html`<div class="card members-card">
    <h2>👪 ${ctx.tr("Family & close relatives")} <small>${ctx.count(all.length, "1 person", "{n} people")}</small></h2>
    ${nudge(ctx)}
    <h3 class="group-title">${ctx.tr("Household")}</h3>
    <ul class="rows">${join(household.map((m) => memberRow(ctx, m)))}</ul>
    <h3 class="group-title">${ctx.tr("Close relatives & friends")}</h3>
    ${relatives.length ? html`<ul class="rows">${join(relatives.map((m) => memberRow(ctx, m)))}</ul>` : html`<p class="empty">${ctx.tr("Add aunts, uncles, cousins or a trusted neighbour. {elder} can call them from her page.")}</p>`}
    ${wizard(ctx)}
    ${rotaSection(ctx)}
  </div>`;
}

function resize(ctx, file) {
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
      reject(new Error(ctx.tr("That file is not a photo we can read.")));
    };
    img.src = url;
  });
}

function showPreview(ctx, pick, src) {
  const drop = pick.querySelector(".photo-drop");
  drop.querySelector("img, span")?.remove();
  const shown = src ? Object.assign(document.createElement("img"), { src, alt: "" }) : Object.assign(document.createElement("span"), { textContent: "📷" });
  drop.prepend(shown);
  pick.querySelector(".photo-copy strong").textContent = ctx.tr(src ? "Looks good" : "Add a photo");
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
      ctx.photoDraft = { key: input.dataset.photo, data: await resize(ctx, file) };
      showPreview(ctx, input.closest(".photo-pick"), ctx.photoDraft.data);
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
  async "pair-code"(ctx, d, button) {
    button?.classList.add("busy");
    try {
      const made = await ctx.api(`/v1/families/${ctx.familyId}/members/${d.member}/pairing-code`, { method: "POST" });
      ctx.pairing = { member_id: Number(d.member), code: made.code, minutes: made.minutes };
      ctx.render();
    } catch (err) {
      ctx.toast(err.message);
    } finally {
      button?.classList.remove("busy");
    }
  },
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
  "invite-copy"(ctx, d) {
    navigator.clipboard?.writeText(d.text);
    ctx.toast(ctx.tr("Copied to clipboard."));
  },
  "photo-clear"(ctx, d, button) {
    ctx.photoDraft = { key: d.key, data: null };
    const pick = button.closest(".photo-pick");
    pick.querySelector("input[data-photo]").value = "";
    showPreview(ctx, pick, null);
  },
  delete(ctx, d) {
    const id = Number(d.key.split(":")[1]);
    ctx.confirming = null;
    ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/members/${id}`, { method: "DELETE" }), ctx.tr("Removed from the family."));
  },
};

export const memberForms = {
  "rota-save"(ctx, f, form) {
    ctx.run(async () => {
      for (const [area] of ROTA_AREAS) {
        const id = f.get(area);
        await ctx.api(`/v1/families/${ctx.familyId}/rota`, { method: "PUT", body: { area, member_id: id ? Number(id) : null } });
      }
    }, ctx.tr("Saved."), form.querySelector(".btn.primary"));
  },
  "member-invite"(ctx, f, form) {
    const memberRole = ctx.onboard.role;
    const email = String(f.get("email") || "").trim() || null;
    ctx.run(async () => {
      const inv = await ctx.api(`/v1/families/${ctx.familyId}/invites`, {
        method: "POST",
        body: { role: f.get("role"), member_role: memberRole, email },
      });
      ctx.onboard = { role: memberRole, invite: inv };
      form.reset();
    }, ctx.tr("Invite token ready to share."), form.querySelector(".btn.primary"));
  },
  "member-add"(ctx, f, form) {
    const role = ctx.onboard.role;
    ctx.run(async () => {
      const added = await ctx.api(`/v1/families/${ctx.familyId}/members`, { method: "POST", body: body(role, f, true) });
      await savePhoto(ctx, "new", added.id);
      ctx.onboard = null;
      form.reset();
    }, ctx.tr("{name} is now part of the family.", { name: f.get("name") }), form.querySelector(".btn.primary"));
  },
  "member-edit"(ctx, f, form) {
    const id = Number(form.dataset.id);
    ctx.run(async () => {
      await ctx.api(`/v1/families/${ctx.familyId}/members/${id}`, { method: "PATCH", body: body(form.dataset.role, f, false) });
      await savePhoto(ctx, `member:${id}`, id);
      ctx.editing = null;
    }, ctx.tr("Saved."), form.querySelector(".btn.primary"));
  },
};
