import { AUTH_TOKEN_KEY, authHeaders, html, istStamp, join, raw } from "../lib.js";
import { languageName, pickerOptions } from "../languages.js";
import { empty } from "./ui.js";

const ROLES = [
  ["admin", "Admin · Full access & invites"],
  ["caregiver", "Caregiver · Manage care, bills & orders"],
  ["viewer", "Viewer · Read-only updates"],
];

const MEMBER_ROLES = [
  ["adult", "Adult in the family"],
  ["elder", "Parent Raag looks after"],
  ["child", "Child"],
  ["relative", "Close relative or friend"],
];

function inviteFromUrl() {
  return new URLSearchParams(location.search).get("invite")?.trim() || "";
}

export function authLanding(ctx) {
  const prefill = inviteFromUrl();
  const mode = ctx.authMode ?? (prefill ? "register" : "login");
  return html`
    <div class="auth-shell" style="max-width:440px">
      <div class="card">
        <div style="display:flex;gap:8px;margin-bottom:16px">
          <button type="button" class="btn sm ${mode === "login" ? "primary" : ""}" data-action="auth-tab" data-mode="login">${ctx.tr("Sign in")}</button>
          <button type="button" class="btn sm ${mode === "register" ? "primary" : ""}" data-action="auth-tab" data-mode="register">${ctx.tr("Create account")}</button>
        </div>
        ${mode === "login"
          ? html`
            <form class="form" data-form="auth-login">
              <label class="field full">${ctx.tr("Email")}<input name="email" type="email" placeholder="priya@example.com" required></label>
              <label class="field full">${ctx.tr("Password")}<input name="password" type="password" placeholder="••••••••" required></label>
              <div class="actions full"><button class="btn primary">${ctx.tr("Sign in")}</button></div>
            </form>`
          : html`
            <form class="form" data-form="auth-register">
              <label class="field full">${ctx.tr("Your name")}<input name="name" placeholder="Priya" required maxlength="120"></label>
              <label class="field full">${ctx.tr("Email")}<input name="email" type="email" placeholder="priya@example.com" required></label>
              <label class="field full">${ctx.tr("Password (8+ chars)")}<input name="password" type="password" minlength="8" placeholder="${ctx.tr("At least 8 characters")}" required></label>
              <label class="field full">${ctx.tr("Language")}<select name="language">${raw(pickerOptions(ctx.lang))}</select></label>
              <label class="field full">${ctx.tr("Invite token (optional)")}<input name="invite_code" value="${prefill}" placeholder="${ctx.tr("Leave blank to create a new family")}"></label>
              <div class="actions full"><button class="btn primary">${ctx.tr("Create account")}</button></div>
            </form>`}
      </div>
    </div>`;
}

function accountSummaryCard(ctx, me) {
  const fams = me.families ?? [];
  const editingProfile = ctx.editing === "me:profile";
  const editingPass = ctx.editing === "me:password";
  return html`
    <div class="card tint-card-blue">
      <div class="account-header">
        <div class="account-id">
          <span class="account-avatar" aria-hidden="true">${(me.name || "?").slice(0, 1).toUpperCase()}</span>
          <div>
            <strong>${me.name}</strong> · <span class="muted">${me.email}</span>
            <div class="muted" style="font-size:13.5px">${languageName(me.language)}${me.phone ? ` · ${me.phone}` : ""}</div>
          </div>
        </div>
        <div class="side" style="display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn sm" type="button" data-action="user-edit" data-key="me:profile">${ctx.tr("Edit profile")}</button>
          <button class="btn sm" type="button" data-action="user-edit" data-key="me:password">${ctx.tr("Change password")}</button>
          <button class="btn sm danger" type="button" data-action="auth-logout">${ctx.tr("Sign out")}</button>
        </div>
      </div>

      ${fams.length ? html`
        <div class="family-switcher">
          ${join(
            fams.map(
              (f) => html`<button type="button" class="fam-switch-btn ${f.family_id === ctx.familyId ? "active" : ""}" data-action="switch-family" data-id="${f.family_id}">${f.label} (${ctx.tr(f.role)})</button>`,
            ),
          )}
        </div>` : ""}

      ${editingProfile ? html`
        <form class="form" data-form="profile-save" style="margin-top:14px;padding-top:14px;border-top:1px solid var(--line)">
          <label class="field">${ctx.tr("Name")}<input name="name" value="${me.name}" required></label>
          <label class="field">${ctx.tr("Phone")}<input name="phone" value="${me.phone ?? ""}" placeholder="+91…"></label>
          <label class="field">${ctx.tr("Language")}<select name="language">${raw(pickerOptions(me.language))}</select></label>
          <div class="actions">
            <button class="btn primary sm">${ctx.tr("Save profile")}</button>
            <button class="btn sm" type="button" data-action="user-cancel">${ctx.tr("Cancel")}</button>
          </div>
        </form>` : ""}

      ${editingPass ? html`
        <form class="form" data-form="password-save" style="margin-top:14px;padding-top:14px;border-top:1px solid var(--line)">
          <label class="field">${ctx.tr("Current password")}<input name="current_password" type="password" required></label>
          <label class="field">${ctx.tr("New password (8+ chars)")}<input name="new_password" type="password" minlength="8" required></label>
          <div class="actions">
            <button class="btn primary sm">${ctx.tr("Update password")}</button>
            <button class="btn sm" type="button" data-action="user-cancel">${ctx.tr("Cancel")}</button>
          </div>
        </form>` : ""}
    </div>`;
}

