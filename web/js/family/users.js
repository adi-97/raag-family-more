import { AUTH_TOKEN_KEY, html, istStamp, join, raw } from "../lib.js";
import { languageName, pickerOptions } from "../languages.js";
import { empty } from "./ui.js";

const ROLES = [
  ["admin", "Admin · Full access & invites"],
  ["caregiver", "Caregiver · Manage care, bills & orders"],
  ["viewer", "Viewer · Read-only updates"],
];

function authLanding(ctx) {
  const claimNote = ctx.familyId
    ? html`<p class="chip ok" style="justify-self:start">✓ Active demo family #${ctx.familyId} will be linked to your new account</p>`
    : "";
  return html`
    <div class="auth-shell">
      <div class="card tint-card-blue">
        <h2>🔐 User Accounts &amp; Family Access</h2>
        <p class="muted">Create an account to claim ownership of a family, invite co-caregivers with role permissions, and manage active sessions across devices.</p>
        ${claimNote}
      </div>

      <div class="auth-grid">
        <div class="card">
          <h2>Sign in</h2>
          <form class="form" data-form="auth-login">
            <label class="field full">Email<input name="email" type="email" placeholder="priya@example.com" required></label>
            <label class="field full">Password<input name="password" type="password" placeholder="••••••••" required></label>
            <div class="actions"><button class="btn primary">Sign in</button></div>
          </form>
        </div>

        <div class="card">
          <h2>Create account</h2>
          <form class="form" data-form="auth-register">
            <label class="field">Your name<input name="name" placeholder="Priya" required maxlength="120"></label>
            <label class="field">Language<select name="language">${raw(pickerOptions(ctx.lang))}</select></label>
            <label class="field full">Email<input name="email" type="email" placeholder="priya@example.com" required></label>
            <label class="field">Phone (optional)<input name="phone" type="tel" placeholder="+91 98400 12345"></label>
            <label class="field">Password (8+ chars)<input name="password" type="password" minlength="8" placeholder="At least 8 characters" required></label>
            <label class="field full">Invite code (optional — leave blank to create/claim family)<input name="invite_code" placeholder="Paste code if joining an existing family"></label>
            <div class="actions"><button class="btn primary">Create account</button></div>
          </form>
        </div>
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
          <button class="btn sm" type="button" data-action="user-edit" data-key="me:profile">Edit profile</button>
          <button class="btn sm" type="button" data-action="user-edit" data-key="me:password">Change password</button>
          <button class="btn sm danger" type="button" data-action="auth-logout">Sign out</button>
        </div>
      </div>

      ${fams.length ? html`
        <div class="family-switcher">
          ${join(
            fams.map(
              (f) => html`<button type="button" class="fam-switch-btn ${f.family_id === ctx.familyId ? "active" : ""}" data-action="switch-family" data-id="${f.family_id}">${f.label} (${f.role})</button>`,
            ),
          )}
        </div>` : ""}

      ${editingProfile ? html`
        <form class="form" data-form="profile-save" style="margin-top:14px;padding-top:14px;border-top:1px solid var(--line)">
          <label class="field">Name<input name="name" value="${me.name}" required></label>
          <label class="field">Phone<input name="phone" value="${me.phone ?? ""}" placeholder="+91…"></label>
          <label class="field">Language<select name="language">${raw(pickerOptions(me.language))}</select></label>
          <div class="actions">
            <button class="btn primary sm">Save profile</button>
            <button class="btn sm" type="button" data-action="user-cancel">Cancel</button>
          </div>
        </form>` : ""}

      ${editingPass ? html`
        <form class="form" data-form="password-save" style="margin-top:14px;padding-top:14px;border-top:1px solid var(--line)">
          <label class="field">Current password<input name="current_password" type="password" required></label>
          <label class="field">New password (8+ chars)<input name="new_password" type="password" minlength="8" required></label>
          <div class="actions">
            <button class="btn primary sm">Update password</button>
            <button class="btn sm" type="button" data-action="user-cancel">Cancel</button>
          </div>
        </form>` : ""}
    </div>`;
}

