import { html, istDate, join, rupees } from "../lib.js";
import { agoText, chip, clock, dayText, dualClock, empty, monthName, weekdayName } from "./ui.js";
import { KIND } from "./reminders.js";
import { foldedRows, sectionActions } from "./sections.js";

const LEVEL = { urgent: "Urgent", action: "Needs action", info: "Good to know" };
const INTAKE_TONE = { saved_shared: "ok", saved_private: "warn", escalated: "bad", dropped: "mute" };
const intakeWords = (ctx) => ({ saved_shared: ctx.tr("saved"), saved_private: ctx.tr("private"), escalated: ctx.tr("escalated"), dropped: ctx.tr("ignored") });

function unreachable(ctx, elder, today) {
  const calls = (ctx.data.calls ?? []).filter((c) => c.member_id === elder.id && istDate(c.at_ist) === today && ["completed", "no_answer", "failed"].includes(c.status));
  return calls.length > 0 && calls.every((c) => c.status !== "completed");
}

function elderStatus(ctx, elder) {
  const today = ctx.todayIst();
  const open = ctx.data.alerts.filter((a) => a.member_id === elder.id && !a.handled_by);
  const meds = ctx.data.upcoming.filter((u) => u.for_member_id === elder.id && u.kind === "medicine" && istDate(u.at_ist) === today);
  let tone = "green";
  let word = ctx.tr("Okay");
  if (open.some((a) => a.level === "urgent")) [tone, word] = ["red", ctx.tr("Needs you")];
  else if (open.some((a) => a.level === "action") || meds.some((m) => ["missed", "declined"].includes(m.status))) [tone, word] = ["amber", ctx.tr("Check in")];
  else if (unreachable(ctx, elder, today)) [tone, word] = ["amber", ctx.tr("Couldn't reach")];
  if (elder.status !== "active") [tone, word] = ["amber", elder.status === "paused" ? ctx.tr("Paused") : ctx.tr("Calls stopped")];
  const lines = meds.map((m) => (m.status === "done" ? ctx.tr("{title} taken", { title: m.title }) : ["missed", "declined"].includes(m.status) ? ctx.tr("{title} not confirmed", { title: m.title }) : ctx.tr("{title} at {time}", { title: m.title, time: dualClock(m.at_ist) })));
  const care = (ctx.data.care ?? []).find((c) => c.member_id === elder.id);
  const mood = care?.mood_trend?.at(-1);
  if (mood) lines.push(ctx.tr("mood {score}/5", { score: mood.score }));
  const bp = care?.readings?.find((r) => r.kind === "bp");
  if (bp) lines.push(bp.label);
  const close = (ctx.data.closeness ?? []).find((c) => c.elder_id === elder.id);
  if (close) lines.push(ctx.tr("Last real conversation: {when}", { when: agoText(close.last_real_conversation_days) }));
  return html`<div class="status ${tone}"><span class="dot" aria-hidden="true"></span><span class="word">${word}</span><span><strong>${elder.form_of_address || elder.name}</strong> · ${lines.join(" · ") || ctx.tr("nothing due today")}</span></div>`;
}

const siteLink = (site) => html`<a href="https://${site}" target="_blank" rel="noopener">${site}</a>`;

function helpLines(ctx) {
  const rows = ctx.data.resources ?? [];
  if (!rows.length) return "";
  return html`<div class="card"><h2>📞 ${ctx.tr("Help lines")}</h2><ul class="rows compact">${join(rows.map((r) => html`
    <li class="row"><div class="main"><strong>${r.name}</strong><small>${ctx.tr(r.about)}</small>${r.site ? html`<small>${siteLink(r.site)}</small>` : ""}</div>
    <div class="side">${r.number ? html`<a class="btn sm" href="tel:${r.number}">${r.number}</a>` : ""}</div></li>`))}</ul>
    <small class="muted">${ctx.tr("Check numbers and hours on the official sites")}</small></div>`;
}

function videoReply(ctx, a, me) {
  const elder = ctx.data.members.find((m) => m.id === a.member_id);
  const digits = String(elder?.phone ?? "").replace(/\D/g, "");
  return html`
    ${digits ? html`<a class="btn sm" href="https://wa.me/${digits}" target="_blank" rel="noopener">💬 ${ctx.tr("Open WhatsApp")}</a>` : ""}
    <button class="btn sm primary" data-action="video-now" data-id="${a.id}" data-by="${me?.id}">📹 ${ctx.tr("I'm calling on WhatsApp now")}</button>
    <form class="inline-form" data-form="video-later" data-id="${a.id}" data-by="${me?.id}">
      <label class="field">${ctx.tr("I'll be free at (your time)")}<input type="time" name="at" required></label>
      <button class="btn sm" type="submit">${ctx.tr("Tell her")}</button>
    </form>`;
}