function familyAccessCard(ctx, me, access) {
  if (!ctx.familyId) {
    return html`<div class="card"><h2>${ctx.tr("Family workspace")}</h2><p class="muted">${ctx.tr("Join a family with an invite code on the right, or seed a demo family from the header.")}</p></div>`;
  }
  if (!access.claimed) {
    return html`
      <div class="card tint-card-amber">
        <h2>${ctx.tr("Claim this family workspace")}</h2>
        <p class="muted">${ctx.tr("This demo family doesn't have an assigned account owner yet. Claim it to manage caregiver roles and invite family members.")}</p>
        <div class="card-actions"><button class="btn primary sm" type="button" data-action="claim-family">${ctx.tr("Claim as Owner")}</button></div>
      </div>`;
  }

  const myMembership = (access.users ?? []).find((u) => u.user_id === me.id);
  const canManage = myMembership && ["owner", "admin"].includes(myMembership.role);
  const rows = access.users ?? [];

  return html`
    <div class="card">
      <h2>${ctx.tr("Family accounts & permissions")} <small>${ctx.count(rows.length, "{n} user", "{n} users")}</small></h2>
      ${rows.length ? html`<ul class="rows">${join(
        rows.map((u) => {
          const isOwner = u.role === "owner";
          return html`
            <li class="row">
              <div class="main">
                <strong>${u.name}</strong> <span class="role-tag ${u.role}">${ctx.tr(u.role)}</span>
                <small>${u.email}${u.member_name ? ` · ${ctx.tr("linked to {name}", { name: u.member_name })}` : ""}</small>
              </div>
              <div class="side">
                ${canManage && !isOwner
                  ? html`
                      <select class="role-select-sm" data-role-user="${u.user_id}" aria-label="${ctx.tr("Role for {name}", { name: u.name })}">
                        ${join(ROLES.map(([val]) => html`<option value="${val}" ${val === u.role ? "selected" : ""}>${ctx.tr(val)}</option>`))}
                      </select>
                      <button class="btn sm danger" type="button" data-action="remove-user" data-id="${u.user_id}">${ctx.tr("Remove")}</button>`
                  : !isOwner && u.user_id === me.id
                    ? html`<button class="btn sm danger" type="button" data-action="remove-user" data-id="${u.user_id}">${ctx.tr("Leave")}</button>`
                    : ""}
              </div>
            </li>`;
        }),
      )}</ul>` : empty(ctx.tr("No accounts linked yet."))}
    </div>`;
}

