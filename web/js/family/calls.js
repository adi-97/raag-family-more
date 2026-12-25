import { daysAgo, dayLabel, html, istDate, join, time12 } from "../lib.js";
import { canHear, hear, setVoiceToken, speak } from "../talk.js";
import { fill } from "./i18n.js";
import { callButton, closenessFor, nudgeActions, starterText } from "./nudge.js";
import { collectAnswer, renderPhone } from "./phone.js";
import { chip } from "./ui.js";

const STATUS = { planned: "warn", queued: "warn", in_progress: "warn", completed: "ok", no_answer: "bad", failed: "bad", cancelled: "mute" };
const PURPOSE = { reminders: "Reminders", consent: "Consent", practice: "Practice", emergency_callback: "Safety callback", order_confirm: "Order check", shop_order: "Shop", order_update: "Order update", delivery_followup: "Delivery check" };

const TONE = { saved_shared: "ok", saved_private: "warn", escalated: "bad", dropped: "mute" };
const KEPT = 8;
const voice = { listening: false, log: [] };

function elderCard(ctx, elder) {
  const c = closenessFor(ctx, elder.id);
  const name = elder.form_of_address || elder.name;
  const starter = starterText(ctx, c);
  const consent = elder.consent_status === "given"
    ? html`<span class="chip ok">Agreed to calls</span>`
    : html`<button class="btn sm primary" data-action="consent" data-member="${elder.id}">Place consent call</button>`;
  return html`
    <div class="row">
      <div class="main"><strong>${name}</strong><small>Last real conversation: ${daysAgo(c.last_real_conversation_days)}${c.last_with ? ` · with ${c.last_with}` : ""}${starter ? ` · ${ctx.t.starter}: ${starter}` : ""}</small></div>
      <div class="side">${consent}
        ${callButton(ctx, elder, elder.phone, false)}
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

function speakPanel(ctx) {
  const elder = ctx.members("elder")[0];
  if (!elder) return "";
  const name = elder.form_of_address || elder.name;
  return html`
    <div class="card speak">
      <button class="btn primary speak-big ${voice.listening ? "busy" : ""}" data-action="speak-as" ${canHear() ? "" : "disabled"}>🎙️ ${voice.listening ? ctx.t.listening : fill(ctx.t.speakAs, { name })}</button>
      ${voice.log.length ? html`<ul class="rows">${join(voice.log.map((r) => html`<li class="row"><div class="main"><strong>${r.who}</strong><small style="color:var(--ink)">${r.text}</small></div><div class="side">${r.badge ? chip(r.badge, TONE, VERDICT_WORDS(ctx)) : ""}</div></li>`))}</ul>` : ""}
    </div>`;
}

const VERDICT_WORDS = (ctx) => ({ saved_shared: ctx.t.badgeSaved, saved_private: ctx.t.badgePrivate, escalated: ctx.t.badgeEscalated, dropped: ctx.t.badgeIgnored });

function note(ctx, rows) {
  voice.log = [...rows, ...voice.log].slice(0, KEPT);
  ctx.render();
}

async function speakAs(ctx) {
  const elder = ctx.members("elder")[0];
  if (!elder?.link_token || voice.listening) return;
  const name = elder.form_of_address || elder.name;
  setVoiceToken(elder.link_token);
  voice.listening = true;
  ctx.render();
  const text = await hear(elder.language).catch(() => null);
  voice.listening = false;
  if (!text) {
    ctx.render();
    return ctx.toast(ctx.t.notHeard);
  }
  try {
    const saved = await ctx.api(`/v1/link/${elder.link_token}/intake`, { method: "POST", body: { text, language: elder.language } });
    const reply = saved.reply ?? (await ctx.api(`/v1/link/${elder.link_token}/chat`, { method: "POST", body: { text, language: elder.language } })).reply;
    const decisions = saved.decisions.filter((d) => d.kind !== "chitchat").map((d) => ({ who: "✓", text: d.summary ?? d.utterance, badge: d.verdict }));
    note(ctx, [...(reply ? [{ who: "Raag", text: reply }] : []), ...decisions, { who: name, text }]);
    ctx.refresh();
    if (reply) await speak(reply, elder.language);
  } catch (err) {
    ctx.render();
    ctx.toast(err.message);
  }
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
        <div class="grid">${live.length ? renderPhone(live[0], ctx.members("child")) : ""}${speakPanel(ctx)}</div>
      </div>`;
  },
  actions: {
    "speak-as": speakAs,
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
    ...nudgeActions,
  },
};
