import { daysAgo, dayLabel, html, istDate, join, time12 } from "../lib.js";
import { chip } from "./ui.js";
import { collectAnswer, renderPhone } from "./phone.js";

const STATUS = { planned: "warn", queued: "warn", in_progress: "warn", completed: "ok", no_answer: "bad", failed: "bad", cancelled: "mute" };
const PURPOSE = { reminders: "Reminders", consent: "Consent", practice: "Practice", emergency_callback: "Safety callback", order_confirm: "Order check", shop_order: "Shop", order_update: "Order update", delivery_followup: "Delivery check" };

function closenessFor(ctx, elderId) {
  const section = ctx.data.closeness;
  const rows = Array.isArray(section) ? section : section?.elders ?? [];
  return rows.find((r) => r.elder_id === elderId) ?? {};
}

function elderCard(ctx, elder) {
  const c = closenessFor(ctx, elder.id);
  const name = elder.form_of_address || elder.name;
  const consent = elder.consent_status === "given"
    ? html`<span class="chip ok">Agreed to calls</span>`
    : html`<button class="btn sm primary" data-action="consent" data-member="${elder.id}">Place consent call</button>`;
  return html`
    <div class="row">
      <div class="main"><strong>${name}</strong><small>Last real conversation: ${daysAgo(c.last_real_conversation_days)}${c.last_with ? ` · with ${c.last_with}` : ""}</small></div>
      <div class="side">${consent}
        <a class="btn sm ok" href="tel:${elder.phone}" data-action="logcall" data-member="${elder.id}">📞 Call ${name}</a>
      </div>
    </div>`;
}

function history(ctx) {
  const today = ctx.todayIst();
  const rows = ctx.data.calls;
  if (!rows.length) return html`<p class="empty">No calls yet.</p>`;
  return html`<ul class="rows">${join(rows.map((c) => {
    const what = (c.script?.items || []).map((i) => i.prompt || i.name).filter(Boolean).join(" · ") || c.script?.prompt || c.script?.message || "";
    return html`<li class="row"><div class="main"><strong>${dayLabel(istDate(c.at_ist), today)}, ${time12(c.at_ist)}</strong> · ${PURPOSE[c.purpose] ?? c.purpose} to ${c.member}${c.attempt > 1 ? ` (try ${c.attempt})` : ""}<small>${what}</small></div><div class="side">${chip(c.status, STATUS)}</div></li>`;
  }))}</ul>`;
}

export default {
  id: "calls",
  label: "Calls to parents",
  badge: (ctx) => (ctx.extra.calls?.length ? 1 : 0),
  load: (ctx) => ctx.api(`/v1/sim/calls?family_id=${ctx.familyId}`).catch(() => []),
  render(ctx) {
    const live = ctx.extra.calls ?? [];
    return html`
      <div class="cols">
        <div class="grid">
          <div class="card"><h2>Parents <small>A real family call every week matters most</small></h2>
            <div class="rows">${join(ctx.members("elder").map((e) => elderCard(ctx, e)))}</div>
          </div>
          <div class="card"><h2>Assistant calls <small>Reminders, check-ins and orders</small></h2>${history(ctx)}</div>
        </div>
        <div class="grid">${renderPhone(live[0], ctx.members("child"))}</div>
      </div>`;
  },
  actions: {
    quick(ctx, d) {
      const input = document.querySelector(`[data-reply="${d.key}"]`);
      if (input) input.value = d.text;
    },
    answer(ctx, d) {
      const root = document.querySelector(`.phone[data-call="${d.call}"]`);
      ctx.run(() => ctx.api(`/v1/sim/calls/${d.call}/answer`, { method: "POST", body: collectAnswer(root) }), "Call finished. Answers saved.");
    },
    noanswer(ctx, d) {
      ctx.run(() => ctx.api(`/v1/sim/calls/${d.call}/no_answer`, { method: "POST" }), "No answer. Trying again in 10 minutes.");
    },
    consent(ctx, d) {
      ctx.run(async () => {
        await ctx.api(`/v1/families/${ctx.familyId}/members/${d.member}/consent_call`, { method: "POST" });
        await ctx.api("/v1/tick", { method: "POST" });
      }, "Consent call placed.");
    },
    logcall(ctx, d) {
      ctx.run(() => ctx.api(`/v1/families/${ctx.familyId}/conversations`, { method: "POST", body: { elder_id: Number(d.member), with_member_id: ctx.owner()?.id, kind: "call" } }), "Logged your call. Thank you for calling.");
    },
  },
};