function invitesCard(ctx, me, access) {
  const myMembership = (access.users ?? []).find((u) => u.user_id === me.id);
  const canManage = myMembership && ["owner", "admin"].includes(myMembership.role);
  const invites = access.invites ?? [];
  const adultMembers = ctx.members("adult", "me");

  return html`
    <div class="card">
      <h2>${ctx.tr("Invite co-caregivers")}</h2>
      ${canManage
        ? html`
          <form class="form" data-form="invite-create">
            <label class="field">${ctx.tr("Member role")}<select name="member_role">${join(MEMBER_ROLES.map(([k, label]) => html`<option value="${k}">${ctx.tr(label)}</option>`))}</select></label>
            <label class="field">${ctx.tr("Access role")}<select name="role">${join(ROLES.map(([k, label]) => html`<option value="${k}" ${k === "caregiver" ? "selected" : ""}>${ctx.tr(label)}</option>`))}</select></label>
            <label class="field">${ctx.tr("Link to household member")}<select name="member_id"><option value="">${ctx.tr("Create new profile on join")}</option>${join(adultMembers.map((m) => html`<option value="${m.id}">${m.form_of_address || m.name}</option>`))}</select></label>
            <label class="field">${ctx.tr("Restrict to email (optional)")}<input name="email" type="email" placeholder="rahul@example.com"></label>
            <div class="actions full"><button class="btn primary sm">${ctx.tr("Generate invite token")}</button></div>
          </form>`
        : html`<p class="muted">${ctx.tr(access.claimed ? "Only family owners and admins can create new invites." : "Claim this family first to invite others.")}</p>`}

      ${invites.length ? html`
        <div style="margin-top:14px">
          <small class="muted" style="font-weight:600;display:block;margin-bottom:6px">${ctx.tr("Open invites (valid 7 days)")}</small>
          <ul class="rows compact">${join(
            invites.map(
              (i) => html`
                <li class="row">
                  <div class="main">
                    <span class="code-box">${i.code}</span> <span class="role-tag ${i.role}">${ctx.tr(i.role)}</span>${i.member_role ? html` <span class="role-tag">${ctx.tr(i.member_role)}</span>` : ""}
                    ${i.email ? html`<small>${ctx.tr("For {email}", { email: i.email })}</small>` : html`<small>${ctx.tr("Anyone with this code")}</small>`}
                  </div>
                  <div class="side">
                    <button class="btn sm" type="button" data-action="copy-code" data-code="${i.code}">${ctx.tr("Copy token")}</button>
                    <button class="btn sm" type="button" data-action="copy-code" data-code="${location.origin}/family/users?invite=${encodeURIComponent(i.code)}">${ctx.tr("Copy link")}</button>
                    ${canManage ? html`<button class="btn sm danger" type="button" data-action="revoke-invite" data-id="${i.id}">${ctx.tr("Revoke")}</button>` : ""}
                  </div>
                </li>`,
            ),
          )}</ul>
        </div>` : ""}
    </div>`;
}

function joinWithCodeCard(ctx) {
  const prefill = inviteFromUrl();
  return html`
    <div class="card">
      <h2>${ctx.tr("Join a family")}</h2>
      <form class="form" data-form="invite-accept">
        <label class="field full">${ctx.tr("Invite token")}<input name="code" value="${prefill}" placeholder="${ctx.tr("Paste invite token from a family admin")}" required></label>
        <div class="actions"><button class="btn sm primary">${ctx.tr("Join family")}</button></div>
      </form>
    </div>`;
}

function elderLinksCard(ctx, access) {
  const links = access.elder_links ?? [];
  if (!links.length) return "";
  return html`
    <div class="card tint-card-lilac">
      <h2>👵 ${ctx.tr("Elder companion screen access")}</h2>
      <p class="muted" style="font-size:14px;margin-bottom:10px">${ctx.tr("Parents open their screen via a private link without needing a password. Rotate the link if it was shared by mistake.")}</p>
      <ul class="rows compact">${join(
        links.map((e) => {
          const path = `${location.origin}/link/${e.link_token}`;
          return html`
            <li class="row">
              <div class="main">
                <strong>${e.name}</strong>
                <small class="code-box" style="margin-top:4px">${path}</small>
                <div class="link-qr" data-qr="${e.member_id}" hidden></div>
              </div>
              <div class="side">
                <button class="btn sm" type="button" data-action="copy-code" data-code="${path}">${ctx.tr("Copy URL")}</button>
                <button class="btn sm" type="button" data-action="show-qr" data-member="${e.member_id}">${ctx.tr("Show QR code")}</button>
                <button class="btn sm" type="button" data-action="rotate-link" data-member="${e.member_id}">${ctx.tr("Rotate link")}</button>
              </div>
            </li>`;
        }),
      )}</ul>
    </div>`;
}

function sessionsCard(ctx, sessions) {
  return html`
    <div class="card">
      <h2>${ctx.tr("Active devices & sessions")} <small>${sessions.length}</small></h2>
      <ul class="rows compact">${join(
        sessions.map(
          (s) => html`
            <li class="row">
              <div class="main">
                <strong>${s.device_label || ctx.tr("Browser session")}</strong> ${s.current ? html`<span class="chip ok">${ctx.tr("This device")}</span>` : ""}
                <small>${ctx.tr("Last active {when}", { when: istStamp(s.last_seen_at) })}</small>
              </div>
              <div class="side">
                ${s.current ? "" : html`<button class="btn sm danger" type="button" data-action="revoke-session" data-id="${s.id}">${ctx.tr("Revoke")}</button>`}
              </div>
            </li>`,
        ),
      )}</ul>
    </div>`;
}

