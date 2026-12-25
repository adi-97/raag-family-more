import { dayLabel, html, istDate, join, rupees, time12 } from "../lib.js";
import { chip, deleteButton, editActions, empty, isEditing, memberOptions, paise, rupeesInput, sharedActions } from "./ui.js";
import { describe, readSchedule, repeatOf, scheduleFields } from "./schedule.js";

export const KIND = {
  medicine: "💊", check_in: "☎️", vaccine: "💉", appointment: "🩺", fee: "🏫", bill: "🧾", school: "🎒", brief: "📝", greeting: "🎉",
  video_call: "📹", renewal: "🛡️", household: "🏠", habit: "🌱", other: "📌",
};
const ADDABLE = [
  ["appointment", "Doctor appointment"], ["other", "Task or errand"], ["household", "Home chore or repair"], ["renewal", "Renewal (insurance, licence)"], ["vaccine", "Vaccine"],
  ["school", "School"], ["fee", "Fee"], ["greeting", "Birthday or anniversary"], ["video_call", "Family video call"], ["habit", "Habit (walk, water)"],
];
const GROUPS = [
  ["health", "🩺 Health"], ["bills", "🏠 Bills & home"], ["kids", "🎒 Kids"], ["family", "💛 Family"], ["other", "📌 Other"],
];
const MANAGED = { medicine: ["medical", "Edit in Medical"], bill: ["bills", "Edit in Bills"] };

const key = (r) => `reminder:${r.id}`;
const reminders = (ctx) => ctx.extra.reminders ?? [];

function channelFor(ctx, memberId) {
  const m = ctx.data.members.find((x) => x.id === memberId);
  return m?.role === "elder" ? { channel: "call", done_rule: "ack" } : { channel: "notification", done_rule: "tap" };
}

function nextLabel(ctx, r) {
  if (!r.active) return "paused";
  if (!r.next_at_ist) return "nothing coming up";
  return `next ${dayLabel(istDate(r.next_at_ist), ctx.todayIst())}, ${time12(r.next_at_ist)}`;
}

function editForm(ctx, r) {
  return html`
    <li class="row editing"><form class="form" data-form="edit" data-id="${r.id}" data-repeat="${repeatOf(r.schedule)}">
      <label class="field full">What<input name="title" value="${r.title}" required></label>
      <label class="field">Remind<select name="reminded">${memberOptions(ctx.members("elder", "me", "adult"), r.reminded_member_id)}</select></label>
      <label class="field">Amount ₹<input name="amount" type="number" min="0" value="${rupeesInput(r.amount_paise)}" placeholder="optional"></label>
      ${scheduleFields(r.schedule, ctx.todayIst())}
      ${editActions()}
    </form></li>`;
}

function row(ctx, r) {
  if (isEditing(ctx, key(r))) return editForm(ctx, r);
  const managed = MANAGED[r.kind];
  return html`
    <li class="row ${r.active ? "" : "paused"}">
      <div class="main"><strong>${KIND[r.kind] ?? "📌"} ${r.title}${r.amount_paise != null ? ` · ${rupees(r.amount_paise)}` : ""}</strong>
        <small>${describe(r.schedule)}</small>
        <small>For ${ctx.memberName(r.for_member_id)} → ${r.channel === "call" ? "📞 call to" : "🔔"} ${ctx.memberName(r.reminded_member_id)} · ${nextLabel(ctx, r)}</small></div>
      <div class="side wrap">
        ${r.active ? "" : chip("paused", { paused: "mute" }, { paused: "paused" })}
        ${managed ? html`<button class="btn sm" data-tab="${managed[0]}">${managed[1]} →</button>` : html`<button class="btn sm" data-action="edit" data-key="${key(r)}">Edit</button>`}
        <button class="btn sm" data-action="toggle" data-id="${r.id}" data-active="${r.active ? "0" : "1"}">${r.active ? "Pause" : "Resume"}</button>
        ${deleteButton(ctx, key(r))}
      </div>
    </li>`;
}

function groups(ctx) {
  const all = reminders(ctx);
  if (!all.length) return html`<div class="card">${empty("No reminders yet. Add one on the right.")}</div>`;
  return join(GROUPS.map(([id, label]) => {
    const rows = all.filter((r) => r.category === id);
    if (!rows.length) return "";
    return html`<section class="card section"><h2>${label} <small>${rows.length}</small></h2><ul class="rows">${join(rows.map((r) => row(ctx, r)))}</ul></section>`;
  }));
}