function familyAccessCard(ctx, me, access) {
  if (!ctx.familyId) {
    return html`<div class="card"><h2>Family workspace</h2><p class="muted">Join a family with an invite code on the right, or seed a demo family from the header.</p></div>`;
  }
  if (!access.claimed) {
    return html`
      <div class="card tint-card-amber">
        <h2>Claim this family workspace</h2>
        <p class="muted">This demo family doesn't have an assigned account owner yet. Claim it to manage caregiver roles and invite family members.</p>
        <div class="card-actions"><button class="btn primary sm" type="button" data-action="claim-family">Claim as Owner</button></div>
      </div>`;
  }

  const myMembership = (access.users ?? []).find((u) => u.user_id === me.id);
  const canManage = myMembership && ["owner", "admin"].includes(myMembership.role);
  const rows = access.users ?? [];

  return html`
    <div class="card">
      <h2>Family accounts &amp; permissions <small>${rows.length} user${rows.length === 1 ? "" : "s"}</small></h2>
      ${rows.length ? html`<ul class="rows">${join(
        rows.map((u) => {
          const isOwner = u.role === "owner";
          return html`
            <li class="row">
              <div class="main">
                <strong>${u.name}</strong> <span class="role-tag ${u.role}">${u.role}</span>
                <small>${u.email}${u.member_name ? ` · linked to ${u.member_name}` : ""}</small>
              </div>
              <div class="side">
                ${canManage && !isOwner
                  ? html`
                      <select class="role-select-sm" data-role-user="${u.user_id}" aria-label="Role for ${u.name}">
                        ${join(ROLES.map(([val]) => html`<option value="${val}" ${val === u.role ? "selected" : ""}>${val}</option>`))}
                      </select>
                      <button class="btn sm danger" type="button" data-action="remove-user" data-id="${u.user_id}">Remove</button>`
                  : !isOwner && u.user_id === me.id
                    ? html`<button class="btn sm danger" type="button" data-action="remove-user" data-id="${u.user_id}">Leave</button>`
                    : ""}
              </div>
            </li>`;
        }),
      )}</ul>` : empty("No accounts linked yet.")}
    </div>`;
}

function invitesCard(ctx, me, access) {
  const myMembership = (access.users ?? []).find((u) => u.user_id === me.id);
  const canManage = myMembership && ["owner", "admin"].includes(myMembership.role);
  const invites = access.invites ?? [];
  const adultMembers = ctx.members("adult", "me");

  return html`
    <div class="card">
      <h2>Invite co-caregivers</h2>
      ${canManage
        ? html`
          <form class="form" data-form="invite-create">
            <label class="field">Role<select name="role">${join(ROLES.map(([k, label]) => html`<option value="${k}" ${k === "caregiver" ? "selected" : ""}>${label}</option>`))}</select></label>
            <label class="field">Link to household member<select name="member_id"><option value="">Create new adult profile</option>${join(adultMembers.map((m) => html`<option value="${m.id}">${m.form_of_address || m.name}</option>`))}</select></label>
            <label class="field full">Restrict to email (optional)<input name="email" type="email" placeholder="rahul@example.com"></label>
            <div class="actions"><button class="btn primary sm">Generate invite code</button></div>
          </form>`
        : html`<p class="muted">${access.claimed ? "Only family owners and admins can create new invites." : "Claim this family first to invite others."}</p>`}

      ${invites.length ? html`
        <div style="margin-top:14px">
          <small class="muted" style="font-weight:600;display:block;margin-bottom:6px">Open invites (valid 7 days)</small>
          <ul class="rows compact">${join(
            invites.map(
              (i) => html`
                <li class="row">
                  <div class="main">
                    <span class="code-box">${i.code}</span> <span class="role-tag ${i.role}">${i.role}</span>
                    ${i.email ? html`<small>For ${i.email}</small>` : html`<small>Anyone with this code</small>`}
                  </div>
                  <div class="side">
                    <button class="btn sm" type="button" data-action="copy-code" data-code="${i.code}">Copy</button>
                    ${canManage ? html`<button class="btn sm danger" type="button" data-action="revoke-invite" data-id="${i.id}">Revoke</button>` : ""}
                  </div>
                </li>`,
            ),
          )}</ul>
        </div>` : ""}
    </div>`;
}

function joinWithCodeCard() {
  return html`
    <div class="card">
      <h2>Join another family</h2>
      <form class="form" data-form="invite-accept">
        <label class="field full">Invite code<input name="code" placeholder="Paste invite code from a family admin" required></label>
        <div class="actions"><button class="btn sm primary">Accept invite</button></div>
      </form>
    </div>`;
}

function elderLinksCard(ctx, access) {
  const links = access.elder_links ?? [];
  if (!links.length) return "";
  return html`
    <div class="card tint-card-lilac">
      <h2>👵 Elder companion screen access</h2>
      <p class="muted" style="font-size:14px;margin-bottom:10px">Parents open their screen via a private link without needing a password. Rotate the link if it was shared by mistake.</p>
      <ul class="rows compact">${join(
        links.map((e) => {
          const path = `${location.origin}/link/${e.link_token}`;
          return html`
            <li class="row">
              <div class="main">
                <strong>${e.name}</strong>
                <small class="code-box" style="margin-top:4px">${path}</small>
              </div>
              <div class="side">
                <button class="btn sm" type="button" data-action="copy-code" data-code="${path}">Copy URL</button>
                <button class="btn sm" type="button" data-action="rotate-link" data-member="${e.member_id}">Rotate link</button>
              </div>
            </li>`;
        }),
      )}</ul>
    </div>`;
}

