import { html, istDate, join, rupees } from "../lib.js";
import { chip, dayText, dualClock, deleteButton, editActions, empty, isEditing, memberOptions, paise, rupeesInput, sharedActions, titleOf } from "./ui.js";
import { describe, readSchedule, repeatOf, scheduleFields } from "./schedule.js";
import { deleteGreeting, greetingActions, greetingForms, greetingsCard, isGreetingKey, loadGreetings } from "./greetings.js";
import { byDay, foldedRows, openSection, sectionActions, sectionTabs } from "./sections.js";

export const KIND = {
  medicine: "💊", check_in: "☎️", vaccine: "💉", appointment: "🩺", fee: "🏫", bill: "🧾", school: "🎒", brief: "📝", greeting: "🎉",
  video_call: "📹", renewal: "🛡️", household: "🏠", habit: "🌱", pet: "🐾", plant: "🪴", festival: "🪔", birthday: "🎂", other: "📌",
};
const ADDABLE = [
  ["appointment", "Doctor appointment"], ["other", "Task or errand"], ["household", "Home chore or repair"], ["renewal", "Renewal (insurance, licence)"], ["vaccine", "Vaccine"],
  ["school", "School"], ["fee", "Fee"], ["video_call", "Family video call"], ["habit", "Habit (walk, water)"],
];
const GROUPS = [
  ["health", "🩺", "Health"], ["bills", "🏠", "Bills & home"], ["kids", "🎒", "Kids"], ["family", "💛", "Family"], ["other", "📌", "Other"],
];
const PAGE = "reminders";
const PER_GROUP = 3;
const MANAGED = { medicine: ["medical", "Edit in Medical"], bill: ["bills", "Edit in Bills"] };

const key = (r) => `reminder:${r.id}`;
const reminders = (ctx) => (ctx.extra.reminders ?? []).filter((r) => r.kind !== "greeting");

function channelFor(ctx, memberId) {
  const m = ctx.data.members.find((x) => x.id === memberId);
  return m?.role === "elder" ? { channel: "call", done_rule: "ack" } : { channel: "notification", done_rule: "tap" };
}

function nextLabel(ctx, r) {
  if (!r.active) return ctx.tr("paused");
  if (!r.next_at_ist) return ctx.tr("nothing coming up");
  return ctx.tr("next {when}", { when: `${dayText(istDate(r.next_at_ist), ctx.todayIst())}, ${dualClock(r.next_at_ist)}` });
}

function editForm(ctx, r) {
  return html`
    <li class="row editing"><form class="form" data-form="edit" data-id="${r.id}" data-repeat="${repeatOf(r.schedule)}">
      <label class="field full">${ctx.tr("What")}<input name="title" value="${r.title}" required></label>
      <label class="field">${ctx.tr("Remind")}<select name="reminded">${memberOptions(ctx.members("elder", "me", "adult"), r.reminded_member_id)}</select></label>
      <label class="field">${ctx.tr("Amount ₹")}<input name="amount" type="number" min="0" value="${rupeesInput(r.amount_paise)}" placeholder="${ctx.tr("optional")}"></label>
      ${scheduleFields(r.schedule, ctx.todayIst())}
      ${editActions()}
    </form></li>`;
}

function row(ctx, r) {
  if (isEditing(ctx, key(r))) return editForm(ctx, r);
  const managed = MANAGED[r.kind];
  return html`
    <li class="row ${r.active ? "" : "paused"}">
      <div class="main"><strong>${KIND[r.kind] ?? "📌"} ${titleOf(r)}${r.amount_paise != null ? ` · ${rupees(r.amount_paise)}` : ""}</strong>
        <small>${describe(r.schedule)}</small>
        <small>${r.channel === "call" ? ctx.tr("For {for} → 📞 call to {to}", { for: ctx.memberName(r.for_member_id), to: ctx.memberName(r.reminded_member_id) }) : ctx.tr("For {for} → 🔔 {to}", { for: ctx.memberName(r.for_member_id), to: ctx.memberName(r.reminded_member_id) })} · ${nextLabel(ctx, r)}</small></div>
      <div class="side wrap">
        ${r.active ? "" : chip("paused", { paused: "mute" }, { paused: "paused" })}
        ${managed ? html`<button class="btn sm" data-tab="${managed[0]}">${ctx.tr(managed[1])} →</button>` : html`<button class="btn sm" data-action="edit" data-key="${key(r)}">${ctx.tr("Edit")}</button>`}
        <button class="btn sm" data-action="toggle" data-id="${r.id}" data-active="${r.active ? "0" : "1"}">${r.active ? ctx.tr("Pause") : ctx.tr("Resume")}</button>
        ${deleteButton(ctx, key(r))}
      </div>
    </li>`;
}

function groups(ctx) {
  const all = reminders(ctx);
  if (!all.length) return html`<div class="card">${empty(ctx.tr("No reminders yet."))}</div>`;
  const known = GROUPS.map(([id]) => id);
  return html`<div class="group-grid">${join(GROUPS.map(([id, icon, label]) => {
    const rows = all.filter((r) => (known.includes(r.category) ? r.category : "other") === id);
    if (!rows.length) return "";
    return html`<section class="card section"><h2>${icon} ${ctx.tr(label)} <small>${rows.length}</small></h2>${foldedRows(ctx, PAGE, id, rows, (r) => row(ctx, r), PER_GROUP)}</section>`;
  }))}</div>`;
}

