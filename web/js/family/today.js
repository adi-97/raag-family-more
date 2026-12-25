import { dayLabel, html, istDate, join, rupees, time12 } from "../lib.js";
import { chip, empty } from "./ui.js";
import { KIND } from "./reminders.js";
import { MONTHS } from "./schedule.js";

const LEVEL = { urgent: "Urgent", action: "Needs action", info: "Good to know" };
const INTAKE_TONE = { saved_shared: "ok", saved_private: "warn", escalated: "bad", dropped: "mute" };
const INTAKE_WORDS = { saved_shared: "saved", saved_private: "private", escalated: "escalated", dropped: "ignored" };

function elderStatus(ctx, elder) {
  const today = ctx.todayIst();
  const open = ctx.data.alerts.filter((a) => a.member_id === elder.id && !a.handled_by);
  const meds = ctx.data.upcoming.filter((u) => u.for_member_id === elder.id && u.kind === "medicine" && istDate(u.at_ist) === today);
  let tone = "green";
  let word = "Okay";
  if (open.some((a) => a.level === "urgent")) [tone, word] = ["red", "Needs you"];
  else if (open.some((a) => a.level === "action") || meds.some((m) => ["missed", "declined"].includes(m.status))) [tone, word] = ["amber", "Check in"];
  if (elder.status !== "active") [tone, word] = ["amber", elder.status === "paused" ? "Paused" : "Calls stopped"];
  const lines = meds.map((m) => (m.status === "done" ? `${m.title} taken` : ["missed", "declined"].includes(m.status) ? `${m.title} not confirmed` : `${m.title} at ${time12(m.at_ist)}`));
  const care = (ctx.data.care ?? []).find((c) => c.member_id === elder.id);
  const mood = care?.mood_trend?.at(-1);
  if (mood) lines.push(`mood ${mood.score}/5`);
  const bp = care?.readings?.find((r) => r.kind === "bp");
  if (bp) lines.push(bp.label);
  return html`<div class="status ${tone}"><span class="dot" aria-hidden="true"></span><span class="word">${word}</span><span><strong>${elder.form_of_address || elder.name}</strong> · ${lines.join(" · ") || "nothing due today"}</span></div>`;
}

function alerts(ctx) {
  const rows = ctx.data.alerts.slice(0, 8);
  if (!rows.length) return empty("No alerts. All calm.");
  const me = ctx.owner();
  return html`<ul class="rows">${join(rows.map((a) => html`
    <li class="row alert ${a.level} ${a.handled_by ? "done" : ""}">
      <div class="main"><strong>${LEVEL[a.level] ?? a.level}</strong> · <span class="muted">${time12(a.created_at_ist)}</span><small style="color:var(--ink)">${a.text}</small></div>
      <div class="side">${a.handled_by ? html`<small class="muted">${a.handled_by} has it</small>` : html`<button class="btn sm" data-action="handle" data-id="${a.id}" data-by="${me?.id}">I'll handle it</button>`}</div>
    </li>`))}</ul>`;
}

const CATEGORIES = [["health", "🩺 Health"], ["bills", "🏠 Bills & home"], ["kids", "🎒 Kids"], ["family", "💛 Family"], ["other", "📌 Other"]];
const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const MAX_IN_CELL = 3;

function calState(ctx) {
  ctx.cal ??= { month: ctx.todayIst().slice(0, 7), day: ctx.todayIst(), hidden: new Set(), routine: false };
  return ctx.cal;
}