async function applyAuthResult(ctx, res) {
  localStorage.setItem(AUTH_TOKEN_KEY, res.token);
  ctx.authUser = res.user;
  ctx.authMode = null;
  const fams = res.user?.families ?? [];
  const active = fams.find((f) => f.family_id === ctx.familyId) ?? fams[0] ?? null;
  if (active?.family_id) {
    ctx.familyId = active.family_id;
    localStorage.setItem("familyId", String(active.family_id));
  }
  ctx.extra = {};
  return active?.elder_link ?? null;
}

export default {
  id: "users",
  label: "Users & access",
  allowAnonymous: true,
  async load(ctx) {
    const token = localStorage.getItem(AUTH_TOKEN_KEY);
    let me = null;
    let sessions = [];
    if (token) {
      const meRes = await ctx.api("/v1/auth/me").catch(() => null);
      if (meRes?.user) {
        me = meRes.user;
        ctx.authUser = me;
        sessions = await ctx.api("/v1/auth/sessions").catch(() => []);
      } else {
        localStorage.removeItem(AUTH_TOKEN_KEY);
        ctx.authUser = null;
      }
    }
    const access = ctx.familyId
      ? await ctx.api(`/v1/families/${ctx.familyId}/users`).catch(() => ({ claimed: false, users: [], invites: [], elder_links: [] }))
      : { claimed: false, users: [], invites: [], elder_links: [] };
    return { me, sessions, access };
  },
  render(ctx) {
    const info = ctx.extra.users ?? {};
    if (!info.me) return authLanding(ctx);
    return html`
      <div class="grid">
        ${accountSummaryCard(ctx, info.me)}
        <div class="cols">
          <div class="grid">
            ${familyAccessCard(ctx, info.me, info.access ?? {})}
            ${elderLinksCard(ctx, info.access ?? {})}
            ${sessionsCard(ctx, info.sessions ?? [])}
          </div>
          <div class="grid">
            ${invitesCard(ctx, info.me, info.access ?? {})}
            ${joinWithCodeCard(ctx)}
          </div>
        </div>
      </div>`;
  },
  actions: {
    "auth-tab"(ctx, d) {
      ctx.authMode = d.mode;
      ctx.render();
    },
    "user-edit"(ctx, d) {
      ctx.editing = d.key;
      ctx.render();
    },
    "user-cancel"(ctx) {
      ctx.editing = null;
      ctx.render();
    },
    async "auth-logout"(ctx, _d, btn) {
      await ctx.run(async () => {
        await ctx.api("/v1/auth/logout", { method: "POST" }).catch(() => null);
        localStorage.removeItem(AUTH_TOKEN_KEY);
        localStorage.removeItem("familyId");
        localStorage.removeItem("elderToken");
        ctx.authUser = null;
        ctx.familyId = null;
        ctx.data = null;
        ctx.extra = {};
      }, ctx.tr("Signed out."), btn);
      ctx.go("home");
    },
    "switch-family"(ctx, d) {
      ctx.familyId = Number(d.id);
      localStorage.setItem("familyId", String(ctx.familyId));
      ctx.extra = {};
      ctx.toast(ctx.tr("Switched family workspace."));
      ctx.refresh();
    },
    "claim-family"(ctx, _d, btn) {
      ctx.run(async () => {
        await ctx.api(`/v1/auth/families/${ctx.familyId}/claim`, { method: "POST" });
        delete ctx.extra.users;
      }, ctx.tr("Family workspace claimed."), btn);
    },
    "copy-code"(ctx, d) {
      navigator.clipboard?.writeText(d.code);
      ctx.toast(ctx.tr("Copied to clipboard."));
    },
    "revoke-invite"(ctx, d, btn) {
      ctx.run(async () => {
        await ctx.api(`/v1/families/${ctx.familyId}/invites/${d.id}`, { method: "DELETE" });
        delete ctx.extra.users;
      }, ctx.tr("Invite revoked."), btn);
    },
    "remove-user"(ctx, d, btn) {
      ctx.run(async () => {
        await ctx.api(`/v1/families/${ctx.familyId}/users/${d.id}`, { method: "DELETE" });
        delete ctx.extra.users;
      }, ctx.tr("User access removed."), btn);
    },
    "revoke-session"(ctx, d, btn) {
      ctx.run(async () => {
        await ctx.api(`/v1/auth/sessions/${d.id}`, { method: "DELETE" });
        delete ctx.extra.users;
      }, ctx.tr("Device session revoked."), btn);
    },
    async "show-qr"(ctx, d) {
      const box = document.querySelector(`[data-qr="${d.member}"]`);
      if (!box) return;
      const res = await fetch(`/v1/families/${ctx.familyId}/members/${d.member}/link_qr?origin=${encodeURIComponent(location.origin)}`, { headers: authHeaders() });
      if (!res.ok) return ctx.toast(ctx.tr("Something went wrong. Please try again."));
      box.innerHTML = `${await res.text()}<small>${ctx.tr("Scan this with the Raag app on her phone. Open this page from the computer's network address, not localhost, so her phone can reach it.")}</small>`;
      box.hidden = false;
    },
    "rotate-link"(ctx, d, btn) {
      ctx.run(async () => {
        const res = await ctx.api(`/v1/families/${ctx.familyId}/members/${d.member}/rotate_link`, { method: "POST" });
        if (res?.link_token) localStorage.setItem("elderToken", res.link_token);
        delete ctx.extra.users;
      }, ctx.tr("Companion link rotated."), btn);
    },
  },
  forms: {
    async "auth-login"(ctx, f, form) {
      let ok = false;
      let elderLink = null;
      await ctx.run(async () => {
        const res = await ctx.api("/v1/auth/login", {
          method: "POST",
          body: { email: f.get("email"), password: f.get("password") },
        });
        elderLink = await applyAuthResult(ctx, res);
        form.reset();
        ok = true;
      }, ctx.tr("Signed in."));
      if (ok) {
        if (elderLink) location.assign(elderLink);
        else ctx.go("home");
      }
    },
    async "auth-register"(ctx, f, form) {
      let ok = false;
      let elderLink = null;
      await ctx.run(async () => {
        const code = String(f.get("invite_code") || "").trim() || null;
        const res = await ctx.api("/v1/auth/register", {
          method: "POST",
          body: {
            name: f.get("name"),
            email: f.get("email"),
            password: f.get("password"),
            language: f.get("language"),
            phone: String(f.get("phone") || "").trim() || null,
            claim_family_id: ctx.familyId,
            invite_code: code,
          },
        });
        elderLink = await applyAuthResult(ctx, res);
        form.reset();
        ctx.setLanguage(res.user?.language);
        ok = true;
      }, ctx.tr("Account created."));
      if (ok) {
        if (elderLink) location.assign(elderLink);
        else ctx.go("home");
      }
    },
    "profile-save"(ctx, f) {
      ctx.run(async () => {
        const res = await ctx.api("/v1/auth/me", {
          method: "PATCH",
          body: { name: f.get("name"), phone: f.get("phone"), language: f.get("language") },
        });
        ctx.authUser = res.user;
        ctx.editing = null;
        delete ctx.extra.users;
        ctx.setLanguage(res.user?.language);
      }, ctx.tr("Profile saved."));
    },
    "password-save"(ctx, f, form) {
      ctx.run(async () => {
        await ctx.api("/v1/auth/me", {
          method: "PATCH",
          body: { current_password: f.get("current_password"), new_password: f.get("new_password") },
        });
        ctx.editing = null;
        form.reset();
        delete ctx.extra.users;
      }, ctx.tr("Password updated."));
    },
    "invite-create"(ctx, f, form) {
      ctx.run(async () => {
        const email = String(f.get("email") || "").trim() || null;
        const memberId = f.get("member_id") ? Number(f.get("member_id")) : null;
        const memberRole = memberId ? null : (f.get("member_role") || null);
        await ctx.api(`/v1/families/${ctx.familyId}/invites`, {
          method: "POST",
          body: { role: f.get("role"), member_role: memberRole, email, member_id: memberId },
        });
        form.reset();
        delete ctx.extra.users;
      }, ctx.tr("Invite token created."));
    },
    async "invite-accept"(ctx, f, form) {
      let ok = false;
      await ctx.run(async () => {
        const code = String(f.get("code") || "").trim();
        const res = await ctx.api(`/v1/auth/invites/${encodeURIComponent(code)}/accept`, { method: "POST" });
        ctx.familyId = res.family_id;
        localStorage.setItem("familyId", String(res.family_id));
        ctx.extra = {};
        form.reset();
        ok = true;
      }, ctx.tr("Joined family workspace."));
      if (ok) ctx.go("home");
    },
  },
};

document.addEventListener("change", (ev) => {
  const sel = ev.target.closest?.("select[data-role-user]");
  if (!sel || !window.__raagCtx) return;
  const ctx = window.__raagCtx;
  const userId = Number(sel.dataset.roleUser);
  ctx.run(async () => {
    await ctx.api(`/v1/families/${ctx.familyId}/users/${userId}`, {
      method: "PATCH",
      body: { role: sel.value },
    });
    delete ctx.extra.users;
  }, ctx.tr("Role updated."));
});