function sessionsCard(sessions) {
  return html`
    <div class="card">
      <h2>Active devices &amp; sessions <small>${sessions.length}</small></h2>
      <ul class="rows compact">${join(
        sessions.map(
          (s) => html`
            <li class="row">
              <div class="main">
                <strong>${s.device_label || "Browser session"}</strong> ${s.current ? html`<span class="chip ok">This device</span>` : ""}
                <small>Last active ${istStamp(s.last_seen_at)}</small>
              </div>
              <div class="side">
                ${s.current ? "" : html`<button class="btn sm danger" type="button" data-action="revoke-session" data-id="${s.id}">Revoke</button>`}
              </div>
            </li>`,
        ),
      )}</ul>
    </div>`;
}

async function applyAuthResult(ctx, res) {
  localStorage.setItem(AUTH_TOKEN_KEY, res.token);
  ctx.authUser = res.user;
  const firstFam = res.user?.families?.[0]?.family_id;
  if (!ctx.familyId && firstFam) {
    ctx.familyId = firstFam;
    localStorage.setItem("familyId", String(firstFam));
  }
  delete ctx.extra.users;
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
            ${sessionsCard(info.sessions ?? [])}
          </div>
          <div class="grid">
            ${invitesCard(ctx, info.me, info.access ?? {})}
            ${joinWithCodeCard()}
          </div>
        </div>
      </div>`;
  },
  actions: {
    "user-edit"(ctx, d) {
      ctx.editing = d.key;
      ctx.render();
    },
    "user-cancel"(ctx) {
      ctx.editing = null;
      ctx.render();
    },
    "auth-logout"(ctx, _d, btn) {
      ctx.run(async () => {
        await ctx.api("/v1/auth/logout", { method: "POST" }).catch(() => null);
        localStorage.removeItem(AUTH_TOKEN_KEY);
        ctx.authUser = null;
        delete ctx.extra.users;
      }, "Signed out.", btn);
    },
    "switch-family"(ctx, d) {
      ctx.familyId = Number(d.id);
      localStorage.setItem("familyId", String(ctx.familyId));
      ctx.extra = {};
      ctx.toast("Switched family workspace.");
      ctx.refresh();
    },
    "claim-family"(ctx, _d, btn) {
      ctx.run(async () => {
        await ctx.api(`/v1/auth/families/${ctx.familyId}/claim`, { method: "POST" });
        delete ctx.extra.users;
      }, "Family workspace claimed.", btn);
    },
    "copy-code"(ctx, d) {
      navigator.clipboard?.writeText(d.code);
      ctx.toast("Copied to clipboard.");
    },
    "revoke-invite"(ctx, d, btn) {
      ctx.run(async () => {
        await ctx.api(`/v1/families/${ctx.familyId}/invites/${d.id}`, { method: "DELETE" });
        delete ctx.extra.users;
      }, "Invite revoked.", btn);
    },
    "remove-user"(ctx, d, btn) {
      ctx.run(async () => {
        await ctx.api(`/v1/families/${ctx.familyId}/users/${d.id}`, { method: "DELETE" });
        delete ctx.extra.users;
      }, "User access removed.", btn);
    },
    "revoke-session"(ctx, d, btn) {
      ctx.run(async () => {
        await ctx.api(`/v1/auth/sessions/${d.id}`, { method: "DELETE" });
        delete ctx.extra.users;
      }, "Device session revoked.", btn);
    },
    "rotate-link"(ctx, d, btn) {
      ctx.run(async () => {
        const res = await ctx.api(`/v1/families/${ctx.familyId}/members/${d.member}/rotate_link`, { method: "POST" });
        if (res?.link_token) localStorage.setItem("elderToken", res.link_token);
        delete ctx.extra.users;
      }, "Companion link rotated.", btn);
    },
  },
  forms: {
    "auth-login"(ctx, f, form) {
      ctx.run(async () => {
        const res = await ctx.api("/v1/auth/login", {
          method: "POST",
          body: { email: f.get("email"), password: f.get("password") },
        });
        await applyAuthResult(ctx, res);
        form.reset();
      }, "Signed in.");
    },
    "auth-register"(ctx, f, form) {
      ctx.run(async () => {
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
        await applyAuthResult(ctx, res);
        form.reset();
      }, "Account created.");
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
      }, "Profile saved.");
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
      }, "Password updated.");
    },
    "invite-create"(ctx, f, form) {
      ctx.run(async () => {
        const email = String(f.get("email") || "").trim() || null;
        const memberId = f.get("member_id") ? Number(f.get("member_id")) : null;
        await ctx.api(`/v1/families/${ctx.familyId}/invites`, {
          method: "POST",
          body: { role: f.get("role"), email, member_id: memberId },
        });
        form.reset();
        delete ctx.extra.users;
      }, "Invite code created.");
    },
    "invite-accept"(ctx, f, form) {
      ctx.run(async () => {
        const code = String(f.get("code") || "").trim();
        const res = await ctx.api(`/v1/auth/invites/${encodeURIComponent(code)}/accept`, { method: "POST" });
        ctx.familyId = res.family_id;
        localStorage.setItem("familyId", String(res.family_id));
        ctx.extra = {};
        form.reset();
      }, "Joined family workspace.");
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
  }, "Role updated.");
});