function upcomingList(ctx) {
  const today = ctx.todayIst();
  const rows = ctx.data.upcoming.slice(0, 12);
  if (!rows.length) return empty("Nothing in the next few days.");
  return html`<ul class="rows compact">${join(rows.map((u) => html`
    <li class="row">
      <div class="main"><strong>${KIND[u.kind] ?? "📌"} ${u.title}</strong>
        <small>${dayLabel(istDate(u.at_ist), today)}, ${time12(u.at_ist)} · ${ctx.memberName(u.reminded_member_id)}${u.outcome_text ? ` · said “${u.outcome_text}”` : ""}</small></div>
      <div class="side">${chip(u.status)}${u.status === "delivered" && u.event_id ? html`<button class="btn sm" data-action="done" data-id="${u.event_id}">Done</button>` : ""}</div>
    </li>`))}</ul>`;
}

function addForm(ctx) {
  const elder = ctx.members("elder")[0];
  return html`
    <form class="form" data-form="add" data-repeat="once">
      <label class="field full">What<input name="title" placeholder="Eye check-up at City Care" required></label>
      <label class="field">Kind<select name="kind">${join(ADDABLE.map(([k, label]) => html`<option value="${k}">${KIND[k]} ${label}</option>`))}</select></label>
      <label class="field">For<select name="for">${memberOptions(ctx.members("me", "adult", "elder", "child"), elder?.id)}</select></label>
      <label class="field">Remind<select name="reminded">${memberOptions(ctx.members("elder", "me", "adult"), ctx.owner()?.id)}</select></label>
      <label class="field">Amount ₹<input name="amount" type="number" min="0" placeholder="optional"></label>
      ${scheduleFields({ type: "once", at: `${ctx.todayIst()}T18:00:00+05:30` }, ctx.todayIst())}
      <div class="actions"><button class="btn primary">Add reminder</button><small class="muted">Parents get a phone call; everyone else gets a notification.</small></div>
    </form>`;
}

const url = (ctx, id) => `/v1/families/${ctx.familyId}/reminders${id ? `/${id}` : ""}`;

export default {
  id: "reminders",
  label: "Reminders",
  load: (ctx) => ctx.api(url(ctx)),
  render(ctx) {
    return html`
      <div class="cols">
        <div class="grid">${groups(ctx)}</div>
        <div class="grid sticky">
          <div class="card"><h2>Add a reminder</h2>${addForm(ctx)}</div>
          <div class="card"><h2>Coming up <small>Next few days</small></h2>${upcomingList(ctx)}</div>
        </div>
      </div>`;
  },
  actions: {
    ...sharedActions,
    done(ctx, d) {
      ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/events/${d.id}/done`, { method: "POST" }), "Marked done.");
    },
    toggle(ctx, d, b) {
      const active = d.active === "1";
      ctx.run(() => ctx.api(url(ctx, d.id), { method: "PATCH", body: { active } }), active ? "Resumed." : "Paused. No reminders until you resume.", b);
    },
    delete(ctx, d, b) {
      ctx.confirming = null;
      ctx.run(() => ctx.api(url(ctx, d.key.split(":")[1]), { method: "DELETE" }), "Reminder removed.", b);
    },
  },
  forms: {
    add(ctx, f, form) {
      const reminded = Number(f.get("reminded"));
      ctx.run(async () => {
        await ctx.api(url(ctx), {
          method: "POST",
          body: {
            for_member_id: Number(f.get("for")),
            reminded_member_id: reminded,
            kind: f.get("kind"),
            title: f.get("title"),
            schedule: readSchedule(f),
            amount_paise: paise(f.get("amount")),
            ...channelFor(ctx, reminded),
          },
        });
        form.reset();
        form.dataset.repeat = "once";
        await ctx.api("/v1/tick", { method: "POST" }).catch(() => null);
      }, "Reminder added.");
    },
    edit(ctx, f, form) {
      const reminded = Number(f.get("reminded"));
      ctx.run(async () => {
        await ctx.api(url(ctx, form.dataset.id), {
          method: "PATCH",
          body: { title: f.get("title"), reminded_member_id: reminded, amount_paise: paise(f.get("amount")), schedule: readSchedule(f), channel: channelFor(ctx, reminded).channel },
        });
        ctx.editing = null;
      }, "Saved.");
    },
  },
};