function shiftMonth(month, delta) {
  const [y, m] = month.split("-").map(Number);
  const d = new Date(Date.UTC(y, m - 1 + delta, 1));
  return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, "0")}`;
}

function monthDays(month) {
  const [y, m] = month.split("-").map(Number);
  const first = new Date(Date.UTC(y, m - 1, 1));
  const lead = (first.getUTCDay() + 6) % 7;
  const count = new Date(Date.UTC(y, m, 0)).getUTCDate();
  const cells = Array.from({ length: lead }, () => null);
  for (let d = 1; d <= count; d += 1) cells.push(`${month}-${String(d).padStart(2, "0")}`);
  while (cells.length % 7) cells.push(null);
  return cells;
}

function visible(cal, entries) {
  return (entries ?? []).filter((e) => !cal.hidden.has(e.category) && (cal.routine || !e.routine));
}

function cell(ctx, cal, day, data) {
  if (!day) return html`<div class="cal-cell empty" aria-hidden="true"></div>`;
  const all = data.days?.[day] ?? [];
  const items = visible(cal, all);
  const routine = all.filter((e) => e.routine).length;
  const missed = all.some((e) => ["missed", "declined"].includes(e.status));
  const cls = [day === ctx.todayIst() ? "today" : "", day === cal.day ? "selected" : "", day < ctx.todayIst() ? "past" : ""].join(" ");
  return html`<button class="cal-cell ${cls}" data-action="cal-day" data-day="${day}" aria-label="${dayLabel(day)}: ${items.length} items">
    <span class="cal-num">${Number(day.slice(8))}${missed ? html`<i class="cal-flag" title="Something was missed"></i>` : ""}</span>
    ${join(items.slice(0, MAX_IN_CELL).map((e) => html`<span class="cal-pill ${e.category}">${KIND[e.kind] ?? "📌"} ${e.title}</span>`))}
    ${items.length > MAX_IN_CELL ? html`<span class="cal-more">+${items.length - MAX_IN_CELL} more</span>` : ""}
    ${!cal.routine && routine ? html`<span class="cal-routine" title="Medicines and check-ins">💊 ${routine}</span>` : ""}
  </button>`;
}

function agenda(ctx, cal, data) {
  const items = visible(cal, data.days?.[cal.day]);
  return html`<div class="cal-agenda"><h3>${dayLabel(cal.day, ctx.todayIst())} <small>${items.length ? `${items.length} item${items.length === 1 ? "" : "s"}` : ""}</small></h3>
    ${items.length ? html`<ul class="rows compact">${join(items.map((e) => html`<li class="row"><div class="main"><strong>${KIND[e.kind] ?? "📌"} ${time12(e.at_ist)} · ${e.title}${e.amount_paise != null ? ` · ${rupees(e.amount_paise)}` : ""}</strong>
      <small>For ${ctx.memberName(e.for_member_id)} → ${ctx.memberName(e.reminded_member_id)}</small></div>
      <div class="side">${e.status === "scheduled" ? "" : chip(e.status)}</div></li>`))}</ul>` : empty("Nothing planned for this day.")}</div>`;
}

function calendar(ctx) {
  const cal = calState(ctx);
  const data = ctx.extra.today ?? {};
  if (data.month !== cal.month) return html`<div class="card skeleton" style="height:420px"></div>`;
  const [y, m] = cal.month.split("-").map(Number);
  return html`
    <div class="cal-head">
      <div class="cal-nav">
        <button class="btn sm" data-action="cal-move" data-delta="-1" aria-label="Previous month">‹</button>
        <strong class="cal-title">${MONTHS[m - 1]} ${y}</strong>
        <button class="btn sm" data-action="cal-move" data-delta="1" aria-label="Next month">›</button>
        <button class="btn sm" data-action="cal-today">Today</button>
      </div>
      <div class="cal-filters">
        ${join(CATEGORIES.map(([k, label]) => html`<button class="cal-filter ${k}" data-action="cal-filter" data-cat="${k}" aria-pressed="${!cal.hidden.has(k)}">${label}</button>`))}
        <button class="cal-filter routine" data-action="cal-routine" aria-pressed="${cal.routine}">💊 Daily routine</button>
      </div>
    </div>
    <div class="cal-grid" role="grid">
      ${join(WEEKDAYS.map((d) => html`<div class="cal-dow">${d}</div>`))}
      ${join(monthDays(cal.month).map((day) => cell(ctx, cal, day, data)))}
    </div>
    ${agenda(ctx, cal, data)}`;
}

function approvals(ctx) {
  const open = (ctx.data.orders?.orders ?? []).filter((o) => o.approval?.status === "open");
  if (!open.length) return "";
  return html`<div class="card"><h2>Waiting for your approval</h2><ul class="rows">${join(open.map((o) => html`
    <li class="row"><div class="main"><strong>${o.items.map((i) => `${i.qty ?? 1} × ${i.name}`).join(", ")}</strong> from ${o.shop}<small>About ${rupees(o.approval.price_limit_paise)} · cash on delivery · for ${ctx.memberName(o.elder_id)}</small></div>
    <div class="side"><button class="btn sm ok" data-action="approve" data-id="${o.approval.id}">Approve</button><button class="btn sm" data-action="reject" data-id="${o.approval.id}">Not now</button></div></li>`))}</ul></div>`;
}

function latestNotes(ctx) {
  const rows = ctx.data.notifications.slice(0, 6);
  if (!rows.length) return empty("Nothing yet today.");
  return html`<ul class="rows">${join(rows.map((n) => html`<li class="row"><div class="main">${n.text}<small>To ${ctx.memberName(n.member_id)} · ${time12(n.created_at_ist)}</small></div></li>`))}</ul>`;
}

function intakeLedger(ctx) {
  const rows = (ctx.data.intake ?? []).slice(0, 8);
  if (!rows.length) return empty("Voice updates from elders will appear here.");
  return html`<ul class="rows compact">${join(rows.map((d) => html`
    <li class="row">
      <div class="main"><strong>${d.summary || d.kind}</strong><small>${d.elder || "Elder"} · ${d.reason.replaceAll("_", " ")} · ${time12(d.created_at_ist)}</small></div>
      <div class="side">${chip(d.verdict, INTAKE_TONE, INTAKE_WORDS)}</div>
    </li>`))}</ul>`;
}

export const approvalActions = {
  approve(ctx, d) {
    ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/approvals/${d.id}/approve`, { method: "POST", body: { member_id: ctx.owner().id } }), "Approved. Calling the shop.");
  },
  reject(ctx, d) {
    ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/approvals/${d.id}/reject`, { method: "POST", body: { member_id: ctx.owner().id } }), "Okay, not ordered.");
  },
};

export default {
  id: "today",
  label: "Today",
  load: (ctx) => ctx.api(`/v1/families/${ctx.familyId}/calendar?month=${calState(ctx).month}`),
  badge: (ctx) => ctx.data.alerts.filter((a) => !a.handled_by && a.level !== "info").length,
  render(ctx) {
    return html`
      <div class="cols">
        <div class="grid">
          <div class="card"><h2>Is everyone okay?</h2><div class="grid" style="gap:8px">${join(ctx.members("elder").map((e) => elderStatus(ctx, e)))}</div></div>
          ${approvals(ctx)}
          <div class="card"><h2>Voice data decisions</h2>${intakeLedger(ctx)}</div>
        </div>
        <div class="grid">
          <div class="card"><h2>Alerts</h2>${alerts(ctx)}</div>
          <div class="card"><h2>Latest updates</h2>${latestNotes(ctx)}</div>
        </div>
      </div>
      <div class="card calendar-card wide-card"><h2>📅 Family calendar <small>Every reminder, bill and appointment</small></h2>${calendar(ctx)}</div>`;
  },
  actions: {
    ...approvalActions,
    "cal-day"(ctx, d) {
      calState(ctx).day = d.day;
      ctx.render();
    },
    "cal-move"(ctx, d) {
      const cal = calState(ctx);
      cal.month = shiftMonth(cal.month, Number(d.delta));
      cal.day = `${cal.month}-01`;
      ctx.render();
      ctx.refresh();
    },
    "cal-today"(ctx) {
      const cal = calState(ctx);
      cal.month = ctx.todayIst().slice(0, 7);
      cal.day = ctx.todayIst();
      ctx.render();
      ctx.refresh();
    },
    "cal-filter"(ctx, d) {
      const { hidden } = calState(ctx);
      if (hidden.has(d.cat)) hidden.delete(d.cat);
      else hidden.add(d.cat);
      ctx.render();
    },
    "cal-routine"(ctx) {
      const cal = calState(ctx);
      cal.routine = !cal.routine;
      ctx.render();
    },
    handle(ctx, d) {
      ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/alerts/${d.id}/handle?member_id=${d.by}`, { method: "POST" }), "It's yours. Everyone else can see that.");
    },
  },
};