const upcoming = (ctx) => ctx.data.upcoming.filter((u) => u.status === "delivered" || !ctx.isPast(u.at_ist));

function upcomingRow(ctx, u) {
  return html`
    <li class="row">
      <div class="main"><strong>${KIND[u.kind] ?? "📌"} ${titleOf(u)}</strong>
        <small>${dualClock(u.at_ist)} · ${ctx.memberName(u.reminded_member_id)}${u.outcome_text ? ` · ${ctx.tr("said “{text}”", { text: u.outcome_text })}` : ""}</small></div>
      <div class="side">${chip(u.status)}${u.status === "delivered" && u.event_id ? html`<button class="btn sm" data-action="done" data-id="${u.event_id}">${ctx.tr("Done")}</button>` : ""}</div>
    </li>`;
}

function upcomingList(ctx) {
  const rows = upcoming(ctx);
  if (!rows.length) return html`<div class="card">${empty(ctx.tr("Nothing in the next few days."))}</div>`;
  return html`<div class="group-grid">${join(byDay(ctx, rows, (u) => u.at_ist).map((g) => html`
    <section class="card section"><h2>${g.label} <small>${g.rows.length}</small></h2>${foldedRows(ctx, PAGE, g.day, g.rows, (u) => upcomingRow(ctx, u), PER_GROUP)}</section>`))}</div>`;
}

function addForm(ctx) {
  const elder = ctx.members("elder")[0];
  return html`
    <form class="form" data-form="add" data-repeat="once">
      <label class="field full">${ctx.tr("What")}<input name="title" placeholder="${ctx.tr("Eye check-up at City Care")}" required></label>
      <label class="field">${ctx.tr("Kind")}<select name="kind">${join(ADDABLE.map(([k, label]) => html`<option value="${k}">${KIND[k]} ${ctx.tr(label)}</option>`))}</select></label>
      <label class="field">${ctx.tr("For")}<select name="for">${memberOptions(ctx.members("me", "adult", "elder", "child"), elder?.id)}</select></label>
      <label class="field">${ctx.tr("Remind")}<select name="reminded">${memberOptions(ctx.members("elder", "me", "adult"), ctx.owner()?.id)}</select></label>
      <label class="field">${ctx.tr("Amount ₹")}<input name="amount" type="number" min="0" placeholder="${ctx.tr("optional")}"></label>
      ${scheduleFields({ type: "once", at: `${ctx.todayIst()}T18:00:00+05:30` }, ctx.todayIst())}
      <div class="actions"><button class="btn primary">${ctx.tr("Add reminder")}</button><small class="muted">${ctx.tr("Parents get a phone call; everyone else gets a notification.")}</small></div>
    </form>`;
}

const SECTIONS = {
  coming: upcomingList,
  all: groups,
  greetings: greetingsCard,
  add: (ctx) => html`<div class="card"><h2>${ctx.tr("Add a reminder")}</h2>${addForm(ctx)}</div>`,
};

function sectionsFor(ctx) {
  return [
    { id: "coming", icon: "⏰", label: "Coming up" },
    { id: "all", icon: "📋", label: "All reminders", count: reminders(ctx).length },
    ...(ctx.members("elder").length ? [{ id: "greetings", icon: "🎉", label: "Greetings" }] : []),
    { id: "add", icon: "➕", label: "Add a reminder" },
  ];
}

const url = (ctx, id) => `/v1/families/${ctx.familyId}/reminders${id ? `/${id}` : ""}`;

export default {
  id: "reminders",
  label: "Reminders",
  async load(ctx) {
    const [list, greetings] = await Promise.all([ctx.api(url(ctx)), loadGreetings(ctx)]);
    return Object.assign(list, { greetings });
  },
  render(ctx) {
    const sections = sectionsFor(ctx);
    return html`
      <div class="grid">
        ${sectionTabs(ctx, PAGE, sections)}
        ${SECTIONS[openSection(ctx, PAGE, sections).id](ctx)}
      </div>`;
  },
  actions: {
    ...sharedActions,
    ...sectionActions,
    ...greetingActions,
    done(ctx, d) {
      ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/events/${d.id}/done`, { method: "POST" }), ctx.tr("Marked done."));
    },
    toggle(ctx, d, b) {
      const active = d.active === "1";
      ctx.run(() => ctx.api(url(ctx, d.id), { method: "PATCH", body: { active } }), active ? ctx.tr("Resumed.") : ctx.tr("Paused. No reminders until you resume."), b);
    },
    delete(ctx, d, b) {
      if (isGreetingKey(d.key)) return deleteGreeting(ctx, d.key, b);
      ctx.confirming = null;
      ctx.run(() => ctx.api(url(ctx, d.key.split(":")[1]), { method: "DELETE" }), ctx.tr("Reminder removed."), b);
    },
  },
  forms: {
    ...greetingForms,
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
      }, ctx.tr("Reminder added."));
    },
    edit(ctx, f, form) {
      const reminded = Number(f.get("reminded"));
      ctx.run(async () => {
        await ctx.api(url(ctx, form.dataset.id), {
          method: "PATCH",
          body: { title: f.get("title"), reminded_member_id: reminded, amount_paise: paise(f.get("amount")), schedule: readSchedule(f), channel: channelFor(ctx, reminded).channel },
        });
        ctx.editing = null;
      }, ctx.tr("Saved."));
    },
  },
};