function alerts(ctx) {
  const rows = ctx.data.alerts.slice(0, 8);
  if (!rows.length) return empty(ctx.tr("No alerts. All calm."));
  const me = ctx.owner();
  return html`<ul class="rows">${join(rows.map((a) => html`
    <li class="row alert ${a.level} ${a.kind === "video_call" ? "video" : ""} ${a.handled_by ? "done" : ""}">
      <div class="main"><strong>${ctx.tr(LEVEL[a.level] ?? a.level)}</strong> · <span class="muted">${clock(a.created_at_ist)}</span><small style="color:var(--ink)">${ctx.local(a.text)}</small>${a.assigned_to && !a.handled_by ? html`<small class="muted">${ctx.tr("For {name}", { name: a.assigned_to })}</small>` : ""}</div>
      <div class="side">${a.handled_by ? html`<small class="muted">${ctx.tr("{name} has it", { name: a.handled_by })}</small>` : a.kind === "video_call" ? videoReply(ctx, a, me) : html`${a.resource?.number ? html`<a class="btn sm" href="tel:${a.resource.number}" aria-label="${ctx.tr("Call {name}", { name: a.resource.name })}">📞 ${a.resource.number}</a>` : ""}<button class="btn sm" data-action="handle" data-id="${a.id}" data-by="${me?.id}">${ctx.tr("I'll handle it")}</button>`}</div>
    </li>`))}</ul>`;
}

const CATEGORIES = [["health", "🩺", "Health"], ["bills", "🏠", "Bills & home"], ["kids", "🎒", "Kids"], ["family", "💛", "Family"], ["pets", "🐾", "Pets & plants"], ["occasions", "🎉", "Birthdays & festivals"], ["other", "📌", "Other"]];
const MAX_IN_CELL = 3;
const SOON = 5;

function entryTitle(ctx, e) {
  if (e.kind === "festival") return ctx.tr(e.title);
  if (e.kind === "birthday" && e.name) return e.age ? ctx.tr("{name}'s birthday (turns {n})", { name: e.name, n: e.age }) : ctx.tr("{name}'s birthday", { name: e.name });
  return ctx.local(e.title);
}

function whenWords(ctx, n) {
  if (n === 0) return ctx.tr("today");
  if (n === 1) return ctx.tr("tomorrow");
  return ctx.tr("in {n} days", { n });
}

function comingUp(ctx) {
  const rows = ctx.extra.today?.upcoming ?? [];
  if (!rows.length) return empty("Nothing special in the next two months.");
  return html`<div class="coming-up">${foldedRows(ctx, "today", "coming", rows, (e) => html`
    <li class="row"><span class="bill-icon">${KIND[e.kind] ?? "📌"}</span>
      <div class="main"><strong>${entryTitle(ctx, e)}${e.amount_paise != null ? ` · ${rupees(e.amount_paise)}` : ""}</strong><small>${dayText(e.at_ist.slice(0, 10), ctx.todayIst())}${e.all_day ? "" : ` · ${clock(e.at_ist)}`}</small></div>
      <div class="side">${e.days_left > 1 ? html`<span class="chip ${e.days_left <= 3 ? "warn" : ""}">${whenWords(ctx, e.days_left)}</span>` : ""}</div></li>`, SOON)}</div>`;
}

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
  return html`<button class="cal-cell ${cls}" data-action="cal-day" data-day="${day}" aria-label="${ctx.tr("{day}: {n} items", { day: dayText(day), n: items.length })}">
    <span class="cal-num">${Number(day.slice(8))}${missed ? html`<i class="cal-flag" title="${ctx.tr("Something was missed")}"></i>` : ""}</span>
    ${join(items.slice(0, MAX_IN_CELL).map((e) => html`<span class="cal-pill ${e.category}">${KIND[e.kind] ?? "📌"} ${entryTitle(ctx, e)}</span>`))}
    ${items.length > MAX_IN_CELL ? html`<span class="cal-more">${ctx.tr("+{n} more", { n: items.length - MAX_IN_CELL })}</span>` : ""}
    ${!cal.routine && routine ? html`<span class="cal-routine" title="${ctx.tr("Medicines and check-ins")}">💊 ${routine}</span>` : ""}
  </button>`;
}

function agenda(ctx, cal, data) {
  const items = visible(cal, data.days?.[cal.day]);
  return html`<div class="cal-agenda"><h3>${dayText(cal.day, ctx.todayIst())} <small>${items.length ? ctx.count(items.length, "{n} item", "{n} items") : ""}</small></h3>
    ${items.length ? html`<ul class="rows compact">${join(items.map((e) => html`<li class="row"><div class="main"><strong>${KIND[e.kind] ?? "📌"} ${e.all_day ? "" : `${clock(e.at_ist)} · `}${entryTitle(ctx, e)}${e.amount_paise != null ? ` · ${rupees(e.amount_paise)}` : ""}</strong>
      ${e.reminded_member_id ? html`<small>${ctx.tr("For {for} → {to}", { for: ctx.memberName(e.for_member_id), to: ctx.memberName(e.reminded_member_id) })}</small>` : ""}</div>
      <div class="side">${e.status === "scheduled" ? "" : chip(e.status)}</div></li>`))}</ul>` : empty(ctx.tr("Nothing planned for this day."))}</div>`;
}

function calendar(ctx) {
  const cal = calState(ctx);
  const data = ctx.extra.today ?? {};
  if (data.month !== cal.month) return html`<div class="card skeleton" style="height:420px"></div>`;
  const [y, m] = cal.month.split("-").map(Number);
  return html`
    <div class="cal-head">
      <div class="cal-nav">
        <button class="btn sm" data-action="cal-move" data-delta="-1" aria-label="${ctx.tr("Previous month")}">‹</button>
        <strong class="cal-title">${monthName(m - 1)} ${y}</strong>
        <button class="btn sm" data-action="cal-move" data-delta="1" aria-label="${ctx.tr("Next month")}">›</button>
        <button class="btn sm" data-action="cal-today">${ctx.tr("Today")}</button>
      </div>
      <div class="cal-filters">
        ${join(CATEGORIES.map(([k, icon, label]) => html`<button class="cal-filter ${k}" data-action="cal-filter" data-cat="${k}" aria-pressed="${!cal.hidden.has(k)}">${icon} ${ctx.tr(label)}</button>`))}
        <button class="cal-filter routine" data-action="cal-routine" aria-pressed="${cal.routine}">💊 ${ctx.tr("Daily routine")}</button>
      </div>
    </div>
    <div class="cal-grid" role="grid">
      ${join(Array.from({ length: 7 }, (_, i) => html`<div class="cal-dow">${weekdayName(i)}</div>`))}
      ${join(monthDays(cal.month).map((day) => cell(ctx, cal, day, data)))}
    </div>
    ${agenda(ctx, cal, data)}`;
}

function approvals(ctx) {
  const open = (ctx.data.orders?.orders ?? []).filter((o) => o.approval?.status === "open");
  if (!open.length) return "";
  return html`<div class="card"><h2>${ctx.tr("Waiting for your approval")}</h2><ul class="rows">${join(open.map((o) => html`
    <li class="row"><div class="main"><strong>${o.items.map((i) => `${i.qty ?? 1} × ${i.name}`).join(", ")}</strong> ${ctx.tr("from {shop}", { shop: o.shop })}<small>${ctx.tr("About {amount} · cash on delivery · for {name}", { amount: rupees(o.approval.price_limit_paise), name: ctx.memberName(o.elder_id) })}</small></div>
    <div class="side"><button class="btn sm ok" data-action="approve" data-id="${o.approval.id}">${ctx.tr("Approve")}</button><button class="btn sm" data-action="reject" data-id="${o.approval.id}">${ctx.tr("Not now")}</button></div></li>`))}</ul></div>`;
}

function latestNotes(ctx) {
  const rows = ctx.data.notifications.slice(0, 6);
  if (!rows.length) return empty(ctx.tr("Nothing yet today."));
  return html`<ul class="rows">${join(rows.map((n) => html`<li class="row"><div class="main">${n.text}<small>${ctx.tr("To {name}", { name: ctx.memberName(n.member_id) })} · ${clock(n.created_at_ist)}</small></div></li>`))}</ul>`;
}

function intakeLedger(ctx) {
  const rows = (ctx.data.intake ?? []).slice(0, 8);
  if (!rows.length) return empty(ctx.tr("Voice updates from elders will appear here."));
  return html`<ul class="rows compact">${join(rows.map((d) => html`
    <li class="row">
      <div class="main"><strong>${d.summary || d.kind}</strong><small>${d.elder || ctx.tr("Elder")} · ${d.reason.replaceAll("_", " ")} · ${clock(d.created_at_ist)}</small></div>
      <div class="side">${chip(d.verdict, INTAKE_TONE, intakeWords(ctx))}</div>
    </li>`))}</ul>`;
}

function todoCard(ctx, elder) {
  const rows = (ctx.data.todos ?? []).filter((r) => r.member_id === elder.id);
  const list = rows.length
    ? html`<ul class="rows compact">${join(rows.map((r) => html`
      <li class="row ${r.done ? "done" : ""}">
        <div class="main"><strong>${r.done ? "✅" : "⬜"} ${r.original_text}</strong>${r.original_text !== r.text ? html`<small>${r.text}</small>` : ""}</div>
        <div class="side">
          <button class="btn sm" data-action="todo-done" data-id="${r.id}" data-done="${!r.done}">${r.done ? ctx.tr("Not done yet") : ctx.tr("Mark done")}</button>
          <button class="btn sm ghost" data-action="todo-remove" data-id="${r.id}" aria-label="${ctx.tr("Remove")}">✕</button>
        </div>
      </li>`))}</ul>`
    : empty(ctx.tr("Nothing on {elder}'s list."));
  return html`<div class="card"><h2>📝 ${ctx.tr("{elder}'s to-do list", { elder: elder.form_of_address || elder.name })}</h2>${list}
    <form class="form inline" data-form="todo-add" data-elder="${elder.id}">
      <input name="text" maxlength="200" required placeholder="${ctx.tr("Add something for {elder} to do", { elder: elder.form_of_address || elder.name })}" aria-label="${ctx.tr("Add something for {elder} to do", { elder: elder.form_of_address || elder.name })}">
      <button class="btn sm primary">${ctx.tr("Add")}</button>
    </form>
    <small class="muted">${ctx.tr("It shows on her screen in her language.")}</small>
  </div>`;
}

export const approvalActions = {
  approve(ctx, d) {
    ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/approvals/${d.id}/approve`, { method: "POST", body: { member_id: ctx.owner().id } }), ctx.tr("Approved. Calling the shop."));
  },
  reject(ctx, d) {
    ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/approvals/${d.id}/reject`, { method: "POST", body: { member_id: ctx.owner().id } }), ctx.tr("Okay, not ordered."));
  },
};

export default {
  id: "today",
  label: "Today",
  async load(ctx) {
    const [month, upcoming] = await Promise.all([
      ctx.api(`/v1/families/${ctx.familyId}/calendar?month=${calState(ctx).month}`),
      ctx.api(`/v1/families/${ctx.familyId}/calendar/upcoming`).catch(() => []),
    ]);
    return { ...month, upcoming };
  },
  badge: (ctx) => ctx.data.alerts.filter((a) => !a.handled_by && a.level !== "info").length,
  render(ctx) {
    return html`
      <div class="cols">
        <div class="grid">
          <div class="card"><h2>${ctx.tr("Is everyone okay?")}</h2><div class="grid" style="gap:8px">${join(ctx.members("elder").map((e) => elderStatus(ctx, e)))}</div></div>
          ${join(ctx.members("elder").map((e) => todoCard(ctx, e)))}
          ${approvals(ctx)}
          <div class="card"><h2>${ctx.tr("Voice data decisions")}</h2>${intakeLedger(ctx)}</div>
        </div>
        <div class="grid">
          <div class="card"><h2>${ctx.tr("Alerts")}</h2>${alerts(ctx)}</div>
          <div class="card"><h2>🎉 ${ctx.tr("Coming up")} <small>${ctx.tr("Birthdays, festivals, bills and visits")}</small></h2>${comingUp(ctx)}</div>
          <div class="card"><h2>${ctx.tr("Latest updates")}</h2>${latestNotes(ctx)}</div>
          ${helpLines(ctx)}
        </div>
      </div>
      <div class="card calendar-card wide-card"><h2>📅 ${ctx.tr("Family calendar")} <small>${ctx.tr("Every reminder, bill and appointment")}</small></h2>${calendar(ctx)}</div>`;
  },
  forms: {
    "video-later"(ctx, f, form) {
      ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/alerts/${form.dataset.id}/video-reply`, { method: "POST", body: { member_id: Number(form.dataset.by), at: f.get("at") } }), ctx.tr("Told her. Raag will remind her a few minutes before."));
    },
    "todo-add"(ctx, f, form) {
      ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/members/${form.dataset.elder}/todos`, { method: "POST", body: { text: f.get("text"), added_by_id: ctx.owner()?.id } }), ctx.tr("Added to her list."));
    },
  },
  actions: {
    ...approvalActions,
    ...sectionActions,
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
    "todo-done"(ctx, d) {
      ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/todos/${d.id}/done`, { method: "POST", body: { done: d.done === "true" } }));
    },
    "todo-remove"(ctx, d) {
      ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/todos/${d.id}`, { method: "DELETE" }));
    },
    "video-now"(ctx, d) {
      ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/alerts/${d.id}/video-reply`, { method: "POST", body: { member_id: Number(d.by) } }), ctx.tr("Told her you are calling now."));
    },
    handle(ctx, d) {
      ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/alerts/${d.id}/handle?member_id=${d.by}`, { method: "POST" }), ctx.tr("It's yours. Everyone else can see that."));
    },
  },
};
